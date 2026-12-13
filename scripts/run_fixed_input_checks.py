"""Run resumable Kissat checks on a fixed, published collision pair."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
from itertools import chain
import json
from math import isfinite
from pathlib import Path
import random
import shutil
import signal
import subprocess
from tempfile import mkdtemp
from threading import Event
from time import monotonic

from encoder.__main__ import clause_body
from encoder.collision import encode_collision
from scripts.summarize_experiment import CONFIGS


FIELDS = ("mode", "config", "seed", "pair", "status", "solver_seconds", "verified",
          "workers", "started_at", "finished_at", "cnf_sha256", "input_mapping_sha256", "attempt", "error")


def digest(data):
    return sha256(data).hexdigest()


def atomic_write(path, write):
    scratch = path.with_suffix(path.suffix + ".tmp")
    with scratch.open("w", encoding="utf-8", newline="") as stream:
        write(stream)
    scratch.replace(path)


def save_json(path, data):
    atomic_write(path, lambda stream: json.dump(data, stream, indent=2, sort_keys=True))


def fixed_batch(configs, driver, pair_number):
    pairs = subprocess.check_output([driver, "--pairs"], text=True).splitlines()
    start = (pair_number - 3) * 2
    pair = tuple(bytes.fromhex(line) for line in pairs[start:start + 2])
    if len(pair) != 2 or any(len(block) != 64 for block in pair) or pair[0] == pair[1]:
        raise ValueError("C driver did not return two distinct reference blocks")
    cnf, messages, groups = encode_collision()
    inputs = tuple(tuple(chain.from_iterable(trace["W"][:16])) for trace in messages.values())
    # Every job formula includes unit clauses for all 1,024 original input bits.
    pins = []
    for literals, block in zip(inputs, pair):
        for index in range(16):
            word = int.from_bytes(block[4 * index:4 * index + 4], "big")
            for bit, lit in enumerate(literals[32 * index:32 * index + 32]):
                pins.append((lit if word & (1 << bit) else -lit,))
    formulas = {}
    for mask in configs:
        clauses = cnf.clauses + pins
        for flag, group in zip(mask, groups):
            if flag == "1":
                clauses.extend(group)
        formulas[mask] = f"p cnf {cnf.nvars} {len(clauses)}\n".encode() + clause_body(clauses)
    return pair, inputs, formulas


def decode_fixed_pair(stdout, inputs, expected):
    needed = {abs(lit) for bits in inputs for lit in bits}
    values = {}
    for line in stdout.splitlines():
        if line.startswith("v "):
            for token in line.split()[1:]:
                literal = int(token)
                variable = abs(literal)
                if variable in needed:
                    value = literal > 0
                    if values.setdefault(variable, value) != value:
                        raise ValueError("conflicting input literals from Kissat")
    if values.keys() != needed:
        raise ValueError("incomplete input literals from Kissat")
    decoded = []
    for bits in inputs:
        block = bytearray()
        for start in range(0, 512, 32):
            word = sum((values[abs(lit)] == (lit > 0)) << i
                       for i, lit in enumerate(bits[start:start + 32]))
            block.extend(word.to_bytes(4, "big"))
        decoded.append(bytes(block))
    if tuple(decoded) != expected:
        raise ValueError("decoded inputs differ from the pinned reference pair")
    return decoded


def schedule(configs, seeds, schedule_seed):
    jobs = []
    for seed in seeds:
        block = sorted(configs)
        random.Random(f"{schedule_seed}:{seed}").shuffle(block)
        jobs.extend([mask, seed] for mask in block)
    return jobs


def wait_for_solver(solver, deadline, stop):
    """Return whether the expired deadline required killing the process."""
    while not stop.is_set():
        remaining = deadline - monotonic()
        if remaining <= 0:
            if solver.poll() is not None:
                return False
            solver.kill()
            # Preserve the normal result if the process exited before kill arrived.
            return solver.wait() == -signal.SIGKILL
        try:
            solver.wait(timeout=min(remaining, 0.1))
        except subprocess.TimeoutExpired:
            continue
        return False
    solver.kill()
    solver.wait()
    return False


def run_job(job, mask, seed, args, inputs, pair, formula, stop):
    if stop.is_set():
        return
    attempt = Path(mkdtemp(prefix="attempt-", dir=job))
    row = dict(mode="fixed_input", config=mask, seed=seed, pair=args.pair, status="ERROR",
               solver_seconds="", verified="", workers=args.jobs,
               cnf_sha256=digest(formula), input_mapping_sha256=digest(json.dumps(inputs).encode()),
               attempt=attempt.name, error="")
    problem = attempt / "fixed.cnf"
    problem.write_bytes(formula)
    stdout = attempt / "stdout.log"
    row["started_at"] = datetime.now(timezone.utc).isoformat()
    start = monotonic()
    try:
        with stdout.open("wb") as output, (attempt / "stderr.log").open("wb") as errors:
            with subprocess.Popen([args.kissat, f"--seed={seed}", problem], stdout=output, stderr=errors) as solver:
                if wait_for_solver(solver, start + args.timeout, stop):
                    row["status"] = "TIMEOUT"
                row["solver_seconds"] = monotonic() - start

        if stop.is_set():
            return
        if row["status"] != "TIMEOUT":
            log = stdout.read_text(encoding="utf-8", errors="replace")
            result = {0: ("UNKNOWN", "UNKNOWN"), 10: ("SAT", "SATISFIABLE"),
                      20: ("UNSAT", "UNSATISFIABLE")}.get(solver.returncode)
            if result is None or f"s {result[1]}" not in log.splitlines():
                raise ValueError(f"invalid Kissat result (exit {solver.returncode})")
            row["status"] = result[0]
            if row["status"] != "SAT":
                raise ValueError(f"fixed reference pair unexpectedly returned {row['status']}")
            left, right = decode_fixed_pair(log, inputs, pair)
            traces = [subprocess.check_output([args.trace_driver], input=block, timeout=10).splitlines()
                      for block in (left, right)]
            if any(len(trace) != 21 for trace in traces) or traces[0][-2:] != traces[1][-2:]:
                raise ValueError("C reference did not confirm both final-state equalities")
            row["verified"] = "yes"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        row["error"] = str(error)
    finally:
        problem.unlink(missing_ok=True)
    row["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(attempt / "result.json", row)
    save_json(job / "result.json", row)


def existing_results(jobs):
    results = {}
    for key, job in jobs.items():
        path = job / "result.json"
        if path.exists():
            row = json.loads(path.read_text(encoding="utf-8"))
            if "mapping_sha256" in row:
                row["input_mapping_sha256"] = row.pop("mapping_sha256")
            results[key] = row
    return results


def run_batch(args):
    pair, inputs, formulas = fixed_batch(args.configs, args.trace_driver, args.pair)
    version = subprocess.check_output([args.kissat, "--version"], text=True).strip()
    if version != "4.0.4":
        raise ValueError(f"expected Kissat 4.0.4, got {version!r}")
    schedule_seed = 0 if args.schedule_seed is None else args.schedule_seed
    planned = schedule(args.configs, args.seeds, schedule_seed)
    manifest = dict(mode="fixed_input", configs=args.configs, seeds=args.seeds, pair=args.pair,
                    timeout_seconds=args.timeout, solver_version=version,
                    schedule_seed=schedule_seed, planned_jobs=planned,
                    solver_sha256=digest(Path(args.kissat).read_bytes()),
                    c_driver_sha256=digest(Path(args.trace_driver).read_bytes()),
                    input_mapping_sha256=digest(json.dumps(inputs).encode()),
                    cnf_sha256={mask: digest(data) for mask, data in formulas.items()})
    path = args.output / "manifest.json"
    if path.exists():
        stored = json.loads(path.read_text(encoding="utf-8"))
        if stored != manifest:
            legacy = manifest.copy()
            legacy.pop("schedule_seed")
            legacy.pop("planned_jobs")
            legacy["mapping_sha256"] = legacy.pop("input_mapping_sha256")
            if stored != legacy or args.schedule_seed is not None:
                raise ValueError("output manifest differs; use the original parameters or a new directory")
            # Older batches resume with their original configuration-major order.
            planned = [(mask, seed) for mask in args.configs for seed in args.seeds]
    else:
        save_json(path, manifest)
    jobs = {(mask, seed): args.output / mask / str(seed) for mask, seed in planned}
    existing = existing_results(jobs)
    stop = Event()
    interrupted = False
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        try:
            futures = []
            for key, job in jobs.items():
                if key in existing and not existing[key]["error"]:
                    continue
                mask, seed = key
                job.mkdir(parents=True, exist_ok=True)
                futures.append(pool.submit(run_job, job, mask, seed, args,
                                           inputs, pair, formulas[mask], stop))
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
        writer.writerows(sorted(results.values(), key=lambda row: (row["started_at"], row["config"], row["seed"])))

    atomic_write(args.output / "runs.csv", write_csv)
    bad = sum(bool(row["error"]) for row in results.values())
    print(f"{len(results)}/{len(jobs)} results, {bad} errors; CSV at {args.output / 'runs.csv'}")
    return 130 if interrupted else int(bad > 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--configs", nargs="+", choices=CONFIGS, default=list(CONFIGS))
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--jobs", "--workers", type=int, default=1)
    parser.add_argument("--schedule-seed", type=int, help="shuffle configurations per seed (default 0 for new batches)")
    parser.add_argument("--pair", type=int, choices=(3, 4), default=3)
    parser.add_argument("--kissat", default="kissat")
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    args = parser.parse_args()
    if args.jobs < 1 or not isfinite(args.timeout) or args.timeout <= 0 or min(args.seeds) < 0:
        parser.error("jobs and timeout must be positive and seeds nonnegative")
    if len(set(args.configs)) != len(args.configs) or len(set(args.seeds)) != len(args.seeds):
        parser.error("duplicate configurations or seeds")
    args.kissat = shutil.which(args.kissat)
    if not args.kissat:
        parser.error("Kissat executable not found")
    args.trace_driver = shutil.which(args.trace_driver)
    if not args.trace_driver:
        parser.error("C trace driver executable not found")

    def interrupt(_signal, _frame):
        raise KeyboardInterrupt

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


if __name__ == "__main__":
    raise SystemExit(main())
