"""Summarize a completed eight- or four-configuration experiment from recorded data."""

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
from sys import float_info


CONFIGS = tuple(f"{number:03b}" for number in range(8))
REDUCED_CONFIGS = ("000", "010", "110", "111")
REDUCED_CONTRASTS = (("000", "010"), ("010", "110"), ("110", "111"))
FORMAL_MANIFEST_FIELDS = ("workers", "environment", "solver_options", "git_revision", "schedule_seed")
SEEDS = {"pilot": range(1, 6), "formal": range(101, 131)}
STATUSES = ("SAT", "UNSAT", "UNKNOWN", "TIMEOUT")
FIELDS = {"config", "seed", "status", "solver_seconds", "verified",
          "cnf_sha256", "mapping_sha256"}


@dataclass(frozen=True)
class Run:
    status: str
    seconds: float

    def success(self, timeout):
        # The input checks require independent verification for every SAT row.
        return self.status == "SAT" and self.seconds <= timeout

    def par2(self, timeout):
        return self.seconds if self.success(timeout) else 2 * timeout


def check_digest(digest, name):
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


def canonical_configs(configs):
    if (not isinstance(configs, list)
            or any(type(mask) is not str for mask in configs)
            or len(set(configs)) != len(configs)):
        raise ValueError("configs must be a list of distinct configuration strings")
    config_set = frozenset(configs)
    if config_set == frozenset(CONFIGS):
        return list(CONFIGS)
    if config_set == frozenset(REDUCED_CONFIGS):
        return list(REDUCED_CONFIGS)
    raise ValueError("configs must be the full 8-config set or the reduced 4-config set (000, 010, 110, 111)")


def read_manifest(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("phase") not in ("pilot", "formal"):
        raise ValueError("manifest phase must be pilot or formal")
    timeout = manifest.get("timeout_seconds")
    if type(timeout) not in (int, float) or not 0 < timeout <= float_info.max / 2:
        raise ValueError("timeout_seconds must be positive and finite, with a finite PAR2 penalty")
    configs = canonical_configs(manifest.get("configs", list(CONFIGS)))
    manifest["configs"] = configs
    seeds = manifest.get("seeds", list(SEEDS[manifest["phase"]]))
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("seeds must be a nonempty list of distinct nonnegative integers")
    manifest["seeds"] = seeds
    if manifest["phase"] == "formal":
        missing = [field for field in FORMAL_MANIFEST_FIELDS if field not in manifest]
        if missing:
            raise ValueError("formal manifest requires " + ", ".join(missing))
    if "workers" in manifest and (type(manifest["workers"]) is not int or manifest["workers"] < 1):
        raise ValueError("workers must be a positive integer")
    if "environment" in manifest:
        env = manifest["environment"]
        if (not isinstance(env, dict)
                or not all(isinstance(env.get(field), str) and env[field].strip() for field in ("cpu", "os"))
                or type(env.get("memory_limit_bytes")) is not int or env["memory_limit_bytes"] < 1):
            raise ValueError("environment requires cpu, os and positive memory_limit_bytes")
    if "solver_options" in manifest:
        options = manifest["solver_options"]
        if not isinstance(options, list) or any(not isinstance(option, str) for option in options):
            raise ValueError("solver_options must be a list of strings")
    if "git_revision" in manifest:
        revision = manifest["git_revision"]
        if not isinstance(revision, str) or not revision.strip():
            raise ValueError("git_revision must be a nonempty string")
    if "schedule_seed" in manifest and type(manifest["schedule_seed"]) is not int:
        raise ValueError("schedule_seed must be an integer")
    if manifest.get("solver_version") != "4.0.4":
        raise ValueError("solver_version must be 4.0.4")
    for field in ("solver_sha256", "mapping_sha256"):
        check_digest(manifest.get(field), field)
    hashes = manifest.get("cnf_sha256")
    if not isinstance(hashes, dict) or set(hashes) != set(configs):
        raise ValueError("cnf_sha256 must match the configured configurations")
    for mask, digest in hashes.items():
        check_digest(digest, f"cnf_sha256[{mask}]")
    return manifest


def read_run(row, manifest):
    if row.get("mode") == "fixed_input":
        raise ValueError("fixed-input validation runs do not belong in a pilot or formal report")
    key = (row["config"], int(row["seed"]))
    mask, seed = key
    configs = manifest.get("configs", CONFIGS)
    if mask not in configs or seed not in manifest["seeds"]:
        raise ValueError(f"unexpected configuration/seed {mask}/{seed}")
    if "workers" in manifest and row.get("workers") != str(manifest["workers"]):
        raise ValueError("row workers must match the manifest")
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
    if status == "TIMEOUT" and seconds < timeout:
        raise ValueError("solver_seconds disagrees with status and time limit")
    return key, Run(status, seconds)


def read_csv(path, manifest, runs):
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
                raise ValueError(f"{path}, CSV line {reader.line_num}: {error}") from error
            runs[key] = run


def read_runs(path, manifest, shards=()):
    if shards:
        required = {"workers", "environment", "solver_options"}
        if not required.issubset(manifest):
            raise ValueError("combining shards requires workers, environment and solver_options")
        fields = required | {"phase", "configs", "seeds", "timeout_seconds", "solver_version", "solver_sha256",
                             "mapping_sha256", "cnf_sha256", "schedule_seed", "git_revision"}
        for shard_manifest, _ in shards:
            mismatch = sorted(field for field in fields if manifest.get(field) != shard_manifest.get(field))
            if mismatch:
                raise ValueError("shard manifest differs in " + ", ".join(mismatch))

    runs = {}
    read_csv(path, manifest, runs)
    for shard_manifest, shard_path in shards:
        read_csv(shard_path, shard_manifest, runs)
    configs = manifest.get("configs", CONFIGS)
    missing = [(mask, seed) for mask in configs for seed in manifest["seeds"]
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
            success = mean(sum(weights[m] * runs[m, seed].success(timeout) for m in CONFIGS) / divisor
                           for seed in seeds)
            par2 = mean(sum(weights[m] * runs[m, seed].par2(timeout) for m in CONFIGS) / divisor
                        for seed in seeds)
            yield " × ".join("ABC"[index] for index in factors), success * 100, par2


def sequential_contrasts(runs, seeds, timeout):
    for left, right in REDUCED_CONTRASTS:
        success = mean(runs[right, seed].success(timeout) - runs[left, seed].success(timeout)
                       for seed in seeds) * 100
        par2 = mean(runs[right, seed].par2(timeout) - runs[left, seed].par2(timeout)
                    for seed in seeds)
        yield f"{left} → {right}", success, par2


def report(manifest, runs):
    phase, timeout = manifest["phase"], manifest["timeout_seconds"]
    configs, seeds = manifest.get("configs", list(CONFIGS)), manifest["seeds"]
    print(f"# Kissat {phase} report\n\n{len(configs)} configurations, {len(seeds)} shared seeds, {timeout} s timeout per run.\n")
    print("| ABC | SAT | UNSAT | UNKNOWN | TIMEOUT | Late SAT | Success | PAR2 (s) | "
          "Verified times (min / median / max, s) |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for mask in configs:
        group = [runs[mask, seed] for seed in seeds]
        counts = Counter(run.status for run in group)
        times = [run.seconds for run in group if run.success(timeout)]
        late_sat = counts["SAT"] - len(times)
        distribution = "—"
        if times:
            distribution = " / ".join(f"{value:.3f}" for value in (min(times), median(times), max(times)))
        statuses = " | ".join(str(counts[status]) for status in STATUSES)
        par2 = mean(run.par2(timeout) for run in group)
        print(f"| {mask} | {statuses} | {late_sat} | {len(times) / len(seeds):.1%} | {par2:.3f} | {distribution} |")

    if tuple(configs) == CONFIGS:
        print("\n| Paired factorial effect | Success (percentage points) | PAR2 (s) |")
        print("| --- | ---: | ---: |")
        for name, success, par2 in factorial_effects(runs, seeds, timeout):
            print(f"| {name} | {success:.3f} | {par2:.3f} |")
    else:
        print("\n| Exploratory sequential contrast | Success (percentage points) | PAR2 (s) |")
        print("| --- | ---: | ---: |")
        for name, success, par2 in sequential_contrasts(runs, seeds, timeout):
            print(f"| {name} | {success:.3f} | {par2:.3f} |")
        print("\nNote: Exploratory sequential contrasts compare cumulative constraint additions only; "
              "do not interpret them as independent main effects or interactions.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON metadata for one experiment phase")
    parser.add_argument("runs", type=Path, help="CSV of completed runs for this phase")
    parser.add_argument("--shard", nargs=2, action="append", type=Path, default=[], metavar=("MANIFEST", "RUNS"),
                        help="combine an additional CSV with matching experiment metadata")
    args = parser.parse_args()
    try:
        manifest = read_manifest(args.manifest)
        shards = [(read_manifest(path), runs_path) for path, runs_path in args.shard]
        runs = read_runs(args.runs, manifest, shards)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    report(manifest, runs)


if __name__ == "__main__":
    main()
