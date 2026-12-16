"""Validate the archived follow-up batches and prepare their public dashboard data."""

from collections import Counter
from pathlib import Path
import re

from scripts.followup import (
    C_BACKGROUNDS, C_STEPS, COLUMNS, DEFAULT_SEEDS, PLANS, STEPS, parse_deviations, path_class,
)
from scripts.summarize_followup import (
    BOOTSTRAP_SEED, RESAMPLES, STATUSES, contrast_statistics, control_rank, deviation_counts,
    read_batch, report, rule_statistics, variant_statistics,
)

COMMON_FIELDS = ("seeds", "timeout_seconds", "workers", "solver_version", "environment")
BATCH_FIELDS = ("git_revision", "c_driver_sha256", "mapping_sha256")
ENVIRONMENT_FIELDS = {
    "cpu": str, "os": str, "memory_limit_bytes": int, "memory_limit_enforced": bool,
}
PATH_CLASSES = ("full", "e4_only", "other")
GROUP_C_CONDITIONS = 32
SHA256 = re.compile(r"[0-9a-f]{64}")
DELTA_W = re.compile(rf"[0-9a-f]{{8}}(?::[0-9a-f]{{8}}){{{STEPS - 1}}}")
GROUP_C_FLAGS = re.compile(rf"[01]{{{GROUP_C_CONDITIONS}}}")


def group_c_steps():
    """Return the Table 2 step behind each of the 32 approved conditions, in flag order."""
    steps = {k: step for step, indices in C_STEPS.items() for k in indices}
    if sorted(steps) != list(range(GROUP_C_CONDITIONS)):
        raise ValueError("Table 2 step ranges do not cover the 32 approved conditions exactly")
    return [steps[k] for k in range(GROUP_C_CONDITIONS)]


def group_c_satisfaction(wins):
    """Count verified collisions whose two messages both satisfy each condition.

    Conditions are counted individually and per Table 2 step, where a step counts
    only when every condition it lists holds. Both views describe the collisions a
    variant produced without those clauses in its CNF, so they are sample
    observations rather than established logical implications.
    """
    def satisfied(row, k):
        return row["group_c_m1_flags"][k] == "1" and row["group_c_m2_flags"][k] == "1"

    return dict(
        conditions=[sum(satisfied(row, k) for row in wins) for k in range(GROUP_C_CONDITIONS)],
        steps={f"Cs{step}": sum(all(satisfied(row, k) for k in indices) for row in wins)
               for step, indices in C_STEPS.items()},
    )


def validate_archive(plan, manifest, runs):
    design = PLANS[plan]
    if manifest["plan"] != plan or set(manifest["variants"]) != set(design["variants"]):
        raise ValueError(f"{plan}: manifest plan or variant set differs from the design")
    if (manifest["seeds"] != list(DEFAULT_SEEDS) or manifest["timeout_seconds"] != 300
            or manifest["workers"] != 12 or manifest["solver_version"] != "4.0.4"):
        raise ValueError(f"{plan}: manifest run settings differ from the design")
    environment = manifest.get("environment")
    if not isinstance(environment, dict):
        raise ValueError(f"{plan}: manifest has invalid environment")
    for field, expected_type in ENVIRONMENT_FIELDS.items():
        if type(environment.get(field)) is not expected_type:
            raise ValueError(f"{plan}: manifest environment has invalid {field}")
    if environment["memory_limit_bytes"] < 0:
        raise ValueError(f"{plan}: manifest environment has invalid memory_limit_bytes")
    pairs = [tuple(pair) for pair in manifest["contrasts"]]
    if len(pairs) != len(design["contrasts"]) or set(pairs) != set(design["contrasts"]):
        raise ValueError(f"{plan}: manifest contrasts differ from the design")
    if (manifest["rule_variants"] != list(design["rule_variants"])
            or manifest.get("control_groups", {}) != design.get("control_groups", {})):
        raise ValueError(f"{plan}: manifest W5 rule or control groups differ from the design")
    for field in ("base_body_sha256", "c_driver_sha256", "mapping_sha256", "solver_sha256"):
        if not SHA256.fullmatch(manifest[field]):
            raise ValueError(f"{plan}: manifest has invalid {field}")
    if any(not SHA256.fullmatch(digest) for digest in manifest["cnf_sha256"].values()):
        raise ValueError(f"{plan}: manifest has invalid CNF hash")

    jobs = [tuple(job) for job in manifest["planned_jobs"]]
    if len(jobs) != len(runs) or set(jobs) != runs.keys():
        raise ValueError(f"{plan}: manifest job schedule differs from the archived trial keys")
    for order, key in enumerate(jobs, start=1):
        row = runs[key]
        if row["schedule_order"] != str(order):
            raise ValueError(f"{plan} run {key}: schedule_order differs from the manifest")
        if row["conflicts"] and int(row["conflicts"]) < 0:
            raise ValueError(f"{plan} run {key}: invalid conflicts")
        if row["status"] != "SAT":
            continue
        if row["working_equal"] != "yes" or row["output_equal"] != "yes" or row["violated_atoms"]:
            raise ValueError(f"{plan} run {key}: inconsistent independent verification flags")
        for field in ("group_c_m1_flags", "group_c_m2_flags"):
            if not GROUP_C_FLAGS.fullmatch(row[field]):
                raise ValueError(f"{plan} run {key}: invalid {field}")
        if not DELTA_W.fullmatch(row["delta_w"]):
            raise ValueError(f"{plan} run {key}: invalid ΔW length or word")
        cells = parse_deviations(row["deviations"])
        if len(set(cells)) != len(cells) or any(c not in COLUMNS or not 0 <= t < STEPS for c, t in cells):
            raise ValueError(f"{plan} run {key}: invalid deviation cells")
        expected_match = "no" if cells else "yes"
        if (row["table1_match"] != expected_match
                or int(row["table1_words"]) != STEPS * len(COLUMNS) - len(cells)):
            raise ValueError(f"{plan} run {key}: Table 1 verification flags disagree with deviations")


def prepare_variant(rows):
    wins = [row for row in rows if row["success"]]
    paths = [parse_deviations(row["deviations"]) for row in wins]
    classes = Counter(map(path_class, paths))
    return dict(
        variant_statistics(rows),
        path_classes={label: classes[label] for label in PATH_CLASSES},
        deviations={f"{c}{t}": n for (c, t), n in deviation_counts(paths).items()},
        group_c_satisfied=group_c_satisfaction(wins),
        par2_by_seed=[row["par2"] for row in rows],
        # Timed-out runs report counts truncated at the timeout; missing counts stay null.
        conflicts_by_seed=[int(row["conflicts"]) if row["conflicts"] else None for row in rows],
        status_by_seed=[row["status"] for row in rows],
        success_by_seed=[row["success"] for row in rows],
    )


def prepare_rules(name, rows):
    counts, counterexamples = rule_statistics(name, rows)
    classes = []
    for label in PATH_CLASSES:
        classes.append(dict(
            label=label,
            n=sum(n for (cls, _, _), n in counts.items() if cls == label),
            pass8=sum(n for (cls, passed, _), n in counts.items() if cls == label and passed),
            pass9=sum(n for (cls, _, passed), n in counts.items() if cls == label and passed),
        ))
    kinds = Counter(item["kind"] for item in counterexamples)
    return dict(classes=classes, pass_but_deviate=kinds["pass_but_deviates"],
                fail_but_conform=kinds["fail_but_full"],
                unclassified=sum(not row["success"] for row in rows))


def prepare_controls(manifest, variants):
    groups = manifest.get("control_groups", {})
    par2 = {name: variant["par2_seconds"] for name, variant in variants.items()}
    result = []
    for background in C_BACKGROUNDS:
        if background not in groups:
            continue
        c, *controls = groups[background]
        rank, tied = control_rank(par2, c, controls)
        all_timeout = all(variants[n]["statuses"]["TIMEOUT"] == variants[n]["n"]
                          for n in groups[background])
        result.append(dict(background=background, baseline=background, c=c, controls=controls,
                           c_rank=None if all_timeout else rank, tied_count=tied, all_timeout=all_timeout))
    return result


def prepare_followups(root: Path) -> dict[str, dict]:
    """Return all five payloads only after validating each archive and its report."""
    files = {}
    common = None
    summaries = []
    statuses = Counter()
    for plan, design in PLANS.items():
        path = root / plan
        manifest, runs, timeout = read_batch(path / "manifest.json", path / "runs.csv")
        validate_archive(plan, manifest, runs)
        settings = {field: manifest[field] for field in COMMON_FIELDS}
        if common is None:
            common = settings
        elif settings != common:
            raise ValueError(f"{plan}: common manifest fields differ between follow-up archives")
        contrasts = contrast_statistics(manifest, runs)
        if report(manifest, runs, timeout, contrasts=contrasts).encode("utf-8") != (path / "report.md").read_bytes():
            raise ValueError(f"{plan}: regenerated report differs from archived report.md")

        meta = dict(settings, **{field: manifest[field] for field in BATCH_FIELDS})
        environment = settings["environment"]
        meta["environment"] = {field: environment[field] for field in ENVIRONMENT_FIELDS}
        order = list(design["variants"])
        rows = {name: [runs[name, seed] for seed in meta["seeds"]] for name in order}
        variants = {name: prepare_variant(rows[name]) for name in order}
        files[f"followups/{plan}"] = dict(
            scope="followup", plan=plan, meta=meta, variant_order=order, variants=variants,
            contrasts=contrasts, control_groups=prepare_controls(manifest, variants),
            w5_rules={name: prepare_rules(name, rows[name]) for name in manifest["rule_variants"]},
        )
        counts = Counter(row["status"] for row in runs.values())
        statuses.update(counts)
        summaries.append(dict(plan=plan, variants_count=len(variants), runs=len(runs),
                              successes=sum(row["success"] for row in runs.values()),
                              timeouts=counts["TIMEOUT"], contrasts_count=len(contrasts)))

    files["followups/index"] = dict(
        scope="followup",
        common=dict(common, environment=meta["environment"]),
        totals=dict(runs=sum(item["runs"] for item in summaries),
                    successes=sum(item["successes"] for item in summaries),
                    statuses={status: statuses[status] for status in STATUSES},
                    contrasts=sum(item["contrasts_count"] for item in summaries)),
        bootstrap=dict(seed=BOOTSTRAP_SEED, resamples=RESAMPLES, multiple_comparison_corrected=False),
        group_c_steps=group_c_steps(),
        plans=summaries,
    )
    return files
