"""Summarize a completed eight-configuration experiment from recorded data."""

import argparse
import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import isfinite
from pathlib import Path
from statistics import mean, median


CONFIGS = tuple(f"{number:03b}" for number in range(8))
SEEDS = {"pilot": range(1, 6), "formal": range(101, 131)}
STATUSES = ("SAT", "UNSAT", "UNKNOWN", "TIMEOUT")
FIELDS = {"config", "seed", "status", "solver_seconds", "verified",
          "cnf_sha256", "mapping_sha256"}


@dataclass(frozen=True)
class Run:
    status: str
    seconds: float

    @property
    def success(self):
        # The input checks require independent verification for every SAT row.
        return self.status == "SAT"

    def par2(self, timeout):
        return self.seconds if self.success else 2 * timeout


def check_digest(digest, name):
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


def read_manifest(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("phase") not in ("pilot", "formal"):
        raise ValueError("manifest phase must be pilot or formal")
    limits = (60,) if manifest["phase"] == "pilot" else (60, 300)
    timeout = manifest.get("timeout_seconds")
    if type(timeout) is not int or timeout not in limits:
        raise ValueError(f"timeout_seconds for {manifest['phase']} must be in {limits}")
    if manifest.get("solver_version") != "4.0.4":
        raise ValueError("solver_version must be 4.0.4")
    for field in ("solver_sha256", "mapping_sha256"):
        check_digest(manifest.get(field), field)
    hashes = manifest.get("cnf_sha256")
    if not isinstance(hashes, dict) or set(hashes) != set(CONFIGS):
        raise ValueError("cnf_sha256 must contain exactly the eight configurations")
    for mask, digest in hashes.items():
        check_digest(digest, f"cnf_sha256[{mask}]")
    return manifest


def read_run(row, manifest):
    if row.get("mode") == "fixed_input":
        raise ValueError("fixed-input validation runs do not belong in a pilot or formal report")
    key = (row["config"], int(row["seed"]))
    mask, seed = key
    if mask not in CONFIGS or seed not in SEEDS[manifest["phase"]]:
        raise ValueError(f"unexpected configuration/seed {mask}/{seed}")
    if row["cnf_sha256"] != manifest["cnf_sha256"][mask]:
        raise ValueError(f"CNF digest mismatch for {mask}")
    if row["mapping_sha256"] != manifest["mapping_sha256"]:
        raise ValueError("mapping digest mismatch")

    status = row["status"]
    if status not in STATUSES:
        raise ValueError(f"unresolved or unsupported result {status!r}")
    if row["verified"] != ("yes" if status == "SAT" else ""):
        raise ValueError("verified must be yes for SAT and empty otherwise")
    seconds = float(row["solver_seconds"])
    if not isfinite(seconds) or seconds < 0:
        raise ValueError("solver_seconds must be finite and nonnegative")
    timeout = manifest["timeout_seconds"]
    if (status == "TIMEOUT" and seconds < timeout) or (status != "TIMEOUT" and seconds > timeout):
        raise ValueError("solver_seconds disagrees with status and time limit")
    return key, Run(status, seconds)


def read_runs(path, manifest):
    runs = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not FIELDS.issubset(fields):
            raise ValueError("CSV requires unique columns including " + ", ".join(sorted(FIELDS)))
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("row length differs from the CSV header")
                key, run = read_run(row, manifest)
                if key in runs:
                    raise ValueError(f"duplicate configuration/seed {key[0]}/{key[1]}")
            except ValueError as error:
                raise ValueError(f"CSV line {reader.line_num}: {error}") from error
            runs[key] = run
    missing = [(mask, seed) for mask in CONFIGS for seed in SEEDS[manifest["phase"]]
               if (mask, seed) not in runs]
    if missing:
        preview = ", ".join(f"{mask}/{seed}" for mask, seed in missing[:8])
        raise ValueError(f"missing {len(missing)} configuration/seed pairs ({preview})")
    return runs


def factorial_effects(runs, seeds, timeout):
    for size in range(1, 4):
        for factors in combinations(range(3), size):
            # Average the difference (or difference of differences) over the other factors.
            weights = {mask: (-1) ** sum(mask[index] == "0" for index in factors)
                       for mask in CONFIGS}
            divisor = 2 ** (3 - size)
            success = mean(sum(weights[m] * runs[m, seed].success for m in CONFIGS) / divisor
                           for seed in seeds)
            par2 = mean(sum(weights[m] * runs[m, seed].par2(timeout) for m in CONFIGS) / divisor
                        for seed in seeds)
            yield " × ".join("ABC"[index] for index in factors), success * 100, par2


def report(manifest, runs):
    phase, timeout = manifest["phase"], manifest["timeout_seconds"]
    seeds = SEEDS[phase]
    print(f"# Kissat {phase} report\n\n{len(seeds)} shared seeds, {timeout} s timeout per run.\n")
    print("| ABC | SAT | UNSAT | UNKNOWN | TIMEOUT | Success | PAR2 (s) | "
          "Verified times (min / median / max, s) |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for mask in CONFIGS:
        group = [runs[mask, seed] for seed in seeds]
        counts = Counter(run.status for run in group)
        times = [run.seconds for run in group if run.success]
        distribution = "—"
        if times:
            distribution = " / ".join(f"{value:.3f}" for value in (min(times), median(times), max(times)))
        statuses = " | ".join(str(counts[status]) for status in STATUSES)
        par2 = mean(run.par2(timeout) for run in group)
        print(f"| {mask} | {statuses} | {len(times) / len(seeds):.1%} | {par2:.3f} | {distribution} |")

    print("\n| Paired factorial effect | Success (percentage points) | PAR2 (s) |")
    print("| --- | ---: | ---: |")
    for name, success, par2 in factorial_effects(runs, seeds, timeout):
        print(f"| {name} | {success:.3f} | {par2:.3f} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON metadata for one experiment phase")
    parser.add_argument("runs", type=Path, help="CSV of completed runs for this phase")
    args = parser.parse_args()
    try:
        manifest = read_manifest(args.manifest)
        runs = read_runs(args.runs, manifest)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    report(manifest, runs)


if __name__ == "__main__":
    main()
