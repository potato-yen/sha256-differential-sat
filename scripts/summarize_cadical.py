"""Summarize CaDiCaL batches and compare them with Kissat (Follow-up Round 2, P1).

See docs/followups/round2/FOLLOWUP_P1_CADICAL.md §2.4. Every statistic comes
from scripts/stats_v2.py. The batch report (stdout) gives outcomes, the seed
diagnostics of decision D5 and, for the formal batch, the pre-specified
families P1-A (m = 8), P1-A' (m = 9), P1-B (m = 2) and P1-C (m = 2) with the
exploratory edges. With --compare-kissat and --compare-kissat-bridge it also
writes the cross-solver Family P1-D (m = 8): independent two-sample Welch
permutation tests on per-seed contrasts, never pairing runs across solvers by
seed number, with ratio and capped-time sensitivity tables.

The Kissat formal batch was observed before this study, so tests run inside it
are post hoc references; the Kissat bridge and CaDiCaL batches are new data.
A Holm p >= 0.05 never shows that an effect is absent or that the solvers agree.
"""

import argparse
from collections import Counter
import csv
import hashlib
import json
from math import isfinite
from pathlib import Path
import platform
from statistics import median

from scripts import stats_v2
from scripts.followup import parse_variant
from scripts.summarize_experiment import CONFIGS, read_manifest, read_runs
from scripts.summarize_followup import (
    ALPHA, _p, _paired_item, deviation_table, fmt, paired_family, paired_table, path_family,
    path_table, read_batch, rule_statistics,
)
from scripts.followup import format_w5_table

VARIANT_TO_MASK = {"none": "000", "C": "001", "B": "010", "B+C": "011",
                   "A": "100", "A+C": "101", "A+B": "110", "A+B+C": "111"}
MASK_TO_VARIANT = {mask: name for name, mask in VARIANT_TO_MASK.items()}
STATUSES = ("SAT", "UNSAT", "UNKNOWN", "TIMEOUT")
SHARED_FIELDS = ("phase", "plan", "variants", "seeds", "timeout_seconds", "workers", "environment",
                 "solver_name", "solver_version", "solver_sha256", "solver_options", "solver_commit",
                 "solver_compiler", "solver_build_flags", "c_driver_sha256", "mapping_sha256",
                 "base_body_sha256", "cnf_sha256", "nvars", "nclauses", "schedule_seed")

FAMILY_A = [("a1", "none", "B"), ("a2", "C", "B+C"), ("a3", "A", "A+B"), ("a4", "A+C", "A+B+C"),
            ("a5", "none", "C"), ("a6", "B", "B+C"), ("a7", "A+B", "A+B+C"), ("a8", "B", "A+B")]
FAMILY_B = [("b1", "B", "B+Cs9+Cs10"), ("b2", "B+Cs9+Cs10", "B+C")]
FAMILY_C = [("p1", "B", "B+C", "w457_zero"), ("p2", "A", "A+C", "no_e4_slash")]
EXPLORATORY = [("x1", "none", "A"), ("x2", "C", "A+C"), ("x3", "A", "A+C"), ("x4", "B+C", "A+B+C")]
FACTORS = ("A", "B", "C", "A × B", "A × C", "B × C", "A × B × C")
REVERSALS = {"rev-B": "(B→B+C) − (none→C)", "rev-AB": "(A+B→A+B+C) − (none→C)"}


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def read_cadical(manifest_path, runs_path, shards=()):
    """Read a CaDiCaL batch (and shards of it) into {(variant, seed): row}."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if manifest.get("solver_name") != "cadical" or manifest.get("plan") != "cadical":
        raise ValueError("manifest is not a CaDiCaL batch")
    for name, atoms in manifest["variants"].items():
        if sorted(parse_variant(name)) != sorted(atoms):
            raise ValueError(f"manifest atoms for {name!r} disagree with the variant grammar")
    timeout = float(manifest["timeout_seconds"])
    if not isfinite(timeout) or timeout <= 0:
        raise ValueError("manifest timeout must be finite and positive")
    parts = [(manifest, runs_path)]
    for shard_manifest_path, shard_runs_path in shards:
        other = json.loads(Path(shard_manifest_path).read_text(encoding="utf-8"))
        differing = sorted(f for f in SHARED_FIELDS if manifest.get(f) != other.get(f))
        if differing:
            raise ValueError("shard manifest differs in " + ", ".join(differing))
        parts.append((other, shard_runs_path))
    runs = {}
    for part, path in parts:
        with open(path, newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                if None in row or None in row.values():
                    raise ValueError("CSV row length differs from header")
                key = (row["variant"], int(row["seed"]))
                if key in runs:
                    raise ValueError(f"duplicate run {key}")
                if row["variant"] not in manifest["variants"] or key[1] not in part["shard_seeds"]:
                    raise ValueError(f"run {key} is not in its shard manifest")
                for field in ("phase", "plan", "workers", "nvars"):
                    if row[field] != str(part[field]):
                        raise ValueError(f"run {key} has a different {field} than its shard manifest")
                if row["nclauses"] != str(part["nclauses"][row["variant"]]):
                    raise ValueError(f"run {key} has a different nclauses than its shard manifest")
                if row["status"] not in STATUSES:
                    raise ValueError(f"run {key} has status {row['status']!r}: resolve errors before reporting")
                if row["status"] == "UNSAT":
                    raise ValueError(f"run {key} is UNSAT although every variant has known witnesses")
                if row["status"] == "SAT" and (row["verified"] != "yes" or row["variant_match"] != "yes"):
                    raise ValueError(f"run {key} is SAT without independent verification")
                if row["cnf_sha256"] != manifest["cnf_sha256"][row["variant"]] or \
                        row["mapping_sha256"] != manifest["mapping_sha256"]:
                    raise ValueError(f"run {key} used a different CNF or mapping")
                row["seconds"] = float(row["solver_seconds"])
                if not isfinite(row["seconds"]) or row["seconds"] < 0:
                    raise ValueError(f"run {key} has invalid solver_seconds")
                row["success"] = row["status"] == "SAT" and row["seconds"] <= timeout
                row["par2"] = row["seconds"] if row["success"] else 2 * timeout
                runs[key] = row
    missing = [(v, s) for v in manifest["variants"] for s in manifest["seeds"] if (v, s) not in runs]
    if missing:
        raise ValueError(f"{len(missing)} planned runs are missing, e.g. {missing[0]}")
    manifest = dict(manifest, shard_seeds=list(manifest["seeds"]))
    return manifest, runs, timeout


def read_kissat_formal(directory):
    manifest = read_manifest(Path(directory) / "manifest.json")
    runs = read_runs(Path(directory) / "runs.csv", manifest)
    return manifest, runs, float(manifest["timeout_seconds"])


# ---------------------------------------------------------------------------
# Batch report
# ---------------------------------------------------------------------------

def label(name):
    mask = VARIANT_TO_MASK.get(name)
    return f"`{name}` ({mask})" if mask else f"`{name}`"


def outcome_table(manifest, runs, timeout):
    lines = ["| Variant (ABC) | SAT / UNKNOWN / TIMEOUT | Late SAT | Success | Mean PAR2 (s) "
             "| Verified times min / median / max (s) | Median conflicts (n) | Peak RSS (MB, monitor) "
             "| Full Table 1 / success | ΔW patterns |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    seeds = manifest["seeds"]
    for name in manifest["variants"]:
        rows = [runs[name, s] for s in seeds]
        counts = Counter(r["status"] for r in rows)
        wins = [r for r in rows if r["success"]]
        times = sorted(r["seconds"] for r in wins)
        conflicts = [int(r["conflicts"]) for r in rows if r["conflicts"]]
        rss = [int(r["max_rss_bytes"]) for r in rows if r["max_rss_bytes"]]
        late = counts["SAT"] - len(wins)
        spread = " / ".join(f"{v:.3f}" for v in (times[0], median(times), times[-1])) if times else "—"
        full = sum(r["table1_match"] == "yes" for r in wins)
        lines.append(
            f"| {label(name)} | {counts['SAT']} / {counts['UNKNOWN']} / {counts['TIMEOUT']} | {late} "
            f"| {len(wins)}/{len(rows)} | {sum(r['par2'] for r in rows) / len(rows):.3f} | {spread} "
            f"| {fmt(median(conflicts) if conflicts else None, 1)} ({len(conflicts)}) "
            f"| {fmt(max(rss) / 2 ** 20 if rss else None, 1)} | {f'{full}/{len(wins)}' if wins else '—'} "
            f"| {len({r['delta_w'] for r in wins}) if wins else '—'} |")
    return "\n".join(lines)


def witness_sha(row):
    if not row.get("m1_hex"):
        return ""
    return hashlib.sha256((row["m1_hex"] + row["m2_hex"]).encode()).hexdigest()[:12]


def seed_diagnostics(manifest, runs):
    """Decision D5: does --seed change the search? Per-run rows and a per-variant summary."""
    seeds = manifest["seeds"]
    lines = ["| Variant | Seed | Status | Solver seconds | Conflicts | Decisions | Propagations | Witness SHA-256 |",
             "|---|---:|---|---:|---:|---:|---:|---|"]
    summary = ["| Variant | Runs | Distinct conflicts | Distinct decisions | Distinct propagations "
               "| Distinct witnesses / SAT |", "|---|---:|---:|---:|---:|---:|"]
    for name in manifest["variants"]:
        rows = [runs[name, s] for s in seeds]
        for r in rows:
            lines.append(f"| `{name}` | {r['seed']} | {r['status']} | {r['seconds']:.3f} | {r['conflicts']} "
                         f"| {r['decisions']} | {r['propagations']} | {witness_sha(r) or '—'} |")
        sats = [r for r in rows if r["status"] == "SAT"]
        summary.append(
            f"| `{name}` | {len(rows)} | {len({r['conflicts'] for r in rows})} | {len({r['decisions'] for r in rows})} "
            f"| {len({r['propagations'] for r in rows})} | {len({witness_sha(r) for r in sats})} / {len(sats)} |")
    return "\n".join(summary) + "\n\n" + "\n".join(lines)


def deterministic_variants(manifest, runs):
    """Variants whose every seed ran the same search (decision D5, defaults locked).

    Under CaDiCaL's default options the seed first reaches the search at the
    first random walk, about 17,000 conflicts into these instances, so a
    variant that finishes earlier runs one search for every seed. Such a
    variant is one measurement repeated, and the only variation left in its
    PAR2 is wall-clock timing. The trace compared per seed is the counter
    triple together with the witness, so seeds that agree on the counters but
    returned different messages do not count as one search.
    """
    found = []
    for name in manifest["variants"]:
        rows = [runs[name, s] for s in manifest["seeds"]]
        traces = {(r["conflicts"], r["decisions"], r["propagations"], r["m1_hex"], r["m2_hex"])
                  for r in rows}
        if len(rows) > 1 and len(traces) == 1 and all(r["status"] == "SAT" for r in rows):
            found.append(name)
    return found


def determinism_section(manifest, runs, contrasts):
    """State which variants are deterministic and which contrasts that weakens."""
    fixed = deterministic_variants(manifest, runs)
    if not fixed:
        return ("Every variant's search varied with the seed, so no contrast rests on timing alone "
                "(decision D5; distinct conflicts, decisions, propagations or witness per variant).")
    both = [cid for cid, before, after, *_ in contrasts if before in fixed and after in fixed]
    one = [cid for cid, before, after, *_ in contrasts if (before in fixed) != (after in fixed)]
    lines = [
        "CaDiCaL runs with its default options (locked before this batch). Its seed first reaches the "
        f"search at the first random walk, so {', '.join(f'`{n}`' for n in fixed)} ran **one identical "
        f"search for all {len(manifest['seeds'])} seeds**: for these the seeds are one measurement repeated, "
        "not independent searches, and inference about them generalizes to that search alone.",
        "",
    ]
    if both:
        lines.append(f"- Contrasts whose **both** arms are deterministic ({', '.join(both)}): their spread is "
                     "wall-clock timing only. Read the point estimate, not the interval, as evidence about search.")
    if one:
        lines.append(f"- Contrasts with one deterministic arm ({', '.join(one)}): the varying arm still carries "
                     "real search variation.")
    lines.append("- Low randomization is a property of the solver's design. Differing conflict counts would not "
                 "have shown that seeds are statistically independent either.")
    return "\n".join(lines)


def finish_family(items):
    """Holm-adjust a one-sample family in place and label it like paired_family."""
    primary = stats_v2.holm_adjust([i["boot"]["pvalue"] for i in items])
    sensitivity = stats_v2.holm_adjust([i["flip"]["pvalue"] for i in items])
    for item, p1, p2 in zip(items, primary, sensitivity):
        item.update(p_adj_primary=p1, p_adj_sensitivity=p2, **stats_v2.classify_effect(
            delta=item["mean"], rel_delta=None, rel_ci95=None, p_adj_primary=p1, p_adj_sensitivity=p2,
            degenerate=item["boot"]["degenerate"] or item["flip"]["degenerate"]))
        item["label"] = "n/a"  # a factorial contrast has no before arm for the 10 % threshold
    return items


def factorial_family(manifest, runs, timeout, metric, *, resamples, permutations):
    by_seed = {s: {name: runs[name, s] for name in VARIANT_TO_MASK} for s in manifest["seeds"]}
    vectors = stats_v2.factorial_seed_contrasts(by_seed, MASK_TO_VARIANT, timeout, metric=metric)
    items = [_paired_item(key, REVERSALS.get(key, key), vectors[key], f"cadical/P1-A'/{metric}/{key}",
                          resamples, permutations) for key in (*FACTORS, *REVERSALS)]
    return finish_family(items)


def path_family_c(manifest, runs):
    items = []
    for cid, before, after, event in FAMILY_C:
        item = path_family(manifest, runs, [(cid, before, after)], event)[0]
        item["change"] += f" ({event})"
        items.append(item)
    for item, p in zip(items, stats_v2.holm_adjust([i["mcnemar"]["pvalue"] for i in items])):
        item["p_adj"] = p
        item["meets"] = p < ALPHA and abs(item["delta_pp"]) >= 10.0
    return items


def seed_label(seeds):
    """A contiguous seed set as a range, any other as the list it is."""
    if seeds == list(range(seeds[0], seeds[-1] + 1)):
        return f"{seeds[0]}–{seeds[-1]}"
    return ", ".join(map(str, seeds))


def batch_report(manifest, runs, timeout, *, resamples=10000, permutations=100000):
    env, seeds = manifest["environment"], manifest["seeds"]
    sections = [
        f"# CaDiCaL {manifest['phase']} batch",
        f"Source: {manifest['source']}. CaDiCaL {manifest['solver_version']} (commit {manifest['solver_commit'][:12]}, "
        f"{manifest['solver_compiler']}, `{manifest['solver_build_flags']}`), options "
        f"`{' '.join(manifest['solver_options']) or 'default'}`. Seeds {seed_label(seeds)} ({len(seeds)}), timeout "
        f"{manifest['timeout_seconds']} s, {manifest['workers']} workers, {env['cpu']}, {env['os']}, git "
        f"{manifest['git_revision']}, Python {manifest['python_version']} (batch) / {platform.python_version()} (report). "
        "Report apart from every Kissat batch.",
        "## Outcomes\n\n" + outcome_table(manifest, runs, timeout)
        + "\n\nPAR2 counts unsuccessful runs as twice the timeout; Late SAT counts as unsuccessful. Conflict "
        "medians use every run that reported statistics, so timed-out runs are truncated by the timeout. "
        "Peak RSS is CaDiCaL's own figure (on macOS 1024 times too large; resource monitor only).",
    ]
    if manifest["phase"] in ("pilot", "diagnostic"):
        sections.append("## Seed diagnostics (decision D5)\n\n" + seed_diagnostics(manifest, runs)
                        + "\n\nDistinct counts show only that --seed changes the run; they do not show that "
                        "the searches are statistically independent, and low variation may be a property "
                        "of the solver. Timed-out runs vary with the wall clock; use the diagnostic phase "
                        "(fixed conflict budget) to judge them.")
    sections.append("## Seed sensitivity of each variant (decision D5)\n\n"
                    + determinism_section(manifest, runs, [*FAMILY_A, *FAMILY_B, *EXPLORATORY]))
    complete = set(manifest["variants"]) >= {*VARIANT_TO_MASK, "B+Cs9+Cs10"}
    if manifest["phase"] == "formal" and complete:
        options = dict(resamples=resamples, permutations=permutations)
        for title, name, contrasts in (("Family P1-A: conditional simple effects (M1, M2, M3)", "P1-A", FAMILY_A),
                                       ("Family P1-B: redundant unit clauses (M5)", "P1-B", FAMILY_B)):
            parts = [f"## {title}"]
            for metric in ("par2", "capped"):
                scale = "PAR2 (primary)" if metric == "par2" else f"capped time = RMST({timeout:g} s) (sensitivity)"
                items = paired_family(manifest, runs, timeout, name, metric, contrasts, **options)
                parts.append(f"Family `{name}` (m = {len(contrasts)}), {scale}.\n\n" + paired_table(items))
            sections.append("\n\n".join(parts))
        parts = ["## Family P1-A′: factorial effects and M2 reversals (one-sample, m = 9)"]
        for metric in ("par2", "capped"):
            scale = "PAR2 (primary)" if metric == "par2" else f"capped time (sensitivity)"
            parts.append(f"{scale}.\n\n" + paired_table(factorial_family(manifest, runs, timeout, metric, **options)))
        parts.append("Per-seed contrasts weighted as summarize_experiment.factorial_effects (divisors 4 / 2 / 1). "
                     "The 10 % relative threshold does not apply, so the label is n/a; read the sign, CI and Holm p.")
        sections.append("\n\n".join(parts))
        sections.append("## Family P1-C: path structure (M4, m = 2)\n\n" + path_table(path_family_c(manifest, runs), len(seeds))
                        + "\n\nExact McNemar over all seeds; the success-subset proportions and Fisher test separate "
                        "structure from success rate but condition on success.")
        rows = [runs["A", s] for s in seeds]
        counts, examples = rule_statistics("A", rows)
        sections.append("## Frozen W5 rule on `A` (pre-specified descriptive replication)\n\n"
                        + format_w5_table(counts, examples, timeouts=sum(not r["success"] for r in rows))
                        + "\n\nOnly successful runs can be classified; timeouts may bias the counts.")
        parts = ["## Exploratory edges (not confirmatory)"]
        parts.append(paired_table(paired_family(manifest, runs, timeout, "P1-x", "par2", EXPLORATORY, **options)))
        sections.append("\n\n".join(parts) + "\n\nHolm within these four edges only; label every result exploratory.")
    sections.append("## Table 1 deviations among successes (descriptive)\n\n" + deviation_table(manifest, runs))
    return "\n\n".join(sections) + "\n"


# ---------------------------------------------------------------------------
# Cross-solver report (Family P1-D)
# ---------------------------------------------------------------------------

def per_seed(values_by_seed):
    return [values_by_seed[s] for s in sorted(values_by_seed)]


def cross_vectors(cad, kis, bridge, metric):
    """Per-seed contrast vectors for each solver: the 7 factorial effects and B → B+Cs9+Cs10."""
    (cm, cr, ct), (km, kr, kt), (bm, br, bt) = cad, kis, bridge
    if not ct == kt == bt:
        raise ValueError("the CaDiCaL, Kissat formal and bridge timeouts differ")
    cad_cells = {s: {n: cr[n, s] for n in VARIANT_TO_MASK} for s in cm["seeds"]}
    kis_cells = {s: {m: kr[m, s] for m in CONFIGS} for s in km["seeds"]}
    out = {"cadical": stats_v2.factorial_seed_contrasts(cad_cells, MASK_TO_VARIANT, ct, metric=metric),
           "kissat": stats_v2.factorial_seed_contrasts(kis_cells, CONFIGS, kt, metric=metric)}
    value = stats_v2.par2_times if metric == "par2" else stats_v2.capped_times

    def redundant(runs, seeds, timeout):
        before = value([runs["B", s] for s in seeds], timeout)
        after = value([runs["B+Cs9+Cs10", s] for s in seeds], timeout)
        return [a - b for a, b in zip(after, before)], before

    out["cadical"]["Cs9+10"], cad_b = redundant(cr, cm["seeds"], ct)
    out["kissat"]["Cs9+10"], bridge_b = redundant(br, bm["seeds"], bt)
    # Denominators of the ratio sensitivity: each solver's per-seed mean over its 8 configurations
    # for the factorial effects, and its own B for the redundant-clause effect.
    cad_den = [sum(value([cad_cells[s][n]], ct)[0] for n in VARIANT_TO_MASK) / 8 for s in cm["seeds"]]
    kis_den = [sum(value([kis_cells[s][m]], kt)[0] for m in CONFIGS) / 8 for s in km["seeds"]]
    denominators = {"cadical": {k: cad_den for k in FACTORS}, "kissat": {k: kis_den for k in FACTORS}}
    denominators["cadical"]["Cs9+10"], denominators["kissat"]["Cs9+10"] = cad_b, bridge_b
    return out, denominators


CROSS_KEYS = (*FACTORS, "Cs9+10")


def cross_family(cad, kis, bridge, metric, *, resamples, permutations):
    vectors, dens = cross_vectors(cad, kis, bridge, metric)
    items = []
    for key in CROSS_KEYS:
        a, b = vectors["cadical"][key], vectors["kissat"][key]
        tag = f"P1-D/{metric}/{key}"
        perm = stats_v2.studentized_permutation_pvalue(a, b, permutations=permutations, label=tag)
        ci = stats_v2.independent_two_sample_diff_ci(a, b, resamples=resamples, label=tag)
        ratio = stats_v2.independent_ratio_diff_ci(a, dens["cadical"][key], b, dens["kissat"][key],
                                                   resamples=resamples, label=tag + "/ratio")
        items.append(dict(key=key, cadical=sum(a) / len(a), kissat=sum(b) / len(b), perm=perm, ci=ci, ratio=ratio))
    for item, p in zip(items, stats_v2.holm_adjust([i["perm"]["pvalue"] for i in items])):
        item["p_adj"] = p
    return items


def cross_table(items, with_ratio):
    head = ("| Contrast | CaDiCaL mean (s) | Kissat mean (s) | Difference (s) | 95% CI (s) | p Welch permutation "
            "| Holm p |" + (" CaDiCaL ratio | Kissat ratio | Ratio difference [95% CI] |" if with_ratio else ""))
    lines = [head, "|---|---:|---:|---:|---:|---:|---:|" + ("---:|---:|---:|" if with_ratio else "")]
    for item in items:
        lo, hi = item["ci"]["ci95"]
        row = (f"| Solver × {'(B→B+Cs9+Cs10)' if item['key'] == 'Cs9+10' else item['key']} | {item['cadical']:+.3f} "
               f"| {item['kissat']:+.3f} | {item['perm']['diff']:+.3f} | [{lo:+.3f}, {hi:+.3f}] "
               f"| {_p(item['perm']['pvalue'])} | {_p(item['p_adj'])} |")
        if with_ratio:
            r = item["ratio"]
            ci = "—" if r["ci95"] is None else f"[{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}]"
            diff = "—" if r["diff"] is None else format(r["diff"], "+.3f")
            row += f" {fmt(r['ratio_a'])} | {fmt(r['ratio_b'])} | {diff} {ci} |"
        lines.append(row)
    return "\n".join(lines)


def cross_report(cad, kis, bridge, *, resamples=10000, permutations=100000):
    (cm, cr, ct), (km, _, _), (bm, br, bt) = cad, kis, bridge
    sections = [
        "# Cross-solver comparison: CaDiCaL formal vs Kissat 4.0.4 (Family P1-D, M6)",
        f"CaDiCaL {cm['solver_version']} seeds {seed_label(cm['seeds'])}; Kissat formal seeds "
        f"{seed_label(km['seeds'])} (observed before this study); Kissat bridge seeds "
        f"{seed_label(bm['seeds'])} (new). Each solver is an independent sample: runs are never paired "
        "across solvers by seed number. Primary test: Welch-t studentized permutation on per-seed contrasts "
        f"({permutations:,} permutations), Holm over the 8 contrasts; 95 % CIs from independent resampling "
        f"({resamples:,}). A Holm p ≥ 0.05 means no cross-solver difference was detected, not that the "
        "solvers agree.",
    ]
    fixed = deterministic_variants(cm, cr)
    if fixed:
        sections.append("CaDiCaL ran with its default options, where the seed first reaches the search at the "
                        f"first random walk: {', '.join(f'`{n}`' for n in fixed)} ran one identical search for "
                        "every seed, so their contribution to a contrast varies only by wall-clock timing. "
                        "Kissat 4.0.4 randomizes from the start, so the two samples differ in how much search "
                        "variation they carry; this is a limitation of the comparison, not an effect of the "
                        "constraints.")
    primary = cross_family(cad, kis, bridge, "par2", resamples=resamples, permutations=permutations)
    sections.append("## PAR2 (primary, m = 8) with the ratio sensitivity\n\n" + cross_table(primary, True)
                    + "\n\nRatio sensitivity: each factorial effect divided by that solver's mean PAR2 over its "
                    "8 configurations, and B → B+Cs9+Cs10 by its own B mean, resampling (contrast, denominator) "
                    "seed pairs jointly within each solver. It separates an overall speed factor from a "
                    "structural difference and is not part of the m = 8 family.")
    capped = cross_family(cad, kis, bridge, "capped", resamples=resamples, permutations=permutations)
    sections.append(f"## Capped time = RMST({ct:g} s) (sensitivity, own Holm m = 8)\n\n" + cross_table(capped, False))
    bridge_items = paired_family(bm, br, bt, "kissat-bridge", "par2", [("m5", "B", "B+Cs9+Cs10")],
                                 resamples=resamples, permutations=permutations)
    sections.append("## Kissat bridge: B → B+Cs9+Cs10 (Family P1-B, M5, inside Kissat; new data, m = 1)"
                    "\n\n" + paired_table(bridge_items))
    return "\n\n".join(sections) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--shard", nargs=2, action="append", default=[], metavar=("MANIFEST", "RUNS"))
    parser.add_argument("--compare-kissat", type=Path, help="Kissat formal batch directory")
    parser.add_argument("--compare-kissat-bridge", type=Path, help="Kissat bridge batch directory")
    parser.add_argument("--cross-output", type=Path, help="where to write cross_solver_comparison.md")
    args = parser.parse_args(argv)
    if bool(args.compare_kissat) != bool(args.compare_kissat_bridge) or \
            bool(args.compare_kissat) != bool(args.cross_output):
        parser.error("--compare-kissat, --compare-kissat-bridge and --cross-output go together")
    try:
        cad = read_cadical(args.manifest, args.runs, args.shard)
        print(batch_report(*cad), end="")
        if args.compare_kissat:
            kis = read_kissat_formal(args.compare_kissat)
            bridge = read_batch(args.compare_kissat_bridge / "manifest.json", args.compare_kissat_bridge / "runs.csv")
            args.cross_output.write_text(cross_report(cad, kis, bridge), encoding="utf-8")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
