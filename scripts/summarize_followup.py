"""Summarize an exploratory follow-up batch written by scripts/run_followup.py.

The report uses the formal metrics (verified on-time success, PAR2) and the same
paired-seed percentile bootstrap as the dashboard (seed 256, 5,000 resamples),
plus per-variant Table 1 deviation cells, ΔW pattern counts and the frozen W5 rule.
Intervals describe seed variation for one instance per variant and are not
corrected for multiple comparisons.
"""

import argparse
from collections import Counter
import csv
import json
from math import fsum
from pathlib import Path
import random
from statistics import mean, median, quantiles

from scripts.followup import (
    COLUMNS, STEPS, format_w5_table, parse_deviations, parse_variant, w5_table,
)

BOOTSTRAP_SEED = 256
RESAMPLES = 5000
STATUSES = ("SAT", "UNSAT", "UNKNOWN", "TIMEOUT")


def read_batch(manifest_path, runs_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest.get("phase") != "followup":
        raise ValueError("manifest is not a follow-up batch")
    variants = manifest["variants"]
    for name, atoms in variants.items():
        if sorted(parse_variant(name)) != sorted(atoms):
            raise ValueError(f"manifest atoms for {name!r} disagree with the variant grammar")
    timeout = float(manifest["timeout_seconds"])
    seeds = manifest["seeds"]
    with open(runs_path, newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    runs = {}
    for row in rows:
        key = (row["variant"], int(row["seed"]))
        if key in runs:
            raise ValueError(f"duplicate run {key}")
        if row["variant"] not in variants or key[1] not in seeds:
            raise ValueError(f"run {key} is not in the manifest")
        for field in ("phase", "plan", "workers", "nvars"):
            if row[field] != str(manifest[field]):
                raise ValueError(f"run {key} has a different {field} than the manifest")
        if row["nclauses"] != str(manifest["nclauses"][row["variant"]]):
            raise ValueError(f"run {key} has a different nclauses than the manifest")
        if row["status"] not in STATUSES:
            raise ValueError(f"run {key} has status {row['status']!r}: resolve errors before reporting")
        if row["status"] == "SAT" and (row["verified"] != "yes" or row["variant_match"] != "yes"):
            raise ValueError(f"run {key} is SAT without independent verification")
        if row["cnf_sha256"] != manifest["cnf_sha256"][row["variant"]]:
            raise ValueError(f"run {key} used a different CNF")
        if row["mapping_sha256"] != manifest["mapping_sha256"]:
            raise ValueError(f"run {key} used a different mapping")
        row["seconds"] = float(row["solver_seconds"])
        row["success"] = row["status"] == "SAT" and row["seconds"] <= timeout
        row["par2"] = row["seconds"] if row["success"] else 2 * timeout
        runs[key] = row
    missing = [(v, s) for v in variants for s in seeds if (v, s) not in runs]
    if missing:
        raise ValueError(f"{len(missing)} planned runs are missing, e.g. {missing[0]}")
    return manifest, runs, timeout


def fmt(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def bootstrap_ci(values):
    rng = random.Random(BOOTSTRAP_SEED)
    n = len(values)
    samples = [fsum(values[i] for i in rng.choices(range(n), k=n)) / n for _ in range(RESAMPLES)]
    cuts = quantiles(samples, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def variant_table(manifest, runs, timeout):
    lines = [
        "| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) "
        "| Median conflicts (n) | Full Table 1 / success | ΔW patterns |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, atoms in manifest["variants"].items():
        rows = [runs[name, s] for s in manifest["seeds"]]
        counts = Counter(r["status"] for r in rows)
        wins = [r for r in rows if r["success"]]
        conflicts = [int(r["conflicts"]) for r in rows if r["conflicts"]]
        full = sum(r["table1_match"] == "yes" for r in wins)
        patterns = len({r["delta_w"] for r in wins})
        lines.append(
            f"| `{name}` | {len(atoms)} | {' / '.join(str(counts[s]) for s in STATUSES)} "
            f"| {len(wins)}/{len(rows)} | {fmt(mean(r['par2'] for r in rows))} "
            f"| {fmt(median(r['seconds'] for r in wins) if wins else None)} "
            f"| {fmt(median(conflicts), 1) if conflicts else '—'} ({len(conflicts)}) "
            f"| {f'{full}/{len(wins)}' if wins else '—'} | {patterns if wins else '—'} |")
    late = sum(r["status"] == "SAT" and not r["success"] for r in runs.values())
    if late:
        lines.append(f"\n{late} SAT results finished after the timeout and count as failures.")
    return "\n".join(lines)


def deviation_table(manifest, runs):
    lines = ["| Variant | Successes | Deviating cells (count of successes) |", "|---|---:|---|"]
    for name in manifest["variants"]:
        wins = [runs[name, s] for s in manifest["seeds"] if runs[name, s]["success"]]
        cells = Counter(cell for r in wins for cell in parse_deviations(r["deviations"]))
        order = {c: i for i, c in enumerate(COLUMNS)}
        text = ", ".join(f"Δ{c}{t}: {n}" for (c, t), n in
                         sorted(cells.items(), key=lambda item: (item[0][1], order[item[0][0]])))
        lines.append(f"| `{name}` | {len(wins)} | {text or 'none'} |")
    return "\n".join(lines)


def contrast_table(manifest, runs, timeout):
    lines = [
        "| Change | Success Δ (pp) | Mean PAR2 Δ (s) | 95% paired interval (s) | lower / higher / tied |",
        "|---|---:|---:|---:|---:|",
    ]
    seeds = manifest["seeds"]
    for before, after in manifest["contrasts"]:
        diffs = [runs[after, s]["par2"] - runs[before, s]["par2"] for s in seeds]
        success = 100 * mean(runs[after, s]["success"] - runs[before, s]["success"] for s in seeds)
        low, high = bootstrap_ci(diffs)
        counts = Counter("lower" if d < 0 else "higher" if d > 0 else "tied" for d in diffs)
        lines.append(f"| `{before}` → `{after}` | {success:+.1f} | {mean(diffs):+.3f} "
                     f"| [{low:+.3f}, {high:+.3f}] | {counts['lower']} / {counts['higher']} / {counts['tied']} |")
    return "\n".join(lines)


def control_section(manifest, runs):
    """Rank C among its matched random controls, per background, by mean PAR2 and success."""
    lines = [
        "| Background | C mean PAR2 (s) | Controls mean PAR2 (s): min / median / max | C rank (1 = fastest) "
        "| C success | Controls success: min / max |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    seeds = manifest["seeds"]
    for background, names in manifest["control_groups"].items():
        par2 = {n: mean(runs[n, s]["par2"] for s in seeds) for n in names}
        wins = {n: sum(runs[n, s]["success"] for s in seeds) for n in names}
        c, controls = names[0], names[1:]
        values = sorted(par2[n] for n in controls)
        rank = 1 + sum(par2[n] < par2[c] for n in controls)
        tied = sum(par2[n] == par2[c] for n in names)
        rank_label = f"{rank} of {len(names)}"
        if tied > 1:
            rank_label += f" ({tied} tied)"
        lines.append(
            f"| `{background}` | {par2[c]:.3f} | {values[0]:.3f} / {median(values):.3f} / {values[-1]:.3f} "
            f"| {rank_label} | {wins[c]}/{len(seeds)} "
            f"| {min(wins[n] for n in controls)}/{len(seeds)} / {max(wins[n] for n in controls)}/{len(seeds)} |")
    return "\n".join(lines)


def rule_section(manifest, runs):
    parts = []
    for name in manifest["rule_variants"]:
        rows = [runs[name, s] for s in manifest["seeds"]]
        records = [(parse_deviations(r["deviations"]), (r["group_c_m1_flags"], r["group_c_m2_flags"]),
                    f"{name} seed {r['seed']}") for r in rows if r["success"]]
        counts, counterexamples = w5_table(records)
        parts.append(f"### `{name}`\n\n" + format_w5_table(
            counts, counterexamples, timeouts=sum(not r["success"] for r in rows)))
    return "\n\n".join(parts)


def report(manifest, runs, timeout):
    env = manifest["environment"]
    seeds = manifest["seeds"]
    seed_label = ", ".join(map(str, seeds))
    if len(seeds) > 1 and all(b == a + 1 for a, b in zip(seeds, seeds[1:])):
        seed_label = f"{seeds[0]}–{seeds[-1]}"
    sections = [
        f"# Follow-up batch `{manifest['plan']}` (exploratory)",
        f"Source: {manifest['source']}. Seeds {seed_label} "
        f"({len(manifest['seeds'])}), timeout {manifest['timeout_seconds']} s, {manifest['workers']} workers, "
        f"Kissat {manifest['solver_version']} options {manifest['solver_options'] or 'none'}, "
        f"{env['cpu']}, {env['os']}, git {manifest['git_revision']}. "
        "Do not pool these runs with the formal batch.",
        "## Outcomes\n\n" + variant_table(manifest, runs, timeout),
        "PAR2 counts unsuccessful runs as twice the timeout. Conflict medians use every run "
        "that reported statistics, so timed-out runs contribute counts truncated by the timeout.",
    ]
    if manifest["contrasts"]:
        sections.append("## Paired contrasts\n\n" + contrast_table(manifest, runs, timeout)
                        + f"\n\nPercentile bootstrap over seeds (seed {BOOTSTRAP_SEED}, {RESAMPLES} "
                        "resamples), post hoc, no multiple-comparison correction: the intervals describe "
                        "seed variation on one CNF instance and are not evidence of significance.")
    if manifest.get("control_groups"):
        sections.append("## C versus matched random controls\n\n" + control_section(manifest, runs)
                        + "\n\nEach control set keeps the form and words of every C condition at another "
                        "bit index where the four known messages agree (encoder/controls.py). With few "
                        "control sets the rank is descriptive, not a test.")
    sections.append("## Table 1 deviations among successes\n\n" + deviation_table(manifest, runs)
                    + f"\n\nCells are Δ<register><step> over {STEPS} zero-based steps; ΔW pattern counts "
                    "compare the full ΔW0..ΔW17 vector.")
    if manifest["rule_variants"]:
        sections.append("## Frozen W5 rule\n\n" + rule_section(manifest, runs))
    return "\n\n".join(sections) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("runs", type=Path)
    args = parser.parse_args(argv)
    try:
        print(report(*read_batch(args.manifest, args.runs)), end="")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
