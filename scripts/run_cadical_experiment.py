"""Run resumable CaDiCaL batches over the P1 variants (Follow-up Round 2, project P1).

See docs/followups/round2/FOLLOWUP_P1_CADICAL.md. This is a separate runner so
that the Kissat runners and their manifests stay unchanged. It reuses their
CNF, decoding, scheduling, timeout and verification helpers read-only:
every variant CNF comes from scripts/followup.py and is checked byte for byte
before a batch starts or resumes, and every SAT witness is decoded through
mapping.json and re-verified, atom by atom, by the C reference driver.

Phases: pilot (seeds 1-5), formal (seeds 101-200) and diagnostic, a run with
a fixed conflict budget (--conflict-limit, CaDiCaL -c) to see whether
--seed changes the search when the wall clock plays no part (decision D5).
A run that reaches the timeout without an 's' status line is a TIMEOUT
whatever its exit code; CaDiCaL prints its statistics on SIGTERM and they
are kept. CaDiCaL reports the peak RSS in MB derived from ru_maxrss; on macOS
ru_maxrss is in bytes, so the value is 1024 times too large there. It is a
resource monitor only.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import fcntl
import json
from math import isfinite
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
from tempfile import mkdtemp
from threading import Event
from time import monotonic

from scripts.followup import (
    cnf_filename, format_deviations, ordered_atoms, parse_variant, table1, validate_variants,
    verify_variant_batch, write_variant_batch,
)
from scripts.run_experiment import (
    atomic_write, decode_witness, detect_cpu, detect_git_revision, digest, resolve_memory_limit,
    save_json, schedule, wait_for_solver,
)
from scripts.run_followup import FIELDS, verify_variant_pair

SOURCE = "docs/followups/round2/FOLLOWUP_P1_CADICAL.md"
CADICAL_VERSION = "2.2.1"
CADICAL_COMMIT = "4198d817d0dcde5b1240eefbff70b555b7df2af9"  # rel-2.2.1 (decision D1)
P1_VARIANTS = ("none", "C", "B", "B+C", "A", "A+C", "A+B", "A+B+C", "B+Cs9+Cs10")
SEEDS = {"pilot": tuple(range(1, 6)), "formal": tuple(range(101, 201)), "diagnostic": tuple(range(1, 6))}
STAT_PATTERNS = {
    "conflicts": re.compile(r"^c conflicts:\s+(\d+)\b", re.M),
    "decisions": re.compile(r"^c decisions:\s+(\d+)\b", re.M),
    "propagations": re.compile(r"^c propagations:\s+(\d+)\b", re.M),
}
RSS_PATTERN = re.compile(r"^c maximum resident set size of process:\s+([0-9.]+)\s+MB\b", re.M)
OUTCOMES = {0: ("UNKNOWN", "UNKNOWN"), 10: ("SAT", "SATISFIABLE"), 20: ("UNSAT", "UNSATISFIABLE")}


def parse_cadical_stats(stdout_text):
    """conflicts, decisions, propagations and max_rss_bytes; missing values stay empty."""
    stats = {key: int(m.group(1)) if (m := pattern.search(stdout_text)) else ""
             for key, pattern in STAT_PATTERNS.items()}
    rss = RSS_PATTERN.search(stdout_text)
    stats["max_rss_bytes"] = round(float(rss.group(1)) * 1024 * 1024) if rss else ""
    return stats


def status_line(stdout_text):
    for line in stdout_text.splitlines():
        if line.startswith("s "):
            return line[2:].strip()
    return None


def classify(returncode, stdout_text, signalled, elapsed, timeout, *, budget=False):
    """Map a finished CaDiCaL run to SAT / UNSAT / UNKNOWN / TIMEOUT, or raise.

    A run stopped by a conflict budget (--conflict-limit) exits 0 and prints no
    's' status line at all, so that pair means UNKNOWN only when a budget is set;
    without one it is an error, never a silent unsolved run.

    A status line always wins over the clock and over the signal. CaDiCaL prints
    no 's' line when it is terminated, so a timeout still has none, but a run
    that printed 's SATISFIABLE' and only then met the deadline keeps its result:
    it is decoded and verified, and its PAR2 scores it as unsolved because
    seconds > timeout (Late SAT). The same rule keeps an unexpected
    's UNSATISFIABLE' visible instead of burying it in the timeouts.
    """
    line = status_line(stdout_text)
    if line is None and (signalled or elapsed >= timeout):
        return "TIMEOUT"
    if line is None and returncode == 0 and budget:
        return "UNKNOWN"
    outcome = OUTCOMES.get(returncode)
    if outcome is None or line != outcome[1]:
        raise ValueError(f"invalid CaDiCaL result (exit {returncode}, status line {line!r})")
    return outcome[0]


def solver_build(binary):
    """Commit, compiler and flags of a CaDiCaL build tree (binary at <tree>/build/cadical)."""
    tree = Path(binary).resolve().parent.parent
    commit = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True)
    makefile = tree / "build" / "makefile"
    text = makefile.read_text(encoding="utf-8") if makefile.exists() else ""
    cxx = re.search(r"^CXX=(.*)$", text, re.M)
    flags = re.search(r"^CXXFLAGS=(.*)$", text, re.M)
    compiler = ""
    if cxx:
        try:
            compiler = subprocess.check_output([cxx.group(1).split()[0], "--version"], text=True,
                                               stderr=subprocess.STDOUT).splitlines()[0]
        except (OSError, subprocess.CalledProcessError):
            compiler = cxx.group(1)
    return dict(solver_commit=commit.stdout.strip() if commit.returncode == 0 else "",
                solver_compiler=compiler, solver_build_flags=flags.group(1) if flags else "")


def run_job(job, order, variant, seed, args, ctx, stop):
    if stop.is_set():
        return
    attempt = Path(mkdtemp(prefix="attempt-", dir=job))
    row = {field: "" for field in FIELDS}
    row.update(
        phase=args.phase, plan="cadical", variant=variant, seed=seed, schedule_order=order,
        status="ERROR", workers=args.jobs, nvars=ctx["mapping"]["nvars"],
        nclauses=ctx["nclauses"][variant], cnf_sha256=ctx["cnf_hashes"][variant],
        mapping_sha256=ctx["mapping_sha"], attempt=attempt.name,
    )
    stdout, stderr = attempt / "stdout.log", attempt / "stderr.log"
    command = [*ctx["solver_prefix"], args.cadical, f"--seed={seed}", *ctx["solver_options"],
               str(ctx["cnf_dir"] / cnf_filename(variant))]
    row["started_at"] = datetime.now(timezone.utc).isoformat()
    start = monotonic()
    try:
        with stdout.open("wb") as out_stream, stderr.open("wb") as err_stream:
            with subprocess.Popen(command, stdout=out_stream, stderr=err_stream) as solver:
                signalled = wait_for_solver(solver, start + args.timeout, stop)
                row["solver_seconds"] = elapsed = monotonic() - start
        if stop.is_set():
            return
        log = stdout.read_text(encoding="utf-8", errors="replace")
        row.update(parse_cadical_stats(log))
        row["status"] = classify(solver.returncode, log, signalled, elapsed, args.timeout,
                                 budget=args.conflict_limit is not None)
        if row["status"] == "SAT":
            row["status"] = "ERROR"
            decode_start = monotonic()
            left, right = decode_witness(log, ctx["mapping"])
            row["decode_seconds"] = monotonic() - decode_start
            verify_start = monotonic()
            evidence = verify_variant_pair(args.trace_driver, ctx["reference"], parse_variant(variant), left, right)
            row["verify_seconds"] = monotonic() - verify_start
            verdict = evidence["verdict"]
            row.update(
                status="SAT", verified="yes", working_equal="yes", output_equal="yes",
                variant_match="yes", violated_atoms="", table1_words=verdict["table1_words"],
                table1_match="yes" if verdict["table1_match"] else "no",
                deviations=format_deviations(evidence["deviations"]),
                delta_w=":".join(f"{word[0]:08x}" for word in evidence["xor"]),
                group_c_m1_flags=evidence["flags"][0], group_c_m2_flags=evidence["flags"][1],
                m1_hex=left.hex(), m2_hex=right.hex(),
            )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        row.update(status="ERROR", verified="", error=str(error))
    row["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(attempt / "result.json", row)
    save_json(job / "result.json", row)


def run_batch(args):
    variants = list(args.variants or P1_VARIANTS)
    validate_variants(variants)
    seeds = list(args.seeds or SEEDS[args.phase])
    shard_seeds = list(seeds) if args.shard_seeds is None else list(args.shard_seeds)
    if not set(shard_seeds) <= set(seeds):
        raise ValueError("--shard-seeds must be a subset of --seeds")
    if (args.phase == "diagnostic") != (args.conflict_limit is not None):
        raise ValueError("--conflict-limit is required for, and only for, the diagnostic phase")
    solver_options = list(args.solver_option)
    if args.conflict_limit is not None:
        solver_options += ["-c", str(args.conflict_limit)]

    memory_limit_bytes, enforced, solver_prefix = resolve_memory_limit(args.memory_limit_bytes)
    version = subprocess.check_output([*solver_prefix, args.cadical, "--version"], text=True).strip()
    if version != CADICAL_VERSION:
        raise ValueError(f"expected CaDiCaL {CADICAL_VERSION}, got {version!r}")
    build = solver_build(args.cadical)
    if build["solver_commit"] != CADICAL_COMMIT:
        raise ValueError(f"expected CaDiCaL commit {CADICAL_COMMIT}, got {build['solver_commit']!r}")

    cnf_dir = args.output / "cnf"
    generated_seconds = 0.0
    if not cnf_dir.exists():
        start = monotonic()
        write_variant_batch(cnf_dir, variants)
        generated_seconds = round(monotonic() - start, 6)
    mapping, mapping_sha, base_sha, cnf_hashes, nclauses = verify_variant_batch(cnf_dir, variants)

    manifest = dict(
        phase=args.phase,
        plan="cadical",
        source=SOURCE,
        variants={name: ordered_atoms(parse_variant(name)) for name in variants},
        seeds=seeds,
        shard_seeds=shard_seeds,
        timeout_seconds=int(args.timeout) if args.timeout.is_integer() else args.timeout,
        workers=args.jobs,
        environment=dict(cpu=detect_cpu(), os=platform.platform(),
                         memory_limit_bytes=memory_limit_bytes, memory_limit_enforced=enforced),
        solver_name="cadical",
        solver_version=version,
        solver_sha256=digest(Path(args.cadical).read_bytes()),
        solver_options=solver_options,
        rss_source="cadical_stdout_mb",
        python_version=platform.python_version(),
        git_revision=detect_git_revision(args.git_revision),
        schedule_seed=args.schedule_seed,
        planned_jobs=schedule(variants, shard_seeds, args.schedule_seed),
        c_driver_sha256=digest(Path(args.trace_driver).read_bytes()),
        mapping_sha256=mapping_sha,
        base_body_sha256=base_sha,
        cnf_sha256=cnf_hashes,
        nvars=mapping["nvars"],
        nclauses=nclauses,
        cnf_generation_seconds=generated_seconds,
        **build,
    )
    manifest_path = args.output / "manifest.json"
    if manifest_path.exists():
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["cnf_generation_seconds"] = stored.get("cnf_generation_seconds", generated_seconds)
        if stored != manifest:
            raise ValueError("output manifest differs; use the original parameters and environment or a new directory")
    else:
        save_json(manifest_path, manifest)

    ctx = dict(mapping=mapping, mapping_sha=mapping_sha, cnf_hashes=cnf_hashes, nclauses=nclauses,
               cnf_dir=cnf_dir, solver_prefix=solver_prefix, solver_options=solver_options,
               reference=table1(args.trace_driver))
    jobs = {(variant, seed): (args.output / "runs" / variant / str(seed), order)
            for order, (variant, seed) in enumerate(manifest["planned_jobs"], start=1)}

    def existing():
        found = {}
        for key, (job, _) in jobs.items():
            path = job / "result.json"
            if path.exists():
                found[key] = json.loads(path.read_text(encoding="utf-8"))
        return found

    done = existing()
    stop = Event()
    interrupted = False
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = []
        try:
            for (variant, seed), (job, order) in jobs.items():
                if (variant, seed) in done and not done[variant, seed].get("error"):
                    continue
                job.mkdir(parents=True, exist_ok=True)
                futures.append(pool.submit(run_job, job, order, variant, seed, args, ctx, stop))
            for future in futures:
                future.result()
        except KeyboardInterrupt:
            interrupted = True
            stop.set()
            for future in futures:
                future.cancel()

    results = existing()

    def write_csv(stream):
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        for row in sorted(results.values(), key=lambda r: (r["started_at"], int(r["schedule_order"]))):
            writer.writerow({field: row.get(field, "") for field in FIELDS})

    atomic_write(args.output / "runs.csv", write_csv)
    bad = sum(bool(row.get("error")) for row in results.values())
    unsat = sum(row.get("status") == "UNSAT" for row in results.values())
    note = f", {unsat} UNSAT (every variant has known witnesses: check setup!)" if unsat else ""
    print(f"{len(results)}/{len(jobs)} results, {bad} errors{note}; CSV at {args.output / 'runs.csv'}")
    return 130 if interrupted else int(bad > 0 or unsat > 0)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="new or resumed batch directory")
    parser.add_argument("--phase", choices=sorted(SEEDS), required=True)
    parser.add_argument("--variants", nargs="+", help=f"default: {' '.join(P1_VARIANTS)}")
    parser.add_argument("--seeds", nargs="+", type=int, help="shared solver seeds (default: by phase)")
    parser.add_argument("--shard-seeds", nargs="+", type=int,
                        help="optional subset of --seeds executed by this batch for multi-machine sharding")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--jobs", "--workers", dest="jobs", type=int, default=1)
    parser.add_argument("--schedule-seed", type=int, default=0)
    parser.add_argument("--solver-option", action="append", default=[],
                        help="additional CaDiCaL option (repeatable; do not pass --seed); lock before Formal")
    parser.add_argument("--conflict-limit", type=int, help="diagnostic phase only: CaDiCaL -c budget")
    parser.add_argument("--memory-limit-bytes", type=int)
    parser.add_argument("--git-revision")
    parser.add_argument("--cadical", default="build/cadical-2.2.1/build/cadical")
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.jobs < 1 or not isfinite(args.timeout) or args.timeout <= 0:
        parser.error("jobs and timeout must be positive and finite")
    for name in ("seeds", "shard_seeds"):
        values = getattr(args, name)
        if values is not None and (min(values) < 0 or len(set(values)) != len(values)):
            parser.error(f"{name.replace('_', '-')} must be distinct nonnegative integers")
    if any(opt == "--seed" or opt.startswith("--seed=") for opt in args.solver_option):
        parser.error("--solver-option must not override per-run --seed")
    if args.conflict_limit is not None and args.conflict_limit < 1:
        parser.error("--conflict-limit must be positive")
    args.cadical = shutil.which(args.cadical)
    if not args.cadical:
        parser.error("CaDiCaL executable not found")
    args.trace_driver = shutil.which(args.trace_driver)
    if not args.trace_driver:
        parser.error("C trace driver executable not found")

    def interrupt(_signal, _frame):
        raise KeyboardInterrupt

    previous = signal.getsignal(signal.SIGTERM)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        args.output.mkdir(parents=True, exist_ok=True)
        with (args.output / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return run_batch(args)
    except BlockingIOError:
        parser.exit(1, f"{parser.prog}: another run holds {args.output / '.lock'}\n")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
