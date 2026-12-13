"""Run resumable unfixed-input Kissat collision experiments (pilot or formal)."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
import csv
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import platform
import random
import re
import resource
import shutil
import signal
import subprocess
from tempfile import mkdtemp
from threading import Event
from time import monotonic

from encoder.__main__ import clause_body, write_batch
from encoder.collision import encode_collision
from scripts.summarize_experiment import CONFIGS, SEEDS, canonical_configs


BASE_CLAUSES = 149402
GROUP_CLAUSES = (1152, 2304, 114)
FIELDS = (
    "phase", "config", "seed", "schedule_order", "status", "solver_seconds",
    "decode_seconds", "verify_seconds", "verified", "working_equal", "output_equal",
    "group_a_match", "group_b_match", "table1_words", "table1_match",
    "group_c_satisfied", "group_c_match", "conflicts", "decisions", "propagations",
    "max_rss_bytes", "workers", "nvars", "nclauses", "started_at", "finished_at",
    "cnf_sha256", "mapping_sha256", "attempt", "error",
)
STAT_PATTERNS = {
    "conflicts": re.compile(r"^c conflicts:\s+(\d+)\b", re.MULTILINE),
    "decisions": re.compile(r"^c decisions:\s+(\d+)\b", re.MULTILINE),
    "propagations": re.compile(r"^c propagations:\s+(\d+)\b", re.MULTILINE),
    "max_rss_bytes": re.compile(r"^c maximum-resident-set-size:\s+(\d+)\s+bytes\b", re.MULTILINE),
}


def digest(data):
    return sha256(data).hexdigest()


def atomic_write(path, write):
    scratch = path.with_suffix(path.suffix + ".tmp")
    with scratch.open("w", encoding="utf-8", newline="") as stream:
        write(stream)
    scratch.replace(path)


def save_json(path, data):
    atomic_write(path, lambda stream: json.dump(data, stream, indent=2, sort_keys=True))


def expected_clause_count(mask):
    return BASE_CLAUSES + sum(count for flag, count in zip(mask, GROUP_CLAUSES) if flag == "1")


def validate_mapping(mapping):
    if (not isinstance(mapping, dict)
            or mapping.get("schema_version") != 1
            or mapping.get("encoding_version") != 1
            or mapping.get("steps") != 18
            or mapping.get("iv") != "sha256-standard"
            or mapping.get("word_bit_order") != "lsb0"
            or mapping.get("block_byte_order") != "big-endian"):
        raise ValueError("mapping.json metadata does not match the 18-step standard-IV specification")
    nvars = mapping.get("nvars")
    true_lit = mapping.get("true_literal")
    if type(nvars) is not int or nvars < 1 or type(true_lit) is not int or not 1 <= abs(true_lit) <= nvars:
        raise ValueError("mapping.json has invalid nvars or true_literal")
    messages = mapping.get("messages")
    if not isinstance(messages, dict) or set(messages) != {"M1", "M2"}:
        raise ValueError("mapping.json must define M1 and M2")
    input_vars = set()
    for name in ("M1", "M2"):
        words = messages[name].get("W") if isinstance(messages[name], dict) else None
        if not isinstance(words, list) or len(words) < 16:
            raise ValueError(f"mapping.json {name}.W must contain at least 16 schedule words")
        for bits in words[:16]:
            if (not isinstance(bits, list) or len(bits) != 32
                    or any(type(lit) is not int or not 1 <= abs(lit) <= nvars for lit in bits)):
                raise ValueError(f"mapping.json {name}.W contains invalid input literals")
            input_vars.update(abs(lit) for lit in bits)
    if len(input_vars) != 1024:
        raise ValueError("mapping.json input words must map to 1,024 distinct CNF variables")


def verify_cnf_batch(cnf_dir, configs):
    mapping_path = cnf_dir / "mapping.json"
    mapping_bytes = mapping_path.read_bytes()
    mapping_sha = digest(mapping_bytes)
    mapping = json.loads(mapping_bytes)
    validate_mapping(mapping)
    nvars = mapping["nvars"]

    cnf, _messages, groups = encode_collision()
    expected_base_body = clause_body(cnf.clauses)
    expected_group_bodies = [clause_body(group) for group in groups]
    if (cnf.nvars != nvars
            or len(cnf.clauses) != BASE_CLAUSES
            or tuple(len(group) for group in groups) != GROUP_CLAUSES):
        raise ValueError("encoder output disagrees with expected 18-step CNF dimensions")

    base_raw = (cnf_dir / "abc-000.cnf").read_bytes()
    base_lines = base_raw.splitlines(keepends=True)
    expected_base_header = [
        b"c abc 000\n",
        f"c mapping_sha256 {mapping_sha}\n".encode("ascii"),
        f"p cnf {nvars} {BASE_CLAUSES}\n".encode("ascii"),
    ]
    if base_lines[:3] != expected_base_header or len(base_lines) - 3 != BASE_CLAUSES:
        raise ValueError("abc-000.cnf header or clause count does not match mapping.json")
    base_body = b"".join(base_lines[3:])
    if digest(base_body) != mapping.get("base_body_sha256"):
        raise ValueError("abc-000.cnf body digest disagrees with mapping.json base_body_sha256")
    if base_body != expected_base_body:
        raise ValueError("abc-000.cnf base clauses do not match the expected encoder output")

    cnf_paths, cnf_hashes, nclauses = {}, {}, {}
    for mask in configs:
        path = cnf_dir / f"abc-{mask}.cnf"
        raw = path.read_bytes()
        lines = raw.splitlines(keepends=True)
        clauses = expected_clause_count(mask)
        header = [
            f"c abc {mask}\n".encode("ascii"),
            f"c mapping_sha256 {mapping_sha}\n".encode("ascii"),
            f"p cnf {nvars} {clauses}\n".encode("ascii"),
        ]
        if lines[:3] != header or len(lines) - 3 != clauses:
            raise ValueError(f"abc-{mask}.cnf header or clause count mismatch")
        if b"".join(lines[3:3 + BASE_CLAUSES]) != base_body:
            raise ValueError(f"abc-{mask}.cnf does not share the exact base CNF prefix")
        expected_extra = b"".join(
            expected_group_bodies[index] for index, flag in enumerate(mask) if flag == "1"
        )
        if b"".join(lines[3 + BASE_CLAUSES:]) != expected_extra:
            raise ValueError(f"abc-{mask}.cnf additional constraint clauses do not match group {mask}")
        cnf_paths[mask] = path
        cnf_hashes[mask] = digest(raw)
        nclauses[mask] = clauses
    return mapping, mapping_sha, cnf_paths, cnf_hashes, nclauses


def prepare_cnf_batch(cnf_dir, configs):
    generated_seconds = None
    if not cnf_dir.exists():
        start = monotonic()
        write_batch(cnf_dir)
        generated_seconds = round(monotonic() - start, 6)
    mapping, mapping_sha, cnf_paths, cnf_hashes, nclauses = verify_cnf_batch(cnf_dir, configs)
    return mapping, mapping_sha, cnf_paths, cnf_hashes, nclauses, generated_seconds


def detect_cpu():
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        text = cpuinfo.read_text(encoding="utf-8", errors="replace")
        for key in ("model name", "Hardware", "Processor", "cpu model"):
            match = re.search(rf"^{re.escape(key)}\s*:\s*(.+)$", text, re.MULTILINE)
            if match and match.group(1).strip():
                return match.group(1).strip()
    if platform.system() == "Darwin":
        with suppress(OSError, subprocess.SubprocessError):
            brand = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
            if brand:
                return brand
    return (platform.processor() or platform.machine() or "unknown").strip()


def detect_total_memory_bytes():
    if "SC_PAGE_SIZE" in os.sysconf_names and "SC_PHYS_PAGES" in os.sysconf_names:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        if total > 0:
            return int(total)
    if platform.system() == "Darwin":
        with suppress(OSError, ValueError, subprocess.SubprocessError):
            total = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
            if total > 0:
                return total
    raise ValueError("unable to determine host physical memory; pass --memory-limit-bytes")


def resolve_memory_limit(requested_bytes):
    infinity = getattr(resource, "RLIM_INFINITY", -1)
    soft = hard = infinity
    if hasattr(resource, "RLIMIT_AS"):
        with suppress(OSError, ValueError):
            soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if requested_bytes is not None:
        if requested_bytes < 1:
            raise ValueError("memory_limit_bytes must be a positive integer")
        if platform.system() != "Linux" or not hasattr(resource, "RLIMIT_AS"):
            raise ValueError("enforcing --memory-limit-bytes requires Linux RLIMIT_AS support")
        prlimit_bin = shutil.which("prlimit")
        if not prlimit_bin:
            raise ValueError("enforcing --memory-limit-bytes requires the util-linux prlimit executable")
        if hard not in (-1, infinity) and requested_bytes > hard:
            raise ValueError("requested --memory-limit-bytes exceeds system hard RLIMIT_AS")
        limit = int(requested_bytes)
        return limit, True, [prlimit_bin, f"--as={limit}", "--"]
    if soft not in (-1, infinity) and soft > 0:
        return int(soft), True, []
    return detect_total_memory_bytes(), False, []


def detect_git_revision(override=None):
    if override is not None:
        revision = override.strip()
        if not revision:
            raise ValueError("git_revision must be nonempty")
        return revision
    repo = Path(__file__).resolve().parent.parent
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(
        ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ).strip()
    return f"{head}-dirty" if dirty else head


def schedule(configs, seeds, schedule_seed):
    jobs = []
    for seed in seeds:
        block = sorted(configs)
        random.Random(f"{schedule_seed}:{seed}").shuffle(block)
        jobs.extend([mask, seed] for mask in block)
    return jobs


def parse_kissat_stats(stdout_text):
    stats = {}
    for key, pattern in STAT_PATTERNS.items():
        match = pattern.search(stdout_text)
        stats[key] = int(match.group(1)) if match else ""
    return stats


def decode_witness(stdout_text, mapping):
    validate_mapping(mapping)
    nvars = mapping["nvars"]
    values = {}
    terminated = False
    saw_v_line = False
    for line in stdout_text.splitlines():
        if line == "v" or line.startswith(("v ", "v\t")):
            saw_v_line = True
            for token in line.split()[1:]:
                if terminated:
                    raise ValueError("unexpected literal after witness terminator 0")
                literal = int(token)
                if literal == 0:
                    terminated = True
                    continue
                variable = abs(literal)
                if variable > nvars:
                    raise ValueError(f"witness literal {literal} exceeds nvars ({nvars})")
                value = literal > 0
                if values.setdefault(variable, value) != value:
                    raise ValueError(f"conflicting witness assignment for variable {variable}")
    if not saw_v_line or not terminated:
        raise ValueError("missing or unterminated DIMACS witness from Kissat")

    true_lit = mapping["true_literal"]
    if abs(true_lit) in values and (values[abs(true_lit)] == (true_lit > 0)) is not True:
        raise ValueError("witness assignment falsifies constant true_literal")

    blocks = []
    for name in ("M1", "M2"):
        block = bytearray()
        for bits in mapping["messages"][name]["W"][:16]:
            if any(abs(lit) not in values for lit in bits):
                raise ValueError(f"incomplete witness assignment for {name} input bits")
            word = sum(((values[abs(lit)] == (lit > 0)) << j) for j, lit in enumerate(bits))
            block.extend(word.to_bytes(4, "big"))
        blocks.append(bytes(block))
    return blocks[0], blocks[1]


def verify_collision_pair(driver, mask, left, right):
    output = subprocess.check_output([driver, "--verify-pair"], input=left + right, timeout=10)
    verdict = json.loads(output)
    if not verdict.get("distinct"):
        raise ValueError("C reference rejected candidate: M1 and M2 are identical")
    if not verdict.get("working_equal"):
        raise ValueError("C reference rejected candidate: 18-step working states differ")
    if not verdict.get("output_equal"):
        raise ValueError("C reference rejected candidate: 18-step compression outputs differ")
    if mask[0] == "1" and not verdict.get("group_a_match"):
        raise ValueError("C reference rejected candidate: enabled Group A constraints violated")
    if mask[1] == "1" and not verdict.get("group_b_match"):
        raise ValueError("C reference rejected candidate: enabled Group B constraints violated")
    if mask[2] == "1" and not verdict.get("group_c_match"):
        raise ValueError("C reference rejected candidate: enabled Group C conditions violated")
    return verdict


def wait_for_solver(solver, deadline, stop):
    """Return whether the expired deadline required terminating the solver."""
    while not stop.is_set():
        remaining = deadline - monotonic()
        if remaining <= 0:
            if solver.poll() is not None:
                return False
            solver.terminate()
            try:
                returncode = solver.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                solver.kill()
                returncode = solver.wait()
            # Preserve a normal result if Kissat exited before the signal arrived.
            return returncode in (-signal.SIGTERM, -signal.SIGKILL)
        try:
            solver.wait(timeout=min(remaining, 0.1))
        except subprocess.TimeoutExpired:
            continue
        return False
    solver.terminate()
    try:
        solver.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        solver.kill()
        solver.wait()
    return False


def csv_row(record):
    return {field: record.get(field, "") for field in FIELDS}


def run_job(job, order, mask, seed, args, mapping, mapping_sha, cnf_path, cnf_sha, nclauses,
            solver_prefix, stop):
    if stop.is_set():
        return
    attempt = Path(mkdtemp(prefix="attempt-", dir=job))
    row = dict(
        phase=args.phase,
        config=mask,
        seed=seed,
        schedule_order=order,
        status="ERROR",
        solver_seconds="",
        decode_seconds="",
        verify_seconds="",
        verified="",
        working_equal="",
        output_equal="",
        group_a_match="",
        group_b_match="",
        table1_words="",
        table1_match="",
        group_c_satisfied="",
        group_c_match="",
        conflicts="",
        decisions="",
        propagations="",
        max_rss_bytes="",
        workers=args.jobs,
        nvars=mapping["nvars"],
        nclauses=nclauses,
        cnf_sha256=cnf_sha,
        mapping_sha256=mapping_sha,
        attempt=attempt.name,
        error="",
    )
    stdout = attempt / "stdout.log"
    stderr = attempt / "stderr.log"
    command = [*solver_prefix, args.kissat, f"--seed={seed}", *args.solver_option, str(cnf_path)]
    row["started_at"] = datetime.now(timezone.utc).isoformat()
    start = monotonic()
    try:
        with stdout.open("wb") as out_stream, stderr.open("wb") as err_stream:
            with subprocess.Popen(command, stdout=out_stream, stderr=err_stream) as solver:
                timed_out = wait_for_solver(solver, start + args.timeout, stop)
                row["solver_seconds"] = monotonic() - start

        if stop.is_set():
            return
        log = stdout.read_text(encoding="utf-8", errors="replace")
        row.update(parse_kissat_stats(log))

        if timed_out:
            row["status"] = "TIMEOUT"
        else:
            outcome = {
                0: ("UNKNOWN", "UNKNOWN"),
                10: ("SAT", "SATISFIABLE"),
                20: ("UNSAT", "UNSATISFIABLE"),
            }.get(solver.returncode)
            if outcome is None or f"s {outcome[1]}" not in log.splitlines():
                raise ValueError(f"invalid Kissat result (exit {solver.returncode})")
            if outcome[0] == "SAT":
                decode_start = monotonic()
                left, right = decode_witness(log, mapping)
                row["decode_seconds"] = monotonic() - decode_start

                verify_start = monotonic()
                verdict = verify_collision_pair(args.trace_driver, mask, left, right)
                row["verify_seconds"] = monotonic() - verify_start

                row["status"] = "SAT"
                row["verified"] = "yes"
                row["working_equal"] = "yes" if verdict["working_equal"] else "no"
                row["output_equal"] = "yes" if verdict["output_equal"] else "no"
                row["group_a_match"] = "yes" if verdict["group_a_match"] else "no"
                row["group_b_match"] = "yes" if verdict["group_b_match"] else "no"
                row["table1_words"] = verdict["table1_words"]
                row["table1_match"] = "yes" if verdict["table1_match"] else "no"
                row["group_c_m1_satisfied"] = verdict["group_c_m1_satisfied"]
                row["group_c_m2_satisfied"] = verdict["group_c_m2_satisfied"]
                row["group_c_satisfied"] = verdict["group_c_satisfied"]
                row["group_c_match"] = "yes" if verdict["group_c_match"] else "no"
                row["m1_hex"] = left.hex()
                row["m2_hex"] = right.hex()
                row["working_state"] = verdict["m1_working"]
                row["compression_output"] = verdict["m1_output"]
            else:
                row["status"] = outcome[0]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        row["status"] = "ERROR"
        row["verified"] = ""
        row["error"] = str(error)
    row["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(attempt / "result.json", row)
    save_json(job / "result.json", row)


def existing_results(jobs):
    results = {}
    for key, (job, _) in jobs.items():
        path = job / "result.json"
        if path.exists():
            results[key] = json.loads(path.read_text(encoding="utf-8"))
    return results


def run_batch(args):
    configs = canonical_configs(args.configs, phase=args.phase)
    seeds = list(SEEDS[args.phase]) if args.seeds is None else list(args.seeds)
    shard_seeds = list(seeds) if args.shard_seeds is None else list(args.shard_seeds)
    if not set(shard_seeds).issubset(seeds):
        raise ValueError("--shard-seeds must be a subset of --seeds")

    memory_limit_bytes, enforced, solver_prefix = resolve_memory_limit(args.memory_limit_bytes)
    version = subprocess.check_output([*solver_prefix, args.kissat, "--version"], text=True).strip()
    if version != "4.0.4":
        raise ValueError(f"expected Kissat 4.0.4, got {version!r}")
    environment = {
        "cpu": detect_cpu(),
        "os": platform.platform(),
        "memory_limit_bytes": memory_limit_bytes,
        "memory_limit_enforced": enforced,
    }
    git_revision = detect_git_revision(args.git_revision)
    timeout_value = int(args.timeout) if args.timeout.is_integer() else args.timeout

    cnf_dir = args.output / "cnf"
    mapping, mapping_sha, cnf_paths, cnf_hashes, nclauses, cnf_seconds = prepare_cnf_batch(cnf_dir, configs)
    planned = schedule(configs, shard_seeds, args.schedule_seed)

    manifest = dict(
        phase=args.phase,
        configs=configs,
        seeds=seeds,
        shard_seeds=shard_seeds,
        timeout_seconds=timeout_value,
        workers=args.jobs,
        environment=environment,
        solver_options=list(args.solver_option),
        git_revision=git_revision,
        schedule_seed=args.schedule_seed,
        planned_jobs=planned,
        solver_version=version,
        solver_sha256=digest(Path(args.kissat).read_bytes()),
        c_driver_sha256=digest(Path(args.trace_driver).read_bytes()),
        mapping_sha256=mapping_sha,
        cnf_sha256=cnf_hashes,
        nvars=mapping["nvars"],
        nclauses=nclauses,
        cnf_generation_seconds=0.0 if cnf_seconds is None else cnf_seconds,
    )

    manifest_path = args.output / "manifest.json"
    if manifest_path.exists():
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["cnf_generation_seconds"] = stored.get("cnf_generation_seconds", manifest["cnf_generation_seconds"])
        if stored != manifest:
            raise ValueError("output manifest differs; use the original parameters and environment or a new directory")
    else:
        save_json(manifest_path, manifest)

    jobs = {
        (mask, seed): (args.output / mask / str(seed), order)
        for order, (mask, seed) in enumerate(planned, start=1)
    }
    existing = existing_results(jobs)
    stop = Event()
    interrupted = False
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = []
        try:
            for (mask, seed), (job, order) in jobs.items():
                if (mask, seed) in existing and not existing[mask, seed].get("error"):
                    continue
                job.mkdir(parents=True, exist_ok=True)
                futures.append(pool.submit(
                    run_job, job, order, mask, seed, args, mapping, mapping_sha,
                    cnf_paths[mask], cnf_hashes[mask], nclauses[mask], solver_prefix, stop,
                ))
            for future in futures:
                future.result()
        except KeyboardInterrupt:
            interrupted = True
            stop.set()
            for future in futures:
                future.cancel()

    results = existing_results(jobs)

    def write_csv(stream):
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        ordered = sorted(
            results.values(),
            key=lambda row: (row["started_at"], int(row.get("schedule_order", 0)), row["config"], int(row["seed"])),
        )
        writer.writerows(csv_row(row) for row in ordered)

    atomic_write(args.output / "runs.csv", write_csv)
    bad = sum(bool(row.get("error")) for row in results.values())
    unsat = sum(row.get("status") == "UNSAT" for row in results.values())
    note = f", {unsat} unexpected UNSAT (check setup!)" if unsat else ""
    print(f"{len(results)}/{len(jobs)} results, {bad} errors{note}; CSV at {args.output / 'runs.csv'}")
    return 130 if interrupted else int(bad > 0)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for manifest, CNFs, per-run logs and runs.csv")
    parser.add_argument("--phase", choices=("pilot", "formal"), default="pilot")
    parser.add_argument("--configs", nargs="+", choices=CONFIGS, default=list(CONFIGS))
    parser.add_argument("--seeds", nargs="+", type=int,
                        help="complete shared seed list for this phase (defaults to 1..5 for pilot, 101..130 for formal)")
    parser.add_argument("--shard-seeds", nargs="+", type=int,
                        help="optional subset of --seeds executed by this batch for multi-machine sharding")
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--jobs", "--workers", dest="jobs", type=int, default=1)
    parser.add_argument("--schedule-seed", type=int, default=0,
                        help="seed for reproducible per-seed configuration shuffling (default 0)")
    parser.add_argument("--solver-option", action="append", default=[],
                        help="additional Kissat CLI option (repeatable; do not pass --seed)")
    parser.add_argument("--memory-limit-bytes", type=int,
                        help="enforce per-solver virtual memory limit (RLIMIT_AS) in bytes")
    parser.add_argument("--git-revision", help="explicit git commit string when running outside a git checkout")
    parser.add_argument("--kissat", default="kissat")
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.jobs < 1 or not isfinite(args.timeout) or args.timeout <= 0:
        parser.error("jobs and timeout must be positive and finite")
    if len(set(args.configs)) != len(args.configs):
        parser.error("duplicate configurations")
    if args.seeds is not None:
        if min(args.seeds) < 0 or len(set(args.seeds)) != len(args.seeds):
            parser.error("seeds must be distinct nonnegative integers")
    if args.shard_seeds is not None:
        if min(args.shard_seeds) < 0 or len(set(args.shard_seeds)) != len(args.shard_seeds):
            parser.error("shard-seeds must be distinct nonnegative integers")
    if any(opt == "--seed" or opt.startswith("--seed=") for opt in args.solver_option):
        parser.error("--solver-option must not override per-run --seed")
    if args.memory_limit_bytes is not None and args.memory_limit_bytes < 1:
        parser.error("--memory-limit-bytes must be a positive integer")

    args.kissat = shutil.which(args.kissat)
    if not args.kissat:
        parser.error("Kissat executable not found")
    args.trace_driver = shutil.which(args.trace_driver)
    if not args.trace_driver:
        parser.error("C trace driver executable not found")

    def interrupt(_signal, _frame):
        raise KeyboardInterrupt

    previous_handler = signal.getsignal(signal.SIGTERM)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        args.output.mkdir(parents=True, exist_ok=True)
        with (args.output / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return run_batch(args)
    except BlockingIOError:
        parser.exit(1, "another process is using this output directory\n")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    except KeyboardInterrupt:
        return 130
    finally:
        signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    raise SystemExit(main())
