"""Summarize an exploratory follow-up batch written by scripts/run_followup.py.

The report uses the formal metrics (verified on-time success, PAR2) and the same
paired-seed percentile bootstrap as the dashboard (seed 256, 5,000 resamples),
plus per-variant Table 1 deviation cells, ΔW pattern counts and the frozen W5 rule.
Intervals describe seed variation for one instance per variant and are not
corrected for multiple comparisons.

With --mode v2, a Round 2 batch (scripts/followup.py V2_PLANS) is instead
reported by its pre-specified families with the shared tests of
scripts/stats_v2.py and Holm correction within each family
(docs/followups/round2/FOLLOWUP_V2_PLAN.md §3.4).
"""

import argparse
from collections import Counter
import csv
import json
from math import fsum, isfinite
from pathlib import Path
import platform
import random
from statistics import mean, median, quantiles

from scripts import stats_v2
from scripts.followup import (
    COLUMNS, E4_COPIES, PATH_EVENTS, STEPS, format_w5_table, parse_deviations, parse_variant, w5_table,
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
    if not isfinite(timeout) or timeout <= 0:
        raise ValueError("manifest timeout must be finite and positive")
    seeds = manifest["seeds"]
    with open(runs_path, newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    runs = {}
    for row in rows:
        if None in row or None in row.values():
            raise ValueError("CSV row length differs from header")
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
        if not isfinite(row["seconds"]) or row["seconds"] < 0:
            raise ValueError(f"run {key} has invalid solver_seconds")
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


def variant_statistics(rows):
    counts = Counter(r["status"] for r in rows)
    wins = [r for r in rows if r["success"]]
    conflicts = [int(r["conflicts"]) for r in rows if r["conflicts"]]
    return dict(
        n=len(rows),
        statuses={s: counts[s] for s in STATUSES},
        successes=len(wins),
        par2_seconds=mean(r["par2"] for r in rows),
        median_seconds=median(r["seconds"] for r in wins) if wins else None,
        median_conflicts=median(conflicts) if conflicts else None,
        conflicts_n=len(conflicts),
        full_table1=sum(r["table1_match"] == "yes" for r in wins),
        delta_w_patterns=len({r["delta_w"] for r in wins}),
    )


def variant_table(manifest, runs, timeout):
    lines = [
        "| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) "
        "| Median conflicts (n) | Full Table 1 / success | ΔW patterns |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, atoms in manifest["variants"].items():
        stats = variant_statistics([runs[name, s] for s in manifest["seeds"]])
        statuses = " / ".join(str(stats["statuses"][s]) for s in STATUSES)
        wins = stats["successes"]
        full = stats["full_table1"]
        lines.append(
            f"| `{name}` | {len(atoms)} | {statuses} "
            f"| {wins}/{stats['n']} | {fmt(stats['par2_seconds'])} "
            f"| {fmt(stats['median_seconds'])} "
            f"| {fmt(stats['median_conflicts'], 1)} ({stats['conflicts_n']}) "
            f"| {f'{full}/{wins}' if wins else '—'} | {stats['delta_w_patterns'] if wins else '—'} |")
    late = sum(r["status"] == "SAT" and not r["success"] for r in runs.values())
    if late:
        lines.append(f"\n{late} SAT results finished after the timeout and count as failures.")
    return "\n".join(lines)


def deviation_counts(paths):
    return Counter(cell for path in paths for cell in path)


def deviation_table(manifest, runs):
    lines = ["| Variant | Successes | Deviating cells (count of successes) |", "|---|---:|---|"]
    for name in manifest["variants"]:
        wins = [runs[name, s] for s in manifest["seeds"] if runs[name, s]["success"]]
        cells = deviation_counts(parse_deviations(r["deviations"]) for r in wins)
        order = {c: i for i, c in enumerate(COLUMNS)}
        text = ", ".join(f"Δ{c}{t}: {n}" for (c, t), n in
                         sorted(cells.items(), key=lambda item: (item[0][1], order[item[0][0]])))
        lines.append(f"| `{name}` | {len(wins)} | {text or 'none'} |")
    return "\n".join(lines)


def contrast_statistics(manifest, runs):
    seeds = manifest["seeds"]
    contrasts = []
    for before, after in manifest["contrasts"]:
        diffs = [runs[after, s]["par2"] - runs[before, s]["par2"] for s in seeds]
        success = 100 * mean(runs[after, s]["success"] - runs[before, s]["success"] for s in seeds)
        counts = Counter("lower" if d < 0 else "higher" if d > 0 else "tied" for d in diffs)
        contrasts.append(dict(
            before=before, after=after, success_delta_pp=success, par2_delta_mean=mean(diffs),
            par2_ci95=list(bootstrap_ci(diffs)), counts={k: counts[k] for k in ("lower", "higher", "tied")},
        ))
    return contrasts


def contrast_table(manifest, runs, timeout, *, contrasts=None):
    lines = [
        "| Change | Success Δ (pp) | Mean PAR2 Δ (s) | 95% paired interval (s) | lower / higher / tied |",
        "|---|---:|---:|---:|---:|",
    ]
    if contrasts is None:
        contrasts = contrast_statistics(manifest, runs)
    for row in contrasts:
        low, high = row["par2_ci95"]
        counts = row["counts"]
        lines.append(f"| `{row['before']}` → `{row['after']}` | {row['success_delta_pp']:+.1f} "
                     f"| {row['par2_delta_mean']:+.3f} | [{low:+.3f}, {high:+.3f}] "
                     f"| {counts['lower']} / {counts['higher']} / {counts['tied']} |")
    return "\n".join(lines)


def control_rank(par2, c, controls):
    return 1 + sum(par2[n] < par2[c] for n in controls), 1 + sum(par2[n] == par2[c] for n in controls)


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
        rank, tied = control_rank(par2, c, controls)
        rank_label = f"{rank} of {len(names)}"
        if tied > 1:
            rank_label += f" ({tied} tied)"
        lines.append(
            f"| `{background}` | {par2[c]:.3f} | {values[0]:.3f} / {median(values):.3f} / {values[-1]:.3f} "
            f"| {rank_label} | {wins[c]}/{len(seeds)} "
            f"| {min(wins[n] for n in controls)}/{len(seeds)} / {max(wins[n] for n in controls)}/{len(seeds)} |")
    return "\n".join(lines)


def rule_statistics(name, rows):
    records = [(parse_deviations(r["deviations"]), (r["group_c_m1_flags"], r["group_c_m2_flags"]),
                f"{name} seed {r['seed']}") for r in rows if r["success"]]
    return w5_table(records)


def rule_section(manifest, runs):
    parts = []
    for name in manifest["rule_variants"]:
        rows = [runs[name, s] for s in manifest["seeds"]]
        counts, counterexamples = rule_statistics(name, rows)
        parts.append(f"### `{name}`\n\n" + format_w5_table(
            counts, counterexamples, timeouts=sum(not r["success"] for r in rows)))
    return "\n\n".join(parts)


def report(manifest, runs, timeout, *, contrasts=None):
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
        sections.append("## Paired contrasts\n\n" + contrast_table(manifest, runs, timeout, contrasts=contrasts)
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


# ---------------------------------------------------------------------------
# Round 2 report (--mode v2)
# ---------------------------------------------------------------------------

ALPHA = 0.05
PATH_THRESHOLD_PP = 10.0
W457 = frozenset({("W", 4), ("W", 5), ("W", 7)})


def path_event(row, event):
    """Whether a run is a verified on-time success with the given Table 1 structure."""
    if event not in PATH_EVENTS:
        raise ValueError(f"unknown path event {event!r}")
    if not row["success"]:
        return False
    if event == "table1_full":
        return row["table1_match"] == "yes"
    cells = set(parse_deviations(row["deviations"]))
    return not cells & (E4_COPIES if event == "no_e4_slash" else W457)


def _display(manifest, name):
    return manifest.get("aliases", {}).get(name, name)


def _change(manifest, before, after):
    return f"`{_display(manifest, before)}` → `{_display(manifest, after)}`"


def _values(manifest, runs, name, metric, timeout):
    rows = [runs[name, s] for s in manifest["seeds"]]
    return stats_v2.par2_times(rows, timeout) if metric == "par2" else stats_v2.capped_times(rows, timeout)


def _paired_item(cid, change, diffs, label, resamples, permutations, before=None, after=None, censored=(None, None)):
    boot = stats_v2.paired_studentized_bootstrap_pvalue(diffs, resamples=resamples, label=f"{label}/t")
    flip = stats_v2.paired_sign_flip_pvalue(diffs, permutations=permutations, label=f"{label}/flip")
    rel = None
    if before is not None:
        rel = stats_v2.paired_relative_ci(before, after, resamples=resamples, label=f"{label}/rel")
    return dict(
        id=cid, change=change, mean=boot["mean"], rel=rel, boot=boot, flip=flip,
        ci95=stats_v2.paired_bootstrap_ci(diffs, resamples=resamples, label=f"{label}/ci"),
        sign=stats_v2.paired_sign_test_pvalue(diffs),
        diag=stats_v2.difference_diagnostics(diffs, censored_before=censored[0], censored_after=censored[1]),
    )


def paired_family(manifest, runs, timeout, name, metric, contrasts, interactions=(), *,
                  resamples=10000, permutations=100000):
    """Test every change of one pre-specified family and Holm-adjust within it."""
    items = []
    for cid, before, after in contrasts:
        b = _values(manifest, runs, before, metric, timeout)
        a = _values(manifest, runs, after, metric, timeout)
        censored = tuple(sum(not runs[v, s]["success"] for s in manifest["seeds"]) for v in (before, after))
        items.append(_paired_item(cid, _change(manifest, before, after), [y - x for x, y in zip(b, a)],
                                  f"{manifest['plan']}/{name}/{metric}/{cid}", resamples, permutations,
                                  before=b, after=a, censored=censored))
    for cid, first, second in interactions:
        b1, a1, b2, a2 = (_values(manifest, runs, v, metric, timeout) for v in (*first, *second))
        diffs = [(w - x) - (z - y) for x, w, y, z in zip(b1, a1, b2, a2)]
        change = f"({_change(manifest, *first)}) − ({_change(manifest, *second)})"
        items.append(_paired_item(cid, change, diffs, f"{manifest['plan']}/{name}/{metric}/{cid}",
                                  resamples, permutations))
    primary = stats_v2.holm_adjust([item["boot"]["pvalue"] for item in items])
    sensitivity = stats_v2.holm_adjust([item["flip"]["pvalue"] for item in items])
    for item, p1, p2 in zip(items, primary, sensitivity):
        rel = item["rel"]
        degenerate = item["boot"]["degenerate"] or item["flip"]["degenerate"] or bool(rel and rel["degenerate"])
        item.update(p_adj_primary=p1, p_adj_sensitivity=p2, **stats_v2.classify_effect(
            delta=item["mean"], rel_delta=rel and rel["rel_delta"], rel_ci95=rel and rel["ci95"],
            p_adj_primary=p1, p_adj_sensitivity=p2, degenerate=degenerate))
        if rel is None:
            item["label"] = "n/a"  # a difference-in-differences has no own before arm
    return items


def _p(value):
    return f"{value:.4f}" if value >= 1e-4 else f"{value:.1e}"


def _pct(value):
    return "—" if value is None else f"{100 * value:+.1f}%"


def paired_table(items, unit="s"):
    lines = [
        f"| ID | Change | Mean Δ ({unit}) | 95% CI ({unit}) | Relative Δ | 95% relative CI "
        "| p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness "
        "| Not on time before / after | Label | Robustness |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for item in items:
        rel, sign, diag = item["rel"], item["sign"], item["diag"]
        rel_ci = "—"
        if rel and rel["ci95"]:
            rel_ci = f"[{_pct(rel['ci95'][0])}, {_pct(rel['ci95'][1])}]"
        censored = "—"
        if diag["censored_rate_before"] is not None:
            censored = f"{round(diag['censored_rate_before'] * diag['n'])} / {round(diag['censored_rate_after'] * diag['n'])}"
        # The flag also fires on a censoring-rate gap, which can happen with no skewness to print.
        skew = ("—" if diag["skewness"] is None else f"{diag['skewness']:+.2f}") \
            + (" ⚑" if diag["asymmetry_flag"] else "")
        lines.append(
            f"| {item['id']} | {item['change']} | {item['mean']:+.3f} "
            f"| [{item['ci95'][0]:+.3f}, {item['ci95'][1]:+.3f}] | {_pct(rel and rel['rel_delta'])} | {rel_ci} "
            f"| {_p(item['boot']['pvalue'])} | {_p(item['p_adj_primary'])} "
            f"| {_p(item['flip']['pvalue'])} | {_p(item['p_adj_sensitivity'])} "
            f"| {sign['n_pos']} / {sign['n_neg']} / {sign['n_tie']} ({_p(sign['pvalue'])}) | {skew} "
            f"| {censored} | {item['label']} | {item['robustness']} |")
    return "\n".join(lines)


def path_family(manifest, runs, contrasts, event):
    """Exact McNemar tests of one path event over all seeds, Holm-adjusted within the family."""
    seeds = manifest["seeds"]
    items = []
    for cid, before, after in contrasts:
        eb = [path_event(runs[before, s], event) for s in seeds]
        ea = [path_event(runs[after, s], event) for s in seeds]
        b = sum(x and not y for x, y in zip(eb, ea))
        c = sum(y and not x for x, y in zip(eb, ea))
        subset = []
        for name in (before, after):
            wins = [runs[name, s] for s in seeds if runs[name, s]["success"]]
            subset.append((sum(path_event(r, event) for r in wins), len(wins)))
        (yes_b, k_b), (yes_a, k_a) = subset
        items.append(dict(
            id=cid, change=_change(manifest, before, after), before=sum(eb), after=sum(ea), b=b, c=c,
            delta_pp=100 * (sum(ea) - sum(eb)) / len(seeds), mcnemar=stats_v2.mcnemar_exact_pvalue(b, c),
            subset=subset, fisher=stats_v2.fisher_exact_pvalue(yes_b, k_b - yes_b, yes_a, k_a - yes_a),
        ))
    for item, p in zip(items, stats_v2.holm_adjust([item["mcnemar"]["pvalue"] for item in items])):
        item["p_adj"] = p
        item["meets"] = p < ALPHA and abs(item["delta_pp"]) >= PATH_THRESHOLD_PP
    return items


def path_table(items, n):
    lines = [
        f"| ID | Change | Event before → after (of {n}) | Δ (pp) | b / c | p McNemar | Holm p "
        f"| Holm p < {ALPHA} and \\|Δ\\| ≥ {PATH_THRESHOLD_PP:g} pp | Among successes before → after | p Fisher |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    for item in items:
        (yes_b, k_b), (yes_a, k_a) = item["subset"]
        degenerate = " (b + c = 0)" if item["mcnemar"]["degenerate"] else ""
        lines.append(
            f"| {item['id']} | {item['change']} | {item['before']} → {item['after']} | {item['delta_pp']:+.1f} "
            f"| {item['b']} / {item['c']} | {_p(item['mcnemar']['pvalue'])}{degenerate} | {_p(item['p_adj'])} "
            f"| {'yes' if item['meets'] else 'no'} | {yes_b}/{k_b} → {yes_a}/{k_a} | {_p(item['fisher'])} |")
    return "\n".join(lines)


def replication_passed(items):
    """The baseline effects reproduce when every replication change is a significant decrease."""
    return all(item["p_adj_primary"] < ALPHA and item["mean"] < 0 for item in items)


PAIRED_NOTE = (
    "Primary test: paired studentized bootstrap-t ({resamples:,} resamples); sensitivity: paired sign-flip "
    "({permutations:,} draws, assumes symmetric differences). Holm correction is applied separately to each "
    "test within this family (m = {m}). Intervals are uncorrected 95 % percentile intervals; the relative "
    "change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive "
    "asymmetry flag (|skewness| > {skew:g} or censoring rates more than {gap:g} pp apart).")
SCALE_NOTE = {
    "par2": "PAR2 scale (primary): unsuccessful runs count {double:g} s.",
    "capped": "Capped time scale, equal to RMST({timeout:g} s) under censoring at the timeout only (sensitivity).",
}


def _paired_section(title, manifest, runs, timeout, name, contrasts, interactions=(), *, scales, resamples, permutations):
    parts, results = [f"## {title}"], {}
    for metric in scales:
        items = paired_family(manifest, runs, timeout, name, metric, contrasts, interactions,
                              resamples=resamples, permutations=permutations)
        results[metric] = items
        parts.append(f"Family `{name}`, " + SCALE_NOTE[metric].format(double=2 * timeout, timeout=timeout)
                     + "\n\n" + paired_table(items))
    parts.append(PAIRED_NOTE.format(resamples=resamples, permutations=permutations,
                                    m=len(contrasts) + len(interactions), skew=stats_v2.ASYMMETRY_SKEWNESS,
                                    gap=100 * stats_v2.ASYMMETRY_CENSORING_GAP))
    return "\n\n".join(parts), results


def _path_sections(title, manifest, runs, name, contrasts):
    parts = [f"## {title}"]
    events = manifest["path_events"]
    for event in events:
        family = name if len(events) == 1 else f"{name}:{event}"
        parts.append(f"Family `{family}` (m = {len(contrasts)}), event: verified on-time success with "
                     f"{PATH_EVENTS[event]}.\n\n" + path_table(path_family(manifest, runs, contrasts, event),
                                                               len(manifest["seeds"])))
    parts.append("Exact McNemar test on the discordant seeds (b: event before only, c: after only), Holm "
                 "within each family. The success-subset proportions and Fisher test separate path structure "
                 "from success rate, but condition on success and are open to selection bias.")
    return "\n\n".join(parts)


def report_v2(manifest, runs, timeout, *, resamples=10000, permutations=100000):
    """Report a Round 2 batch by its pre-specified families (FOLLOWUP_V2_PLAN.md §3.4)."""
    if "primary_contrasts" not in manifest:
        raise ValueError("manifest has no Round 2 families; use the default mode")
    plan, env, seeds = manifest["plan"], manifest["environment"], manifest["seeds"]
    seed_label = f"{seeds[0]}–{seeds[-1]}" if seeds == list(range(seeds[0], seeds[-1] + 1)) else ", ".join(map(str, seeds))
    run_python = manifest.get("python_version", "unrecorded")
    sections = [
        f"# Round 2 batch `{plan}`",
        f"Source: {manifest['source']}. Seeds {seed_label} ({len(seeds)}), timeout {manifest['timeout_seconds']} s, "
        f"{manifest['workers']} workers, Kissat {manifest['solver_version']} options "
        f"{manifest['solver_options'] or 'none'}, {env['cpu']}, {env['os']}, git {manifest['git_revision']}, "
        f"Python {run_python} (batch) / {platform.python_version()} (report). "
        "Do not pool these runs with the formal or Round 1 batches, and do not compare them with another batch.",
        "Reading rules: a Holm p ≥ 0.05 does not show that an effect is absent or that two variants are "
        "equivalent. Labels: − / + significant with a relative change of at least 10 %; 0a significant, point "
        "estimate and 95 % relative CI within ±10 %; 0a* significant, small estimate but CI crossing ±10 %; "
        "0b not significant, CI within ±10 %; 0c not significant, CI crossing ±10 % (inconclusive).",
        "## Outcomes\n\n" + variant_table(manifest, runs, timeout),
    ]
    options = dict(resamples=resamples, permutations=permutations)
    gate_note = ""
    if manifest.get("replication_contrasts"):
        rep = manifest["replication_contrasts"]
        if manifest["replication_metric"] == "par2":
            text, results = _paired_section("Replication of the Round 1 baseline effects", manifest, runs, timeout,
                                            f"{plan}-rep", rep, scales=("par2", "capped"), **options)
            if manifest.get("replication_gate"):
                passed = replication_passed(results["par2"])
                text += ("\n\nReplication gate: **passed**, every replication change is a significant decrease."
                         if passed else
                         "\n\nReplication gate: **not passed**. The primary attributions below are downgraded "
                         "to inconclusive, descriptive observations; do not claim necessity from them.")
                if not passed:
                    gate_note = "\n\n**Replication gate not passed: read this family as descriptive only.**"
            sections.append(text)
        else:
            sections.append(_path_sections("Replication of the Round 1 path effects", manifest, runs,
                                           f"{plan}-rep", rep))
    if manifest["primary_contrasts"]:  # a --variants subset can leave a family empty
        primary_name = f"{plan}-{manifest.get('primary_family', 'primary')}"
        text, _ = _paired_section("Pre-specified primary comparisons", manifest, runs, timeout, primary_name,
                                  manifest["primary_contrasts"], scales=("par2", "capped"), **options)
        sections.append(text + gate_note)
    if manifest.get("path_contrasts"):
        sections.append(_path_sections("Path structure", manifest, runs, f"{plan}-path", manifest["path_contrasts"]))
    if manifest.get("secondary_contrasts") or manifest.get("interaction_contrasts"):
        text, _ = _paired_section("Secondary and exploratory comparisons", manifest, runs, timeout, f"{plan}-sub",
                                  manifest.get("secondary_contrasts", []), manifest.get("interaction_contrasts", []),
                                  scales=("par2",), **options)
        sections.append(text + "\n\nSecondary family: report it as exploratory; it does not dilute "
                        "or support the primary family.")
    sections.append("## Table 1 deviations among successes (descriptive)\n\n" + deviation_table(manifest, runs))
    if manifest["rule_variants"]:
        sections.append("## Frozen W5 rule (descriptive)\n\n" + rule_section(manifest, runs))
    return "\n\n".join(sections) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--mode", choices=("v1", "v2"), default="v1",
                        help="v1: Round 1 exploratory report (default); v2: Round 2 pre-specified families")
    args = parser.parse_args(argv)
    try:
        batch = read_batch(args.manifest, args.runs)
        print((report_v2 if args.mode == "v2" else report)(*batch), end="")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
