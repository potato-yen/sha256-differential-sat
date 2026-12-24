"""Validate the archived Follow-up Round 2 batches (P1-P3) and prepare public dashboard data.

All statistics come directly from scripts/stats_v2.py via scripts/summarize_cadical.py,
scripts/summarize_followup.py and scripts/check_level0.py. No raw collision message pairs
(m1_hex / m2_hex) are published in the Round 2 JSON payloads.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from difflib import unified_diff
import json
from math import fsum, sqrt
from pathlib import Path
import re
from statistics import mean, median

from scripts import check_level0 as level0
from scripts import stats_v2
from scripts import summarize_cadical as cadical
from scripts import summarize_followup as followup_report
from scripts.followup import (
    C_STEPS, COLUMNS, E4_COPIES, STEPS, V2_PLANS, parse_deviations, parse_variant, path_class,
)
from scripts.prepare_followup_data import (
    DELTA_W, ENVIRONMENT_FIELDS, GROUP_C_FLAGS, PATH_CLASSES, SHA256, prepare_rules,
)
from scripts.summarize_experiment import CONFIGS, STAT_FIELDS

PYTHON_VERSION_LINE = re.compile(r"Python [0-9.]+ \(batch\) / [0-9.]+ \(report\)")
CANONICAL_8 = ("none", "C", "B", "B+C", "A", "A+C", "A+B", "A+B+C")
CADICAL_ORDER = (*CANONICAL_8, "B+Cs9+Cs10")
ABLATION_BC_ORDER = (
    "B",
    "B+Cs9",
    "B+Cs10",
    "B+Cs9+Cs10",
    "B+Cs4+Cs5+Cs6+Cs7+Cs8",
    "B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs10",
    "B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs9",
    "B+C",
)
ABLATION_AC_ORDER = (
    "A",
    "A+Cs5",
    "A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10",
    "A+C",
)
CORE_TARGETS = ("M1.e8[31]", "M2.e8[31]", "M1.e9[31]", "M2.e9[31]")
OTHER_TARGETS = (
    "M1.e4[31]", "M2.e4[31]",
    "M1.e6[9]", "M2.e6[9]",
    "M1.e6[18]", "M2.e6[18]",
    "M1.e6[29]", "M2.e6[29]",
    "M1.e6[31]", "M2.e6[31]",
)
STEP_NUMBERS = (4, 5, 6, 7, 8, 9, 10)
W457 = frozenset({("W", 4), ("W", 5), ("W", 7)})


def _normalize_python_version(text):
    return PYTHON_VERSION_LINE.sub("Python <batch> (batch) / <report> (report)", text)


def _check_report(name, generated, archived_path):
    expected = archived_path.read_text(encoding="utf-8")
    if _normalize_python_version(generated) != _normalize_python_version(expected):
        diff = "".join(unified_diff(
            expected.splitlines(True),
            generated.splitlines(True),
            fromfile=str(archived_path),
            tofile=f"recomputed:{name}",
        ))
        raise ValueError(f"{name}: regenerated report differs from archived report\n{diff[:2000]}")


def _validate_environment(name, environment):
    if not isinstance(environment, dict):
        raise ValueError(f"{name}: manifest has invalid environment")
    for field, expected_type in ENVIRONMENT_FIELDS.items():
        if type(environment.get(field)) is not expected_type:
            raise ValueError(f"{name}: manifest environment has invalid {field}")
    if environment["memory_limit_bytes"] < 0:
        raise ValueError(f"{name}: manifest environment has invalid memory_limit_bytes")
    return {field: environment[field] for field in ENVIRONMENT_FIELDS}


def _validate_sat_row(label, key, row):
    if row["status"] != "SAT":
        return
    if row["working_equal"] != "yes" or row["output_equal"] != "yes" or row["violated_atoms"]:
        raise ValueError(f"{label} run {key}: inconsistent independent verification flags")
    for field in ("group_c_m1_flags", "group_c_m2_flags"):
        if not GROUP_C_FLAGS.fullmatch(row[field]):
            raise ValueError(f"{label} run {key}: invalid {field}")
    if not DELTA_W.fullmatch(row["delta_w"]):
        raise ValueError(f"{label} run {key}: invalid ΔW length or word")
    cells = parse_deviations(row["deviations"])
    if len(set(cells)) != len(cells) or any(c not in COLUMNS or not 0 <= t < STEPS for c, t in cells):
        raise ValueError(f"{label} run {key}: invalid deviation cells")
    expected_match = "no" if cells else "yes"
    if row["table1_match"] != expected_match or int(row["table1_words"]) != STEPS * len(COLUMNS) - len(cells):
        raise ValueError(f"{label} run {key}: Table 1 verification flags disagree with deviations")


def _validate_cadical_archive(label, manifest, runs, expected_phase, expected_seeds, expected_timeout):
    if manifest.get("phase") != expected_phase:
        raise ValueError(f"{label}: expected phase {expected_phase!r}, got {manifest.get('phase')!r}")
    if manifest["seeds"] != list(expected_seeds) or manifest["timeout_seconds"] != expected_timeout:
        raise ValueError(f"{label}: manifest seeds or timeout differ from the design")
    if set(manifest["variants"]) != set(CADICAL_ORDER):
        raise ValueError(f"{label}: manifest variants differ from the 9-variant design")
    _validate_environment(label, manifest.get("environment"))
    for field in ("base_body_sha256", "c_driver_sha256", "mapping_sha256", "solver_sha256"):
        if not SHA256.fullmatch(manifest[field]):
            raise ValueError(f"{label}: manifest has invalid {field}")
    if any(not SHA256.fullmatch(digest) for digest in manifest["cnf_sha256"].values()):
        raise ValueError(f"{label}: manifest has invalid CNF hash")
    jobs = [tuple(job) for job in manifest["planned_jobs"]]
    if len(jobs) != len(runs) or set(jobs) != runs.keys():
        raise ValueError(f"{label}: manifest job schedule differs from archived runs")
    for order, key in enumerate(jobs, start=1):
        row = runs[key]
        if row["schedule_order"] != str(order):
            raise ValueError(f"{label} run {key}: schedule_order differs from manifest")
        for field in STAT_FIELDS:
            if row[field] and int(row[field]) < 0:
                raise ValueError(f"{label} run {key}: negative {field}")
        _validate_sat_row(label, key, row)


def _validate_v2_followup_archive(plan, manifest, runs):
    design = V2_PLANS[plan]
    if manifest["plan"] != plan or set(manifest["variants"]) != set(design["variants"]):
        raise ValueError(f"{plan}: manifest plan or variants differ from V2_PLANS")
    if (manifest["seeds"] != list(design["default_seeds"]) or manifest["timeout_seconds"] != 300
            or manifest["workers"] != 12 or manifest["solver_version"] != "4.0.4"):
        raise ValueError(f"{plan}: manifest run settings differ from V2_PLANS")
    _validate_environment(plan, manifest.get("environment"))
    for field in ("base_body_sha256", "c_driver_sha256", "mapping_sha256", "solver_sha256"):
        if not SHA256.fullmatch(manifest[field]):
            raise ValueError(f"{plan}: manifest has invalid {field}")
    if any(not SHA256.fullmatch(digest) for digest in manifest["cnf_sha256"].values()):
        raise ValueError(f"{plan}: manifest has invalid CNF hash")
    jobs = [tuple(job) for job in manifest["planned_jobs"]]
    if len(jobs) != len(runs) or set(jobs) != runs.keys():
        raise ValueError(f"{plan}: manifest job schedule differs from archived runs")
    for order, key in enumerate(jobs, start=1):
        row = runs[key]
        if row["schedule_order"] != str(order):
            raise ValueError(f"{plan} run {key}: schedule_order differs from manifest")
        if row["conflicts"] and int(row["conflicts"]) < 0:
            raise ValueError(f"{plan} run {key}: invalid conflicts")
        _validate_sat_row(plan, key, row)


def _cumulative_points(times, n):
    k = len(times)
    return [[t, i / n] for i, t in enumerate(times, 1) if i == k or times[i] != t]


def _sample_sd(values):
    if len(values) < 2:
        return 0.0
    avg = fsum(values) / len(values)
    return sqrt(fsum((v - avg) ** 2 for v in values) / (len(values) - 1))


def _serialize_paired_item(item, before=None, after=None):
    rel, sign, diag = item["rel"], item["sign"], item["diag"]
    degenerate = (
        item["boot"]["degenerate"]
        or item["flip"]["degenerate"]
        or bool(rel and rel["degenerate"])
    )
    return dict(
        id=item["id"],
        before=before,
        after=after,
        change=item["change"].replace("`", ""),
        mean=item["mean"],
        ci95=list(item["ci95"]),
        rel_delta=None if rel is None else rel["rel_delta"],
        rel_ci95=None if (rel is None or rel["ci95"] is None) else list(rel["ci95"]),
        p_boot=item["boot"]["pvalue"],
        p_adj_primary=item["p_adj_primary"],
        p_flip=item["flip"]["pvalue"],
        p_adj_sensitivity=item["p_adj_sensitivity"],
        sign=dict(
            n_pos=sign["n_pos"],
            n_neg=sign["n_neg"],
            n_tie=sign["n_tie"],
            pvalue=sign["pvalue"],
        ),
        skewness=diag["skewness"],
        asymmetry_flag=diag["asymmetry_flag"],
        not_on_time_before=(
            None if diag["censored_rate_before"] is None
            else round(diag["censored_rate_before"] * diag["n"])
        ),
        not_on_time_after=(
            None if diag["censored_rate_after"] is None
            else round(diag["censored_rate_after"] * diag["n"])
        ),
        label=item["label"],
        robustness=item["robustness"],
        degenerate=degenerate,
    )


def _serialize_paired_family(items, contrasts=()):
    by_id = {cid: (b, a) for cid, b, a in contrasts}
    return [_serialize_paired_item(item, *by_id.get(item["id"], (None, None))) for item in items]


def _serialize_path_item(item, before=None, after=None, event=None):
    (yes_b, k_b), (yes_a, k_a) = item["subset"]
    return dict(
        id=item["id"],
        before=before,
        after=after,
        event=event,
        change=item["change"].replace("`", ""),
        event_before=item["before"],
        event_after=item["after"],
        delta_pp=item["delta_pp"],
        b=item["b"],
        c=item["c"],
        p_mcnemar=item["mcnemar"]["pvalue"],
        mcnemar_degenerate=item["mcnemar"]["degenerate"],
        p_adj=item["p_adj"],
        meets=item["meets"],
        success_before=[yes_b, k_b],
        success_after=[yes_a, k_a],
        p_fisher=item["fisher"],
    )


def _serialize_cross_item(item, with_ratio):
    out = dict(
        key=item["key"],
        label=f"Solver × {'(B→B+Cs9+Cs10)' if item['key'] == 'Cs9+10' else item['key']}",
        cadical_mean=item["cadical"],
        kissat_mean=item["kissat"],
        diff=item["perm"]["diff"],
        ci95=list(item["ci"]["ci95"]),
        p_perm=item["perm"]["pvalue"],
        p_adj=item["p_adj"],
        degenerate=bool(item["perm"]["degenerate"] or item["ci"]["degenerate"]),
    )
    if with_ratio:
        r = item["ratio"]
        out.update(
            ratio_cadical=r["ratio_a"],
            ratio_kissat=r["ratio_b"],
            ratio_diff=r["diff"],
            ratio_ci95=None if r["ci95"] is None else list(r["ci95"]),
        )
    return out


def _solver_stats_from_dict_rows(rows):
    def summarize(group):
        result = {}
        for field in STAT_FIELDS:
            vals = [int(r[field]) for r in group if r[field]]
            entry = dict(n=len(vals), median=median(vals) if vals else None)
            if field == "max_rss_bytes":
                entry["peak_mib"] = max(vals) / 2**20 if vals else None
            result[field] = entry
        return result

    return dict(
        all=summarize(rows),
        by_status={s: summarize([r for r in rows if r["status"] == s]) for s in cadical.STATUSES},
    )


def _solver_stats_from_run_objects(rows):
    def summarize(group):
        result = {}
        for field in STAT_FIELDS:
            vals = [getattr(r, field) for r in group if getattr(r, field) is not None]
            entry = dict(n=len(vals), median=median(vals) if vals else None)
            if field == "max_rss_bytes":
                entry["peak_mib"] = max(vals) / 2**20 if vals else None
            result[field] = entry
        return result

    return dict(
        all=summarize(rows),
        by_status={s: summarize([r for r in rows if r.status == s]) for s in cadical.STATUSES},
    )


def _cadical_variant_summary(name, rows, timeout, include_behavior=True):
    counts = Counter(r["status"] for r in rows)
    wins = [r for r in rows if r["success"]]
    times = sorted(r["seconds"] for r in wins)
    all_times = [r["seconds"] for r in rows]
    paths = [parse_deviations(r["deviations"]) for r in wins]
    classes = Counter(map(path_class, paths))
    capped = stats_v2.capped_times(rows, timeout)
    sats = [r for r in rows if r["status"] == "SAT"]
    traces = {(r["conflicts"], r["decisions"], r["propagations"], r["m1_hex"], r["m2_hex"]) for r in rows}
    witnesses = {cadical.witness_sha(r) for r in sats}
    is_det = len(rows) > 1 and len(traces) == 1 and len(sats) == len(rows)
    out = dict(
        name=name,
        mask=cadical.VARIANT_TO_MASK.get(name),
        n=len(rows),
        statuses={s: counts[s] for s in cadical.STATUSES},
        late_sat=counts["SAT"] - len(wins),
        successes=len(wins),
        success_rate=len(wins) / len(rows),
        par2_seconds=mean(r["par2"] for r in rows),
        rmst_seconds=mean(capped),
        min_seconds=times[0] if times else None,
        median_seconds=median(times) if times else None,
        max_seconds=times[-1] if times else None,
        success_seconds=times,
        cumulative=_cumulative_points(times, len(rows)),
        full_table1=sum(r["table1_match"] == "yes" for r in wins),
        delta_w_patterns=len({r["delta_w"] for r in wins}),
        path_classes={label: classes[label] for label in PATH_CLASSES},
        deviations={f"{c}{t}": n for (c, t), n in followup_report.deviation_counts(paths).items()},
        solver_stats=_solver_stats_from_dict_rows(rows),
        seed_sensitivity=dict(
            runs=len(rows),
            sat_runs=len(sats),
            distinct_conflicts=len({r["conflicts"] for r in rows}),
            distinct_decisions=len({r["decisions"] for r in rows}),
            distinct_propagations=len({r["propagations"] for r in rows}),
            distinct_witnesses=len(witnesses),
            distinct_trajectories=len(traces),
            is_deterministic=is_det,
            time_min=min(all_times),
            time_median=median(all_times),
            time_max=max(all_times),
            time_sd=_sample_sd(all_times),
        ),
    )
    if include_behavior:
        # Never export raw m1_hex / m2_hex; keep compact per-run metrics only.
        out["behavior"] = [
            dict(
                status=r["status"],
                success=r["success"],
                seconds=r["seconds"],
                conflicts=int(r["conflicts"]) if r["conflicts"] else None,
                decisions=int(r["decisions"]) if r["decisions"] else None,
                propagations=int(r["propagations"]) if r["propagations"] else None,
            )
            for r in rows
        ]
    return out


def _kissat_formal_variant_summary(mask, rows, timeout, include_behavior=True):
    name = cadical.MASK_TO_VARIANT[mask]
    counts = Counter(r.status for r in rows)
    wins = [r for r in rows if r.success(timeout)]
    times = sorted(r.seconds for r in wins)
    capped = stats_v2.capped_times(rows, timeout)
    sats = [r for r in rows if r.status == "SAT"]
    out = dict(
        name=name,
        mask=mask,
        n=len(rows),
        statuses={s: counts[s] for s in cadical.STATUSES},
        late_sat=counts["SAT"] - len(wins),
        successes=len(wins),
        success_rate=len(wins) / len(rows),
        par2_seconds=mean(r.par2(timeout) for r in rows),
        rmst_seconds=mean(capped),
        min_seconds=times[0] if times else None,
        median_seconds=median(times) if times else None,
        max_seconds=times[-1] if times else None,
        success_seconds=times,
        cumulative=_cumulative_points(times, len(rows)),
        full_table1=sum(r.table1_match for r in wins),
        solver_stats=_solver_stats_from_run_objects(rows),
        seed_sensitivity=dict(
            runs=len(rows),
            sat_runs=len(sats),
            distinct_conflicts=len({r.conflicts for r in rows}),
            distinct_decisions=len({r.decisions for r in rows}),
            distinct_propagations=len({r.propagations for r in rows}),
            is_deterministic=False,
        ),
    )
    if include_behavior:
        out["behavior"] = [
            dict(
                status=r.status,
                success=r.success(timeout),
                seconds=r.seconds,
                conflicts=r.conflicts,
                decisions=r.decisions,
                propagations=r.propagations,
            )
            for r in rows
        ]
    return out


def _bridge_variant_summary(name, rows, timeout):
    counts = Counter(r["status"] for r in rows)
    wins = [r for r in rows if r["success"]]
    times = sorted(r["seconds"] for r in wins)
    paths = [parse_deviations(r["deviations"]) for r in wins]
    capped = stats_v2.capped_times(rows, timeout)
    return dict(
        name=name,
        mask=cadical.VARIANT_TO_MASK.get(name),
        n=len(rows),
        statuses={s: counts[s] for s in cadical.STATUSES},
        late_sat=counts["SAT"] - len(wins),
        successes=len(wins),
        success_rate=len(wins) / len(rows),
        par2_seconds=mean(r["par2"] for r in rows),
        rmst_seconds=mean(capped),
        min_seconds=times[0] if times else None,
        median_seconds=median(times) if times else None,
        max_seconds=times[-1] if times else None,
        success_seconds=times,
        cumulative=_cumulative_points(times, len(rows)),
        full_table1=sum(r["table1_match"] == "yes" for r in wins),
        delta_w_patterns=len({r["delta_w"] for r in wins}),
        deviations={f"{c}{t}": n for (c, t), n in followup_report.deviation_counts(paths).items()},
        solver_stats=_solver_stats_from_dict_rows(rows),
        seed_sensitivity=dict(
            runs=len(rows),
            sat_runs=counts["SAT"],
            distinct_conflicts=len({r["conflicts"] for r in rows}),
            distinct_decisions=len({r["decisions"] for r in rows}),
            distinct_propagations=len({r["propagations"] for r in rows}),
            is_deterministic=False,
        ),
    )


def _compute_cadical_formal_job(v2_root_str):
    v2_root = Path(v2_root_str)
    cad_dir = v2_root / "cadical-formal"
    cm, cr, ct = cadical.read_cadical(cad_dir / "manifest.json", cad_dir / "runs.csv")
    _validate_cadical_archive("cadical-formal", cm, cr, "formal", range(101, 201), 300)

    # Compute each pre-specified family ONCE, then verify archived report.md from the same results.
    p1_a_par2 = followup_report.paired_family(cm, cr, ct, "P1-A", "par2", cadical.FAMILY_A)
    p1_a_cap = followup_report.paired_family(cm, cr, ct, "P1-A", "capped", cadical.FAMILY_A)
    p1_b_par2 = followup_report.paired_family(cm, cr, ct, "P1-B", "par2", cadical.FAMILY_B)
    p1_b_cap = followup_report.paired_family(cm, cr, ct, "P1-B", "capped", cadical.FAMILY_B)
    p1_ap_par2 = cadical.factorial_family(cm, cr, ct, "par2", resamples=10000, permutations=100000)
    p1_ap_cap = cadical.factorial_family(cm, cr, ct, "capped", resamples=10000, permutations=100000)
    p1_c = cadical.path_family_c(cm, cr)
    p1_x = followup_report.paired_family(cm, cr, ct, "P1-x", "par2", cadical.EXPLORATORY)

    # Rebuild the archived report from the exact objects above to guarantee byte-for-byte traceability
    # (normalizing only the Python report version).
    env, seeds = cm["environment"], cm["seeds"]
    rows_a = [cr["A", s] for s in seeds]
    w5_counts, w5_examples = followup_report.rule_statistics("A", rows_a)
    sections = [
        f"# CaDiCaL {cm['phase']} batch",
        f"Source: {cm['source']}. CaDiCaL {cm['solver_version']} (commit {cm['solver_commit'][:12]}, "
        f"{cm['solver_compiler']}, `{cm['solver_build_flags']}`), options "
        f"`{' '.join(cm['solver_options']) or 'default'}`. Seeds {cadical.seed_label(seeds)} ({len(seeds)}), timeout "
        f"{cm['timeout_seconds']} s, {cm['workers']} workers, {env['cpu']}, {env['os']}, git "
        f"{cm['git_revision']}, Python {cm['python_version']} (batch) / 0.0.0 (report). "
        "Report apart from every Kissat batch.",
        "## Outcomes\n\n" + cadical.outcome_table(cm, cr, ct)
        + "\n\nPAR2 counts unsuccessful runs as twice the timeout; Late SAT counts as unsuccessful. Conflict "
        "medians use every run that reported statistics, so timed-out runs are truncated by the timeout. "
        "Peak RSS is CaDiCaL's own figure (on macOS 1024 times too large; resource monitor only).",
        "## Seed sensitivity of each variant (decision D5)\n\n"
        + cadical.determinism_section(cm, cr, [*cadical.FAMILY_A, *cadical.FAMILY_B, *cadical.EXPLORATORY]),
        "\n\n".join([
            "## Family P1-A: conditional simple effects (M1, M2, M3)",
            f"Family `P1-A` (m = {len(cadical.FAMILY_A)}), PAR2 (primary).\n\n" + followup_report.paired_table(p1_a_par2),
            f"Family `P1-A` (m = {len(cadical.FAMILY_A)}), capped time = RMST({ct:g} s) (sensitivity).\n\n"
            + followup_report.paired_table(p1_a_cap),
        ]),
        "\n\n".join([
            "## Family P1-B: redundant unit clauses (M5)",
            f"Family `P1-B` (m = {len(cadical.FAMILY_B)}), PAR2 (primary).\n\n" + followup_report.paired_table(p1_b_par2),
            f"Family `P1-B` (m = {len(cadical.FAMILY_B)}), capped time = RMST({ct:g} s) (sensitivity).\n\n"
            + followup_report.paired_table(p1_b_cap),
        ]),
        "\n\n".join([
            "## Family P1-A′: factorial effects and M2 reversals (one-sample, m = 9)",
            "PAR2 (primary).\n\n" + followup_report.paired_table(p1_ap_par2),
            "capped time (sensitivity).\n\n" + followup_report.paired_table(p1_ap_cap),
            "Per-seed contrasts weighted as summarize_experiment.factorial_effects (divisors 4 / 2 / 1). "
            "The 10 % relative threshold does not apply, so the label is n/a; read the sign, CI and Holm p.",
        ]),
        "## Family P1-C: path structure (M4, m = 2)\n\n" + followup_report.path_table(p1_c, len(seeds))
        + "\n\nExact McNemar over all seeds; the success-subset proportions and Fisher test separate "
        "structure from success rate but condition on success.",
        "## Frozen W5 rule on `A` (pre-specified descriptive replication)\n\n"
        + cadical.format_w5_table(w5_counts, w5_examples, timeouts=sum(not r["success"] for r in rows_a))
        + "\n\nOnly successful runs can be classified; timeouts may bias the counts.",
        "## Exploratory edges (not confirmatory)\n\n" + followup_report.paired_table(p1_x)
        + "\n\nHolm within these four edges only; label every result exploratory.",
        "## Table 1 deviations among successes (descriptive)\n\n" + followup_report.deviation_table(cm, cr),
    ]
    _check_report("cadical-formal", "\n\n".join(sections) + "\n", cad_dir / "report.md")

    fixed = cadical.deterministic_variants(cm, cr)
    all_contrasts = [*cadical.FAMILY_A, *cadical.FAMILY_B, *cadical.EXPLORATORY]
    return dict(
        meta=dict(
            phase=cm["phase"],
            solver_name=cm["solver_name"],
            solver_version=cm["solver_version"],
            solver_commit=cm["solver_commit"],
            solver_compiler=cm["solver_compiler"],
            solver_build_flags=cm["solver_build_flags"],
            solver_options=cm["solver_options"],
            seeds=cm["seeds"],
            timeout_seconds=cm["timeout_seconds"],
            workers=cm["workers"],
            git_revision=cm["git_revision"],
            mapping_sha256=cm["mapping_sha256"],
            c_driver_sha256=cm["c_driver_sha256"],
            rss_source=cm["rss_source"],
            environment=_validate_environment("cadical-formal", cm["environment"]),
        ),
        variants={name: _cadical_variant_summary(name, [cr[name, s] for s in seeds], ct) for name in CADICAL_ORDER},
        w5_rule_a=prepare_rules("A", rows_a),
        deterministic_variants=fixed,
        deterministic_contrast_impact=dict(
            both_arms=[cid for cid, b, a in all_contrasts if b in fixed and a in fixed],
            one_arm=[cid for cid, b, a in all_contrasts if (b in fixed) != (a in fixed)],
        ),
        families=dict(
            p1_a=dict(
                par2=_serialize_paired_family(p1_a_par2, cadical.FAMILY_A),
                capped=_serialize_paired_family(p1_a_cap, cadical.FAMILY_A),
            ),
            p1_b=dict(
                par2=_serialize_paired_family(p1_b_par2, cadical.FAMILY_B),
                capped=_serialize_paired_family(p1_b_cap, cadical.FAMILY_B),
            ),
            p1_a_prime=dict(
                par2=_serialize_paired_family(p1_ap_par2),
                capped=_serialize_paired_family(p1_ap_cap),
            ),
            p1_c=[
                _serialize_path_item(item, before=b, after=a, event=ev)
                for item, (_, b, a, ev) in zip(p1_c, cadical.FAMILY_C)
            ],
            exploratory_edges=_serialize_paired_family(p1_x, cadical.EXPLORATORY),
        ),
    )


def _compute_cross_solver_job(v2_root_str, formal_dir_str):
    v2_root = Path(v2_root_str)
    cad_dir = v2_root / "cadical-formal"
    bridge_dir = v2_root / "kissat-bridge-101-200"
    cad = cadical.read_cadical(cad_dir / "manifest.json", cad_dir / "runs.csv")
    kis = cadical.read_kissat_formal(Path(formal_dir_str))
    bridge = followup_report.read_batch(bridge_dir / "manifest.json", bridge_dir / "runs.csv")
    _validate_v2_followup_archive("kissat-bridge", bridge[0], bridge[1])

    p1_d_par2 = cadical.cross_family(cad, kis, bridge, "par2", resamples=10000, permutations=100000)
    p1_d_cap = cadical.cross_family(cad, kis, bridge, "capped", resamples=10000, permutations=100000)
    bm, br, bt = bridge
    cross_bridge = followup_report.paired_family(
        bm, br, bt, "kissat-bridge", "par2", [("m5", "B", "B+Cs9+Cs10")],
        resamples=10000, permutations=100000,
    )

    # Verify archived cross_solver_comparison.md from the exact computed results.
    (cm, cr, ct), (km, kr, kt) = cad, kis
    fixed = cadical.deterministic_variants(cm, cr)
    sections = [
        "# Cross-solver comparison: CaDiCaL formal vs Kissat 4.0.4 (Family P1-D, M6)",
        f"CaDiCaL {cm['solver_version']} seeds {cadical.seed_label(cm['seeds'])}; Kissat formal seeds "
        f"{cadical.seed_label(km['seeds'])} (observed before this study); Kissat bridge seeds "
        f"{cadical.seed_label(bm['seeds'])} (new). Each solver is an independent sample: runs are never paired "
        "across solvers by seed number. Primary test: Welch-t studentized permutation on per-seed contrasts "
        "(100,000 permutations), Holm over the 8 contrasts; 95 % CIs from independent resampling "
        "(10,000). A Holm p ≥ 0.05 means no cross-solver difference was detected, not that the "
        "solvers agree.",
    ]
    if fixed:
        sections.append(
            "CaDiCaL ran with its default options, where the seed first reaches the search at the "
            f"first random walk: {', '.join(f'`{n}`' for n in fixed)} ran one identical search for "
            "every seed, so their contribution to a contrast varies only by wall-clock timing. "
            "Kissat 4.0.4 randomizes from the start, so the two samples differ in how much search "
            "variation they carry; this is a limitation of the comparison, not an effect of the "
            "constraints."
        )
    sections.append(
        "## PAR2 (primary, m = 8) with the ratio sensitivity\n\n" + cadical.cross_table(p1_d_par2, True)
        + "\n\nRatio sensitivity: each factorial effect divided by that solver's mean PAR2 over its "
        "8 configurations, and B → B+Cs9+Cs10 by its own B mean, resampling (contrast, denominator) "
        "seed pairs jointly within each solver. It separates an overall speed factor from a "
        "structural difference and is not part of the m = 8 family."
    )
    sections.append(
        f"## Capped time = RMST({ct:g} s) (sensitivity, own Holm m = 8)\n\n"
        + cadical.cross_table(p1_d_cap, False)
    )
    sections.append(
        "## Kissat bridge: B → B+Cs9+Cs10 (Family P1-B, M5, inside Kissat; new data, m = 1)"
        "\n\n" + followup_report.paired_table(cross_bridge)
    )
    _check_report("cross_solver_comparison", "\n\n".join(sections) + "\n", cad_dir / "cross_solver_comparison.md")

    # Also validate kissat-bridge-101-200/report.md (family name "kissat-bridge-primary")
    bridge_par2 = followup_report.paired_family(
        bm, br, bt, "kissat-bridge-primary", "par2", bm["primary_contrasts"],
    )
    bridge_cap = followup_report.paired_family(
        bm, br, bt, "kissat-bridge-primary", "capped", bm["primary_contrasts"],
    )
    _verify_v2_report("kissat-bridge", bm, br, bt, bridge_dir / "report.md",
                      primary={"par2": bridge_par2, "capped": bridge_cap})

    # Post-hoc reference factorial effects on Kissat Formal (same stats_v2 method, explicitly marked post-hoc).
    kis_by_seed = {s: {m: kr[m, s] for m in CONFIGS} for s in km["seeds"]}
    kis_fact_par2 = cadical.finish_family([
        followup_report._paired_item(
            key, cadical.REVERSALS.get(key, key), vec, f"kissat-formal/ref/par2/{key}", 10000, 100000,
        )
        for key, vec in stats_v2.factorial_seed_contrasts(kis_by_seed, CONFIGS, kt, metric="par2").items()
    ])
    kis_fact_cap = cadical.finish_family([
        followup_report._paired_item(
            key, cadical.REVERSALS.get(key, key), vec, f"kissat-formal/ref/capped/{key}", 10000, 100000,
        )
        for key, vec in stats_v2.factorial_seed_contrasts(kis_by_seed, CONFIGS, kt, metric="capped").items()
    ])

    return dict(
        kissat_formal_meta=dict(
            phase=km["phase"],
            solver_version=km["solver_version"],
            seeds=km["seeds"],
            timeout_seconds=km["timeout_seconds"],
            workers=km["workers"],
            environment=_validate_environment("kissat-formal", km["environment"]),
        ),
        kissat_formal_variants={
            cadical.MASK_TO_VARIANT[mask]: _kissat_formal_variant_summary(
                mask, [kr[mask, s] for s in km["seeds"]], kt,
            )
            for mask in CONFIGS
        },
        kissat_bridge_meta=dict(
            plan=bm["plan"],
            solver_version=bm["solver_version"],
            seeds=bm["seeds"],
            timeout_seconds=bm["timeout_seconds"],
            workers=bm["workers"],
            git_revision=bm["git_revision"],
            mapping_sha256=bm["mapping_sha256"],
            environment=_validate_environment("kissat-bridge", bm["environment"]),
        ),
        kissat_bridge_variants={
            name: _bridge_variant_summary(name, [br[name, s] for s in bm["seeds"]], bt)
            for name in ("B", "B+Cs9+Cs10")
        },
        p1_d=dict(
            par2=[_serialize_cross_item(item, True) for item in p1_d_par2],
            capped=[_serialize_cross_item(item, False) for item in p1_d_cap],
        ),
        p1_b_kissat_bridge=dict(
            par2=_serialize_paired_family(bridge_par2, bm["primary_contrasts"]),
            capped=_serialize_paired_family(bridge_cap, bm["primary_contrasts"]),
            cross_report_par2=_serialize_paired_family(cross_bridge, [("m5", "B", "B+Cs9+Cs10")]),
        ),
        kissat_factorial_ref=dict(
            scope="post_hoc_prior_formal",
            par2=_serialize_paired_family(kis_fact_par2),
            capped=_serialize_paired_family(kis_fact_cap),
        ),
    )


def _verify_v2_report(plan, manifest, runs, timeout, report_path, *,
                      replication=None, primary=None, path_results=None,
                      secondary=None, replication_path=None):
    env, seeds = manifest["environment"], manifest["seeds"]
    seed_label = (
        f"{seeds[0]}–{seeds[-1]}"
        if seeds == list(range(seeds[0], seeds[-1] + 1))
        else ", ".join(map(str, seeds))
    )
    run_python = manifest.get("python_version", "unrecorded")
    sections = [
        f"# Round 2 batch `{plan}`",
        f"Source: {manifest['source']}. Seeds {seed_label} ({len(seeds)}), timeout {manifest['timeout_seconds']} s, "
        f"{manifest['workers']} workers, Kissat {manifest['solver_version']} options "
        f"{manifest['solver_options'] or 'none'}, {env['cpu']}, {env['os']}, git {manifest['git_revision']}, "
        f"Python {run_python} (batch) / 0.0.0 (report). "
        "Do not pool these runs with the formal or Round 1 batches, and do not compare them with another batch.",
        "Reading rules: a Holm p ≥ 0.05 does not show that an effect is absent or that two variants are "
        "equivalent. Labels: − / + significant with a relative change of at least 10 %; 0a significant, point "
        "estimate and 95 % relative CI within ±10 %; 0a* significant, small estimate but CI crossing ±10 %; "
        "0b not significant, CI within ±10 %; 0c not significant, CI crossing ±10 % (inconclusive).",
        "## Outcomes\n\n" + followup_report.variant_table(manifest, runs, timeout),
    ]

    def fmt_paired_block(title, family_name, by_scale, m):
        parts = [f"## {title}"]
        for metric, items in by_scale.items():
            parts.append(
                f"Family `{family_name}`, "
                + followup_report.SCALE_NOTE[metric].format(double=2 * timeout, timeout=timeout)
                + "\n\n" + followup_report.paired_table(items)
            )
        parts.append(followup_report.PAIRED_NOTE.format(
            resamples=10000, permutations=100000, m=m,
            skew=stats_v2.ASYMMETRY_SKEWNESS, gap=100 * stats_v2.ASYMMETRY_CENSORING_GAP,
        ))
        return "\n\n".join(parts)

    def fmt_path_block(title, family_name, by_event, m):
        parts = [f"## {title}"]
        events = manifest["path_events"]
        for event in events:
            fam = family_name if len(events) == 1 else f"{family_name}:{event}"
            parts.append(
                f"Family `{fam}` (m = {m}), event: verified on-time success with "
                f"{followup_report.PATH_EVENTS[event]}.\n\n"
                + followup_report.path_table(by_event[event], len(seeds))
            )
        parts.append(
            "Exact McNemar test on the discordant seeds (b: event before only, c: after only), Holm "
            "within each family. The success-subset proportions and Fisher test separate path structure "
            "from success rate, but condition on success and are open to selection bias."
        )
        return "\n\n".join(parts)

    gate_note = ""
    if replication is not None:
        text = fmt_paired_block(
            "Replication of the Round 1 baseline effects",
            f"{plan}-rep", replication, len(manifest["replication_contrasts"]),
        )
        if manifest.get("replication_gate"):
            passed = followup_report.replication_passed(replication["par2"])
            text += (
                "\n\nReplication gate: **passed**, every replication change is a significant decrease."
                if passed else
                "\n\nReplication gate: **not passed**. The primary attributions below are downgraded "
                "to inconclusive, descriptive observations; do not claim necessity from them."
            )
            if not passed:
                gate_note = "\n\n**Replication gate not passed: read this family as descriptive only.**"
        sections.append(text)
    if replication_path is not None:
        sections.append(fmt_path_block(
            "Replication of the Round 1 path effects",
            f"{plan}-rep", replication_path, len(manifest["replication_contrasts"]),
        ))
    if primary is not None:
        primary_name = f"{plan}-{manifest.get('primary_family', 'primary')}"
        sections.append(fmt_paired_block(
            "Pre-specified primary comparisons",
            primary_name, primary, len(manifest["primary_contrasts"]),
        ) + gate_note)
    if path_results is not None:
        sections.append(fmt_path_block(
            "Path structure", f"{plan}-path", path_results, len(manifest["path_contrasts"]),
        ))
    if secondary is not None:
        m_sec = len(manifest.get("secondary_contrasts", [])) + len(manifest.get("interaction_contrasts", []))
        sections.append(
            fmt_paired_block("Secondary and exploratory comparisons", f"{plan}-sub", secondary, m_sec)
            + "\n\nSecondary family: report it as exploratory; it does not dilute or support the primary family."
        )
    sections.append("## Table 1 deviations among successes (descriptive)\n\n" + followup_report.deviation_table(manifest, runs))
    if manifest["rule_variants"]:
        sections.append("## Frozen W5 rule (descriptive)\n\n" + followup_report.rule_section(manifest, runs))
    _check_report(plan, "\n\n".join(sections) + "\n", report_path)


def _ablation_variant_summary(manifest, name, rows, timeout):
    atoms = parse_variant(name)
    steps_present = {
        f"Cs{step}": all(f"C{k}" in atoms for k in C_STEPS[step])
        for step in STEP_NUMBERS
    }
    added_c = sum(1 for a in atoms if a.startswith("C"))
    counts = Counter(r["status"] for r in rows)
    wins = [r for r in rows if r["success"]]
    times = sorted(r["seconds"] for r in wins)
    paths = [parse_deviations(r["deviations"]) for r in wins]
    classes = Counter(map(path_class, paths))
    capped = stats_v2.capped_times(rows, timeout)
    conflicts = [int(r["conflicts"]) for r in rows if r["conflicts"]]
    w457_zero = sum(not (set(p) & W457) for p in paths)
    e4_slash = sum(bool(set(p) & E4_COPIES) for p in paths)
    return dict(
        full_name=name,
        short_name=manifest.get("aliases", {}).get(name, name),
        atoms=len(atoms),
        nclauses=manifest["nclauses"][name],
        added_c_conditions=added_c,
        steps_present=steps_present,
        n=len(rows),
        statuses={s: counts[s] for s in followup_report.STATUSES},
        successes=len(wins),
        par2_seconds=mean(r["par2"] for r in rows),
        rmst_seconds=mean(capped),
        min_seconds=times[0] if times else None,
        median_seconds=median(times) if times else None,
        max_seconds=times[-1] if times else None,
        success_seconds=times,
        cumulative=_cumulative_points(times, len(rows)),
        median_conflicts=median(conflicts) if conflicts else None,
        conflicts_n=len(conflicts),
        full_table1=sum(r["table1_match"] == "yes" for r in wins),
        w457_zero_count=w457_zero,
        e4_slash_count=e4_slash,
        no_e4_slash_count=len(wins) - e4_slash,
        delta_w_patterns=len({r["delta_w"] for r in wins}),
        path_classes={label: classes[label] for label in PATH_CLASSES},
        deviations={f"{c}{t}": n for (c, t), n in followup_report.deviation_counts(paths).items()},
        par2_by_seed=[r["par2"] for r in rows],
        conflicts_by_seed=[int(r["conflicts"]) if r["conflicts"] else None for r in rows],
        status_by_seed=[r["status"] for r in rows],
        success_by_seed=[r["success"] for r in rows],
    )


def _compute_ablation_bc_job(v2_root_str):
    path = Path(v2_root_str) / "ablation-bc"
    manifest, runs, timeout = followup_report.read_batch(path / "manifest.json", path / "runs.csv")
    _validate_v2_followup_archive("ablation-bc", manifest, runs)
    rep = {
        metric: followup_report.paired_family(
            manifest, runs, timeout, "ablation-bc-rep", metric, manifest["replication_contrasts"],
        )
        for metric in ("par2", "capped")
    }
    prim = {
        metric: followup_report.paired_family(
            manifest, runs, timeout, "ablation-bc-primary", metric, manifest["primary_contrasts"],
        )
        for metric in ("par2", "capped")
    }
    path_res = {
        ev: followup_report.path_family(manifest, runs, manifest["path_contrasts"], ev)
        for ev in manifest["path_events"]
    }
    sec = {
        "par2": followup_report.paired_family(
            manifest, runs, timeout, "ablation-bc-sub", "par2",
            manifest["secondary_contrasts"], manifest["interaction_contrasts"],
        ),
    }
    _verify_v2_report(
        "ablation-bc", manifest, runs, timeout, path / "report.md",
        replication=rep, primary=prim, path_results=path_res, secondary=sec,
    )
    seeds = manifest["seeds"]
    return dict(
        meta=dict(
            plan=manifest["plan"],
            seeds=seeds,
            timeout_seconds=manifest["timeout_seconds"],
            workers=manifest["workers"],
            solver_version=manifest["solver_version"],
            git_revision=manifest["git_revision"],
            mapping_sha256=manifest["mapping_sha256"],
            c_driver_sha256=manifest["c_driver_sha256"],
            aliases=manifest.get("aliases", {}),
            environment=_validate_environment("ablation-bc", manifest["environment"]),
        ),
        variant_order=list(ABLATION_BC_ORDER),
        variants={
            name: _ablation_variant_summary(manifest, name, [runs[name, s] for s in seeds], timeout)
            for name in ABLATION_BC_ORDER
        },
        replication_gate_passed=followup_report.replication_passed(rep["par2"]),
        families=dict(
            replication={
                m: _serialize_paired_family(items, manifest["replication_contrasts"])
                for m, items in rep.items()
            },
            primary={
                m: _serialize_paired_family(items, manifest["primary_contrasts"])
                for m, items in prim.items()
            },
            path={
                ev: [
                    _serialize_path_item(item, before=b, after=a, event=ev)
                    for item, (_, b, a) in zip(items, manifest["path_contrasts"])
                ]
                for ev, items in path_res.items()
            },
            secondary=dict(
                par2=_serialize_paired_family(sec["par2"], manifest["secondary_contrasts"]),
            ),
        ),
    )


def _compute_ablation_ac_job(v2_root_str):
    path = Path(v2_root_str) / "ablation-ac"
    manifest, runs, timeout = followup_report.read_batch(path / "manifest.json", path / "runs.csv")
    _validate_v2_followup_archive("ablation-ac", manifest, runs)
    rep_path = {
        ev: followup_report.path_family(manifest, runs, manifest["replication_contrasts"], ev)
        for ev in manifest["path_events"]
    }
    prim = {
        metric: followup_report.paired_family(
            manifest, runs, timeout, "ablation-ac-eff", metric, manifest["primary_contrasts"],
        )
        for metric in ("par2", "capped")
    }
    path_res = {
        ev: followup_report.path_family(manifest, runs, manifest["path_contrasts"], ev)
        for ev in manifest["path_events"]
    }
    _verify_v2_report(
        "ablation-ac", manifest, runs, timeout, path / "report.md",
        replication_path=rep_path, primary=prim, path_results=path_res,
    )
    seeds = manifest["seeds"]
    return dict(
        meta=dict(
            plan=manifest["plan"],
            seeds=seeds,
            timeout_seconds=manifest["timeout_seconds"],
            workers=manifest["workers"],
            solver_version=manifest["solver_version"],
            git_revision=manifest["git_revision"],
            mapping_sha256=manifest["mapping_sha256"],
            c_driver_sha256=manifest["c_driver_sha256"],
            aliases=manifest.get("aliases", {}),
            environment=_validate_environment("ablation-ac", manifest["environment"]),
        ),
        variant_order=list(ABLATION_AC_ORDER),
        variants={
            name: _ablation_variant_summary(manifest, name, [runs[name, s] for s in seeds], timeout)
            for name in ABLATION_AC_ORDER
        },
        w5_rules={
            name: prepare_rules(name, [runs[name, s] for s in seeds])
            for name in manifest["rule_variants"]
        },
        families=dict(
            replication_path={
                ev: [
                    _serialize_path_item(item, before=b, after=a, event=ev)
                    for item, (_, b, a) in zip(items, manifest["replication_contrasts"])
                ]
                for ev, items in rep_path.items()
            },
            primary_eff={
                m: _serialize_paired_family(items, manifest["primary_contrasts"])
                for m, items in prim.items()
            },
            path={
                ev: [
                    _serialize_path_item(item, before=b, after=a, event=ev)
                    for item, (_, b, a) in zip(items, manifest["path_contrasts"])
                ]
                for ev, items in path_res.items()
            },
        ),
    )


def _prepare_pilot_comparison(v2_root, pilot_dir):
    cad_dir = v2_root / "cadical-pilot"
    cm, cr, ct = cadical.read_cadical(cad_dir / "manifest.json", cad_dir / "runs.csv")
    _validate_cadical_archive("cadical-pilot", cm, cr, "pilot", range(1, 6), 60)
    _check_report("cadical-pilot", cadical.batch_report(cm, cr, ct), cad_dir / "report.md")

    km, kr, kt = cadical.read_kissat_formal(pilot_dir)
    if km["phase"] != "pilot" or km["seeds"] != list(range(1, 6)) or kt != 60:
        raise ValueError("pilot: unexpected Kissat pilot design")

    seeds = cm["seeds"]
    seed_rows = []
    for name in CADICAL_ORDER:
        for s in seeds:
            r = cr[name, s]
            seed_rows.append(dict(
                variant=name,
                mask=cadical.VARIANT_TO_MASK.get(name),
                seed=s,
                status=r["status"],
                success=r["success"],
                seconds=r["seconds"],
                conflicts=int(r["conflicts"]) if r["conflicts"] else None,
                decisions=int(r["decisions"]) if r["decisions"] else None,
                propagations=int(r["propagations"]) if r["propagations"] else None,
                witness_sha256=cadical.witness_sha(r) or None,
            ))

    return dict(
        cadical_meta=dict(
            phase=cm["phase"],
            solver_name=cm["solver_name"],
            solver_version=cm["solver_version"],
            solver_commit=cm["solver_commit"],
            solver_options=cm["solver_options"],
            seeds=seeds,
            timeout_seconds=cm["timeout_seconds"],
            workers=cm["workers"],
            git_revision=cm["git_revision"],
            environment=_validate_environment("cadical-pilot", cm["environment"]),
        ),
        kissat_meta=dict(
            phase=km["phase"],
            solver_version=km["solver_version"],
            seeds=km["seeds"],
            timeout_seconds=km["timeout_seconds"],
            workers=km["workers"],
            environment=_validate_environment("kissat-pilot", km["environment"]),
        ),
        cadical={
            name: _cadical_variant_summary(name, [cr[name, s] for s in seeds], ct, include_behavior=False)
            for name in CADICAL_ORDER
        },
        kissat={
            cadical.MASK_TO_VARIANT[mask]: _kissat_formal_variant_summary(
                mask, [kr[mask, s] for s in km["seeds"]], kt, include_behavior=False,
            )
            for mask in CONFIGS
        },
        deterministic_variants=cadical.deterministic_variants(cm, cr),
        seed_diagnostics=seed_rows,
    )


def _prepare_propagation(v2_root):
    folder = v2_root / "level0-propagation"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    results = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    if manifest.get("phase") != "level0":
        raise ValueError("level0-propagation: invalid manifest phase")
    for field in ("mapping_sha256", "base_body_sha256", "probe_patch_sha256", "probe_sha256", "kissat_sha256"):
        if not SHA256.fullmatch(manifest[field]):
            raise ValueError(f"level0-propagation: invalid {field}")
    if any(not SHA256.fullmatch(digest) for digest in manifest["cnf_sha256"].values()):
        raise ValueError("level0-propagation: invalid cnf_sha256")
    verdicts = level0.gate_verdicts(results)
    if len(verdicts) != 4 or not all(verdicts.values()):
        raise ValueError(f"level0-propagation: tool gates failed: {verdicts}")
    _check_report("level0-propagation", level0.report(manifest, results), folder / "report.md")

    variants = list(manifest["variants"])
    gates_raw = results["gates"]
    stage1_probe_rows = [
        dict(
            variant=v,
            python_fixed=results["stage1_probe"][v]["python_fixed"],
            probe_fixed=results["stage1_probe"][v]["probe_fixed"],
            agree=results["stage1_probe"][v]["agree"],
            targets_agree=results["stage1_probe"][v]["targets_agree"],
            no_search=results["stage1_probe"][v]["no_search"],
        )
        for v in variants
    ]
    drift_rows = []
    for key, rec in gates_raw["drift"].items():
        variant, seed_str = key.rsplit("/", 1)
        drift_rows.append(dict(
            key=key,
            variant=variant,
            seed=int(seed_str),
            status=rec["status"],
            same_status=rec["same_status"],
            same_model=rec["same_model"],
            differing_counters_count=len(rec["differing_counters"]),
            conflicts=rec["conflicts"],
        ))
    drat_rows = [
        dict(
            seed=int(seed_str),
            status=rec["status"],
            drat_units=rec["drat_units"],
            probe_fixed=rec["probe_fixed"],
            surplus=rec["surplus"],
            sweep_units=rec["sweep_units"],
            drat_subset=rec["drat_subset"],
            passed=rec["passed"],
        )
        for seed_str, rec in sorted(gates_raw["drat"].items(), key=lambda kv: int(kv[0]))
    ]

    stage1_out = {}
    for v in variants:
        rec = results["stage1"][v]
        chain = rec["chain"]
        stage1_out[v] = dict(
            nclauses=manifest["nclauses"][v],
            input_units=rec["input_units"],
            fixed_variables=rec["fixed_variables"],
            conflict=rec["conflict"],
            core_targets={t: rec["targets"][t] for t in CORE_TARGETS},
            other_targets={t: rec["targets"][t] for t in OTHER_TARGETS},
            chain_all_zero=all(
                entry["m1_fixed"] == 0 and entry["m2_fixed"] == 0 and entry["both_fixed_equal"] == 0
                for entry in chain.values()
            ),
            chain_words=list(chain.keys()),
        )

    def pack_stage2_entry(entry):
        return dict(
            no_search=entry["no_search"],
            status=entry["status"],
            counters=entry["counters"],
            core_states={t: entry["states"][t] for t in CORE_TARGETS},
            other_states={t: entry["states"][t] for t in OTHER_TARGETS},
        )

    stage2_default = {v: pack_stage2_entry(results["stage2"]["default"][v]) for v in variants}
    stage2_configs = {
        v: {
            cfg: pack_stage2_entry(results["stage2"]["configurations"][v][cfg])
            for cfg in manifest["stage2_configurations"]
        }
        for v in results["stage2"]["configurations"]
    }

    stage3_seeds = list(manifest["stage3_seeds"])
    stage3_variants = list(results["stage3"].keys())
    stage3_by_variant = {}
    for v in stage3_variants:
        rows_by_seed = results["stage3"][v]
        statuses = Counter(rows_by_seed[str(s)]["status"] for s in stage3_seeds)
        runs_list = []
        for s in stage3_seeds:
            rec = rows_by_seed[str(s)]
            runs_list.append(dict(
                seed=s,
                status=rec["status"],
                total_conflicts=rec["counters"]["conflicts"],
                decisions=rec["counters"]["decisions"],
                propagations=rec["counters"]["propagations"],
                first={t: rec["first"][t] for t in CORE_TARGETS},
                final={t: rec["final"][t] for t in CORE_TARGETS},
            ))
        summary_by_target = {}
        for t in CORE_TARGETS:
            firsts = [r["first"][t] for r in runs_list if r["first"][t] is not None]
            conflicts = sorted(f["conflicts"] for f in firsts)
            phases = Counter(f["phase"] for f in firsts)
            finals = Counter(level0._state(r["final"][t]) for r in runs_list)
            summary_by_target[t] = dict(
                fixed_count=len(firsts),
                total_seeds=len(runs_list),
                phases=dict(phases),
                conflicts_min=conflicts[0] if conflicts else None,
                conflicts_median=median(conflicts) if conflicts else None,
                conflicts_max=conflicts[-1] if conflicts else None,
                final_counts=dict(finals),
            )
        # Deduplicate M1/M2 equivalence-representative co-fixings per target pair (e8[31], e9[31]).
        distinct_pairs = {}
        for step_key, pair in (("e8[31]", ("M1.e8[31]", "M2.e8[31]")), ("e9[31]", ("M1.e9[31]", "M2.e9[31]"))):
            pair_events = []
            for r in runs_list:
                e1, e2 = r["first"][pair[0]], r["first"][pair[1]]
                if e1 is None and e2 is None:
                    pair_events.append(dict(
                        seed=r["seed"],
                        fixed=False,
                        shared_repr=r["final"][pair[1]]["direct"] == "eliminated_via_repr",
                        repr_var=r["final"][pair[1]]["repr"],
                        total_conflicts=r["total_conflicts"],
                        status=r["status"],
                        event=None,
                    ))
                else:
                    ev = e1 or e2
                    same_via = bool(e1 and e2 and e1["via"] == e2["via"] and e1["conflicts"] == e2["conflicts"])
                    pair_events.append(dict(
                        seed=r["seed"],
                        fixed=True,
                        shared_repr=same_via or r["final"][pair[1]]["direct"] == "eliminated_via_repr",
                        repr_var=r["final"][pair[1]]["repr"],
                        total_conflicts=r["total_conflicts"],
                        status=r["status"],
                        event=dict(
                            value=ev["value"],
                            via=ev["via"],
                            phase=ev["phase"],
                            conflicts=ev["conflicts"],
                            decisions=ev["decisions"],
                            propagations=ev["propagations"],
                        ),
                    ))
            fixed_ev = [e["event"] for e in pair_events if e["fixed"]]
            confs = sorted(e["conflicts"] for e in fixed_ev)
            distinct_pairs[step_key] = dict(
                targets=list(pair),
                fixed_seeds=len(fixed_ev),
                total_seeds=len(runs_list),
                phases=dict(Counter(e["phase"] for e in fixed_ev)),
                conflicts_min=confs[0] if confs else None,
                conflicts_median=median(confs) if confs else None,
                conflicts_max=confs[-1] if confs else None,
                per_seed=pair_events,
            )
        stage3_by_variant[v] = dict(
            statuses=dict(statuses),
            summary_by_target=summary_by_target,
            distinct_pairs=distinct_pairs,
            runs=runs_list,
        )

    return dict(
        scope="round2",
        study="propagation",
        meta=dict(
            source=manifest["source"],
            variants=variants,
            core_targets=list(CORE_TARGETS),
            other_targets=list(OTHER_TARGETS),
            target_vars=manifest["targets"],
            nvars=manifest["nvars"],
            nclauses=manifest["nclauses"],
            mapping_sha256=manifest["mapping_sha256"],
            base_body_sha256=manifest["base_body_sha256"],
            kissat_commit=manifest["kissat_commit"],
            probe_patch_sha256=manifest["probe_patch_sha256"],
            probe_sha256=manifest["probe_sha256"],
            kissat_sha256=manifest["kissat_sha256"],
            stage1_options=manifest["stage1_options"],
            stage2_options=manifest["stage2_options"],
            stage2_configurations=list(manifest["stage2_configurations"].keys()),
            stage3_seeds=stage3_seeds,
            timeout_seconds=manifest["timeout_seconds"],
            platform=manifest["platform"],
        ),
        gates=dict(
            all_passed=all(verdicts.values()),
            verdicts=verdicts,
            original=gates_raw["original_before"],
            stage1_agreement=dict(
                variants_checked=len(stage1_probe_rows),
                all_agree=verdicts["stage1_python_equals_probe"],
                per_variant=stage1_probe_rows,
            ),
            drift=dict(
                runs_checked=len(drift_rows),
                all_match=verdicts["zero_drift"],
                variants=stage3_variants,
                seeds=list(manifest["drift_seeds"]),
                rows=drift_rows,
            ),
            drat=dict(
                variant=manifest["drat"]["variant"],
                seeds=list(manifest["drat"]["seeds"]),
                all_passed=verdicts["drat_subset"],
                rows=drat_rows,
            ),
        ),
        stage1=stage1_out,
        stage2=dict(
            default=stage2_default,
            config_variants=list(stage2_configs.keys()),
            config_order=list(manifest["stage2_configurations"].keys()),
            configurations=stage2_configs,
        ),
        stage3=dict(
            variants=stage3_variants,
            seeds=stage3_seeds,
            by_variant=stage3_by_variant,
        ),
    )


def prepare_round2(v2_root: Path, formal_dir: Path, pilot_dir: Path, *, parallel=True) -> dict[str, dict]:
    """Validate all Follow-up Round 2 archives (P1-P3) and return their JSON payloads."""
    # Validate lightweight archives first so broken inputs fail fast before heavy resampling.
    propagation = _prepare_propagation(v2_root)
    pilot_data = _prepare_pilot_comparison(v2_root, pilot_dir)

    if parallel:
        with ProcessPoolExecutor(max_workers=4) as pool:
            f_cad = pool.submit(_compute_cadical_formal_job, str(v2_root))
            f_cross = pool.submit(_compute_cross_solver_job, str(v2_root), str(formal_dir))
            f_bc = pool.submit(_compute_ablation_bc_job, str(v2_root))
            f_ac = pool.submit(_compute_ablation_ac_job, str(v2_root))
            cad_formal = f_cad.result()
            cross_data = f_cross.result()
            ablation_bc = f_bc.result()
            ablation_ac = f_ac.result()
    else:
        cad_formal = _compute_cadical_formal_job(str(v2_root))
        cross_data = _compute_cross_solver_job(str(v2_root), str(formal_dir))
        ablation_bc = _compute_ablation_bc_job(str(v2_root))
        ablation_ac = _compute_ablation_ac_job(str(v2_root))

    cross_solver = dict(
        scope="round2",
        study="cross-solver",
        variant_order_8=list(CANONICAL_8),
        variant_order_9=list(CADICAL_ORDER),
        meta=dict(
            cadical_formal=cad_formal["meta"],
            cadical_pilot=pilot_data["cadical_meta"],
            kissat_formal=cross_data["kissat_formal_meta"],
            kissat_pilot=pilot_data["kissat_meta"],
            kissat_bridge=cross_data["kissat_bridge_meta"],
        ),
        formal=dict(
            cadical=cad_formal["variants"],
            kissat=cross_data["kissat_formal_variants"],
            kissat_bridge=cross_data["kissat_bridge_variants"],
            w5_rule_a=cad_formal["w5_rule_a"],
            deterministic_variants=cad_formal["deterministic_variants"],
            deterministic_contrast_impact=cad_formal["deterministic_contrast_impact"],
            families=dict(
                p1_a=cad_formal["families"]["p1_a"],
                p1_a_prime=cad_formal["families"]["p1_a_prime"],
                kissat_factorial_ref=cross_data["kissat_factorial_ref"],
                p1_b_cadical=cad_formal["families"]["p1_b"],
                p1_b_kissat_bridge=cross_data["p1_b_kissat_bridge"],
                p1_c=cad_formal["families"]["p1_c"],
                p1_d=cross_data["p1_d"],
                exploratory_edges=cad_formal["families"]["exploratory_edges"],
            ),
        ),
        pilot=dict(
            cadical=pilot_data["cadical"],
            kissat=pilot_data["kissat"],
            deterministic_variants=pilot_data["deterministic_variants"],
            seed_diagnostics=pilot_data["seed_diagnostics"],
        ),
    )

    ablation = dict(
        scope="round2",
        study="ablation",
        ablation_bc=ablation_bc,
        ablation_ac=ablation_ac,
    )

    index = dict(
        scope="round2",
        cross_solver=dict(
            cadical_formal_runs=sum(v["n"] for v in cad_formal["variants"].values()),
            cadical_formal_successes=sum(v["successes"] for v in cad_formal["variants"].values()),
            cadical_pilot_runs=sum(v["n"] for v in pilot_data["cadical"].values()),
            kissat_bridge_runs=sum(v["n"] for v in cross_data["kissat_bridge_variants"].values()),
            kissat_formal_runs=sum(v["n"] for v in cross_data["kissat_formal_variants"].values()),
            solver_version=cad_formal["meta"]["solver_version"],
            timeout_seconds=cad_formal["meta"]["timeout_seconds"],
            seeds=cad_formal["meta"]["seeds"],
            deterministic_variants=cad_formal["deterministic_variants"],
        ),
        ablation=dict(
            total_runs=(
                sum(v["n"] for v in ablation_bc["variants"].values())
                + sum(v["n"] for v in ablation_ac["variants"].values())
            ),
            total_successes=(
                sum(v["successes"] for v in ablation_bc["variants"].values())
                + sum(v["successes"] for v in ablation_ac["variants"].values())
            ),
            seeds=ablation_bc["meta"]["seeds"],
            timeout_seconds=ablation_bc["meta"]["timeout_seconds"],
            bc=dict(
                variants_count=len(ablation_bc["variant_order"]),
                runs=sum(v["n"] for v in ablation_bc["variants"].values()),
                successes=sum(v["successes"] for v in ablation_bc["variants"].values()),
                replication_gate_passed=ablation_bc["replication_gate_passed"],
            ),
            ac=dict(
                variants_count=len(ablation_ac["variant_order"]),
                runs=sum(v["n"] for v in ablation_ac["variants"].values()),
                successes=sum(v["successes"] for v in ablation_ac["variants"].values()),
            ),
        ),
        propagation=dict(
            variants_count=len(propagation["meta"]["variants"]),
            stages=3,
            gates_passed=sum(propagation["gates"]["verdicts"].values()),
            gates_total=len(propagation["gates"]["verdicts"]),
            stage3_variants_count=len(propagation["stage3"]["variants"]),
            stage3_seeds_count=len(propagation["stage3"]["seeds"]),
            stage3_runs=len(propagation["stage3"]["variants"]) * len(propagation["stage3"]["seeds"]),
        ),
    )

    return {
        "round2/index": index,
        "round2/cross_solver": cross_solver,
        "round2/ablation": ablation,
        "round2/propagation": propagation,
    }
