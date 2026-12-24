"""Run resumable exploratory follow-up batches over A/B/C constraint variants.

Plans are described in docs/followups/round1/FOLLOWUP_DESIGN.md and defined in
scripts/followup.py. Each batch writes its own manifest, CNFs, per-run logs and
runs.csv, and is reported apart from the formal eight-configuration results.
The solver invocation, timeout handling, witness decoding and resume rules are
those of scripts/run_experiment.py; every SAT witness is re-verified by the C
reference driver, including each constraint atom of its variant.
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
import shutil
import signal
import subprocess
from tempfile import mkdtemp
from threading import Event
from time import monotonic

from scripts.followup import (
    ALL_PLANS, DEFAULT_SEEDS, V2_FIELDS, cnf_filename, format_deviations, ordered_atoms, pair_evidence,
    parse_variant, table1, validate_variants, verify_variant_batch, violated_atoms,
    write_variant_batch,
)
from scripts.run_experiment import (
    atomic_write, decode_witness, detect_cpu, detect_git_revision, digest,
    parse_kissat_stats, resolve_memory_limit, save_json, schedule, wait_for_solver,
)

FIELDS = (
    "phase", "plan", "variant", "seed", "schedule_order", "status", "solver_seconds",
    "decode_seconds", "verify_seconds", "verified", "working_equal", "output_equal",
    "variant_match", "violated_atoms", "table1_words", "table1_match", "deviations",
    "delta_w", "group_c_m1_flags", "group_c_m2_flags", "conflicts", "decisions",
    "propagations", "max_rss_bytes", "workers", "nvars", "nclauses", "started_at",
    "finished_at", "cnf_sha256", "mapping_sha256", "attempt", "m1_hex", "m2_hex", "error",
)


def verify_variant_pair(driver, reference, atoms, left, right):
    evidence = pair_evidence(driver, left, right, reference)
    verdict = evidence["verdict"]
    if not verdict["distinct"]:
        raise ValueError("C reference rejected candidate: M1 and M2 are identical")
    if not verdict["working_equal"]:
        raise ValueError("C reference rejected candidate: 18-step working states differ")
    if not verdict["output_equal"]:
        raise ValueError("C reference rejected candidate: 18-step compression outputs differ")
    violated = violated_atoms(evidence, atoms)
    if violated:
        raise ValueError(f"C reference rejected candidate: variant atoms violated {violated}")
    return evidence


def run_job(job, order, variant, seed, args, ctx, stop):
    if stop.is_set():
        return
    attempt = Path(mkdtemp(prefix="attempt-", dir=job))
    row = {field: "" for field in FIELDS}
    row.update(
        phase="followup", plan=args.plan, variant=variant, seed=seed, schedule_order=order,
        status="ERROR", workers=args.jobs, nvars=ctx["mapping"]["nvars"],
        nclauses=ctx["nclauses"][variant], cnf_sha256=ctx["cnf_hashes"][variant],
        mapping_sha256=ctx["mapping_sha"], attempt=attempt.name,
    )
    stdout, stderr = attempt / "stdout.log", attempt / "stderr.log"
    command = [*ctx["solver_prefix"], args.kissat, f"--seed={seed}", *args.solver_option,
               str(ctx["cnf_dir"] / cnf_filename(variant))]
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
            outcome = {0: ("UNKNOWN", "UNKNOWN"), 10: ("SAT", "SATISFIABLE"),
                       20: ("UNSAT", "UNSATISFIABLE")}.get(solver.returncode)
            if outcome is None or f"s {outcome[1]}" not in log.splitlines():
                raise ValueError(f"invalid Kissat result (exit {solver.returncode})")
            row["status"] = outcome[0]
            if outcome[0] == "SAT":
                row["status"] = "ERROR"
                decode_start = monotonic()
                left, right = decode_witness(log, ctx["mapping"])
                row["decode_seconds"] = monotonic() - decode_start
                verify_start = monotonic()
                evidence = verify_variant_pair(args.trace_driver, ctx["reference"],
                                               parse_variant(variant), left, right)
                row["verify_seconds"] = monotonic() - verify_start
                verdict = evidence["verdict"]
                row.update(
                    status="SAT", verified="yes", working_equal="yes", output_equal="yes",
                    variant_match="yes", violated_atoms="",
                    table1_words=verdict["table1_words"],
                    table1_match="yes" if verdict["table1_match"] else "no",
                    deviations=format_deviations(evidence["deviations"]),
                    delta_w=":".join(f"{row_[0]:08x}" for row_ in evidence["xor"]),
                    group_c_m1_flags=evidence["flags"][0], group_c_m2_flags=evidence["flags"][1],
                    m1_hex=left.hex(), m2_hex=right.hex(),
                )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        row.update(status="ERROR", verified="", error=str(error))
    row["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(attempt / "result.json", row)
    save_json(job / "result.json", row)


def v2_manifest_fields(plan, variants):
    """The pre-specified Round 2 families restricted to the variants in this batch."""
    present = set(variants)
    fields = {}
    for field in V2_FIELDS:
        if field not in plan:
            continue
        value = plan[field]
        if field.endswith("_contrasts") and field != "interaction_contrasts":
            value = [list(row) for row in value if set(row[1:]) <= present]
        elif field == "interaction_contrasts":
            value = [[name, list(first), list(second)] for name, first, second in value
                     if set(first) | set(second) <= present]
        elif field == "aliases":
            value = {k: v for k, v in value.items() if k in present}
        elif isinstance(value, tuple):
            value = list(value)
        fields[field] = value
    return fields


def run_batch(args):
    plan = ALL_PLANS[args.plan]
    variants = list(args.variants or plan["variants"])
    validate_variants(variants)
    seeds = list(args.seeds or plan.get("default_seeds", DEFAULT_SEEDS))
    overlap = sorted(set(seeds).intersection(plan["disjoint_from"]))
    if overlap:
        raise ValueError(f"plan {args.plan} needs seeds unused by earlier batches; overlap {overlap[:5]}")

    memory_limit_bytes, enforced, solver_prefix = resolve_memory_limit(args.memory_limit_bytes)
    version = subprocess.check_output([*solver_prefix, args.kissat, "--version"], text=True).strip()
    if version != "4.0.4":
        raise ValueError(f"expected Kissat 4.0.4, got {version!r}")

    cnf_dir = args.output / "cnf"
    generated_seconds = 0.0
    if not cnf_dir.exists():
        start = monotonic()
        write_variant_batch(cnf_dir, variants)
        generated_seconds = round(monotonic() - start, 6)
    mapping, mapping_sha, base_sha, cnf_hashes, nclauses = verify_variant_batch(cnf_dir, variants)

    manifest = dict(
        phase="followup",
        plan=args.plan,
        source=plan.get("source", "docs/followups/round1/FOLLOWUP_DESIGN.md"),
        variants={name: ordered_atoms(parse_variant(name)) for name in variants},
        contrasts=[list(pair) for pair in plan["contrasts"] if set(pair) <= set(variants)],
        rule_variants=[name for name in plan["rule_variants"] if name in variants],
        control_groups={bg: names for bg, names in plan.get("control_groups", {}).items()
                        if set(names) <= set(variants)},
        seeds=seeds,
        timeout_seconds=int(args.timeout) if args.timeout.is_integer() else args.timeout,
        workers=args.jobs,
        environment=dict(cpu=detect_cpu(), os=platform.platform(),
                         memory_limit_bytes=memory_limit_bytes, memory_limit_enforced=enforced),
        solver_options=list(args.solver_option),
        git_revision=detect_git_revision(args.git_revision),
        schedule_seed=args.schedule_seed,
        planned_jobs=schedule(variants, seeds, args.schedule_seed),
        solver_version=version,
        solver_sha256=digest(Path(args.kissat).read_bytes()),
        c_driver_sha256=digest(Path(args.trace_driver).read_bytes()),
        mapping_sha256=mapping_sha,
        base_body_sha256=base_sha,
        cnf_sha256=cnf_hashes,
        nvars=mapping["nvars"],
        nclauses=nclauses,
        cnf_generation_seconds=generated_seconds,
    )
    if "primary_contrasts" in plan:
        # Round 2 plans only, so Round 1 manifests keep their exact keys.
        manifest.update(v2_manifest_fields(plan, variants), python_version=platform.python_version())
    manifest_path = args.output / "manifest.json"
    if manifest_path.exists():
        stored = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["cnf_generation_seconds"] = stored.get("cnf_generation_seconds", generated_seconds)
        if stored != manifest:
            raise ValueError("output manifest differs; use the original parameters and environment or a new directory")
    else:
        save_json(manifest_path, manifest)

    ctx = dict(mapping=mapping, mapping_sha=mapping_sha, cnf_hashes=cnf_hashes, nclauses=nclauses,
               cnf_dir=cnf_dir, solver_prefix=solver_prefix, reference=table1(args.trace_driver))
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new or resumed batch directory")
    parser.add_argument("--plan", choices=sorted(ALL_PLANS), required=True)
    parser.add_argument("--variants", nargs="+",
                        help="override the plan's variant list (see scripts/followup.py for the grammar)")
    parser.add_argument("--seeds", nargs="+", type=int,
                        help=f"shared solver seeds (default: the plan's seeds, {DEFAULT_SEEDS[0]}.."
                             f"{DEFAULT_SEEDS[-1]} for Round 1 plans)")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--jobs", "--workers", dest="jobs", type=int, default=1)
    parser.add_argument("--schedule-seed", type=int, default=0)
    parser.add_argument("--solver-option", action="append", default=[],
                        help="additional Kissat CLI option (repeatable; do not pass --seed)")
    parser.add_argument("--memory-limit-bytes", type=int)
    parser.add_argument("--git-revision")
    parser.add_argument("--kissat", default="kissat")
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.jobs < 1 or not isfinite(args.timeout) or args.timeout <= 0:
        parser.error("jobs and timeout must be positive and finite")
    if args.seeds is not None and (min(args.seeds) < 0 or len(set(args.seeds)) != len(args.seeds)):
        parser.error("seeds must be distinct nonnegative integers")
    if any(opt == "--seed" or opt.startswith("--seed=") for opt in args.solver_option):
        parser.error("--solver-option must not override per-run --seed")
    args.kissat = shutil.which(args.kissat)
    if not args.kissat:
        parser.error("Kissat executable not found")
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
        parser.exit(1, "another process is using this output directory\n")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    except KeyboardInterrupt:
        return 130
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
