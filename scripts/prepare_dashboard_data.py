"""Generate static dashboard data from the published experiment batches."""

from collections import Counter, defaultdict
from contextlib import redirect_stdout
import csv
from difflib import unified_diff
from io import StringIO
from itertools import combinations
import json
from math import fsum
from pathlib import Path
import random
from statistics import mean, median, quantiles
import subprocess

from scripts import summarize_experiment as report
from scripts.prepare_followup_data import prepare_followups
from scripts.prepare_followup_v2_data import prepare_round2
from scripts.run_experiment import atomic_write, verify_collision_pair

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "build/cnf_trace_driver"
OUTPUT = ROOT / "dashboard/public/data"
BOOTSTRAP_SEED = 256
RESAMPLES = 5000

# Table 2 subset in count_group_c_message order, bit 0 is the LSB.
CONDITIONS = [
    (4, "b3 = c3", [31]), (4, "f3 = g3", [31]),
    (4, "~W4 = Sigma0(a3)", [9, 18, 29]), (4, "~W4 = Sigma1(e3)", [6, 20, 25]),
    (5, "~a4 = c4", [31]), (5, "e4 = 1", [31]), (5, "e3 = f3", [9, 18, 29]),
    (5, "~W5 = Sigma1(e4)", [3, 4, 7, 12, 16, 18, 23, 25, 30]),
    (6, "a5 = b5", [31]), (7, "e6 = 1", [9, 18, 29, 31]),
    (8, "~W8 = (Sigma1(e7) + h7) mod 2^32", [6, 9, 18]),
    (9, "e8 = 1", [31]), (10, "e9 = 1", [31]),
]


def driver(option, block=b""):
    return subprocess.check_output([DRIVER, option], input=block, timeout=10).decode().splitlines()


def matrix(function):
    return [[function(i, j) for j in range(9)] for i in range(18)]


def weights(path):
    return matrix(lambda i, j: bin(int(path[i][j], 16)).count("1"))


def collision(messages, reference, mask="000", archive=None, row=None):
    blocks = [bytes.fromhex(m) for m in messages]
    verdict = verify_collision_pair(DRIVER, mask, *blocks)
    traces, checks = [], []
    for index, block in enumerate(blocks, 1):
        lines = driver("--dashboard", block)
        schedule = lines[0].split()
        traces.append([[schedule[i], *lines[i + 2].split()] for i in range(18)])
        bits = lines[21]
        if (len(bits) != 32 or set(bits) - set("01")
                or bits.count("1") != verdict[f"group_c_m{index}_satisfied"]
                or lines[19] != verdict["m1_working"] or lines[20] != verdict["m1_output"]):
            raise ValueError("C trace and pair verification disagree")
        checks.append(bits)

    def difference(i, j):
        return f"{int(traces[0][i][j], 16) ^ int(traces[1][i][j], 16):08x}"

    path = matrix(difference)
    matches = matrix(lambda i, j: path[i][j] == reference[i][j])
    count = sum(map(sum, matches))
    if count != verdict["table1_words"]:
        raise ValueError("Table 1 count differs from C verification")
    if archive is not None:
        for field, key in (("working_state", "m1_working"), ("compression_output", "m1_output")):
            if archive[field] != verdict[key]:
                raise ValueError(f"archive mismatch for {field}")
        for key in ("working_equal", "output_equal", "group_a_match", "group_b_match",
                    "table1_match", "group_c_match", "table1_words", "group_c_satisfied"):
            value = verdict[key]
            expected = ("yes" if value else "no") if isinstance(value, bool) else str(value)
            if row[key] != expected:
                raise ValueError(f"{mask}/{row['seed']} {key} differs from C verification")
    return dict(messages=[[m[i:i+8].lower() for i in range(0, 128, 8)] for m in messages],
                working_state=verdict["m1_working"].split(), compression_output=verdict["m1_output"].split(),
                xor=path, hw=weights(path), matches=matches, table1_words=count,
                conformity=count / 162, group_c=checks, group_c_satisfied=verdict["group_c_satisfied"])


def literature():
    path = [line.split() for line in driver("--table1")]
    messages = driver("--pairs")
    pairs = {table: collision(messages[i:i+2], path) for table, i in [(3, 0), (4, 2)]}
    if any(pair["table1_words"] != 162 for pair in pairs.values()):
        raise ValueError("literature reference mismatch")
    return dict(source="Sanadhya & Sarkar (2008), Tables 1–4", columns=list("Wabcdefgh"),
                xor=path, hw=weights(path), pairs=pairs,
                group_c_source="Table 2 p.7, selected subset only. See docs/validation/table2_auxiliary_conditions.md",
                group_c=[dict(step=step, equation=eq, bit=bit)
                         for step, eq, indices in CONDITIONS for bit in indices])


def bootstrap(n):
    rng = random.Random(BOOTSTRAP_SEED)
    return [rng.choices(range(n), k=n) for _ in range(RESAMPLES)]


def estimate(values, draws, higher):
    n = len(values)
    samples = [fsum(values[i] for i in draw) / n for draw in draws]
    cuts = quantiles(samples, n=40, method="inclusive")
    counts = Counter("tied" if v == 0 else "improved" if (v > 0) == higher else "worsened"
                     for v in values)
    return dict(mean=mean(values), ci95=[cuts[0], cuts[-1]], differences=values,
                counts={k: counts[k] for k in ("improved", "worsened", "tied")},
                rates={k: counts[k] / n for k in ("improved", "worsened", "tied")})


def comparisons(runs, seeds, timeout):
    # Every contrast is linear in the seed mean. Use identical draws for every column.
    draws = bootstrap(len(seeds))

    def contrast(rows):
        success, par2 = zip(*rows)
        return dict(success_pp=estimate(success, draws, True), par2_seconds=estimate(par2, draws, False))

    effects = defaultdict(list)
    for seed in seeds:
        for name, success, cost in report.factorial_effects(runs, [seed], timeout):
            effects[name].append((success, cost))
    pairs = {}
    for a, b in combinations(report.CONFIGS, 2):
        changed = [x for x, u, v in zip("ABC", a, b) if u != v]
        rows = [(runs[a, s], runs[b, s]) for s in seeds]
        pairs[a + "-" + b] = dict(
            simple_factor=changed[0] if len(changed) == 1 else None,
            **contrast([(100 * (y.success(timeout) - x.success(timeout)),
                         y.par2(timeout) - x.par2(timeout)) for x, y in rows]))
    return dict(seeds=seeds, pairs=pairs, factorial={k: contrast(v) for k, v in effects.items()},
                bootstrap=dict(seed=BOOTSTRAP_SEED, resamples=RESAMPLES,
                               method="Paired seed percentile 95%, inclusive linear interpolation",
                               scope="Post-hoc exploratory, seed variation on one instance per configuration"))


def solver(group):
    result = {}
    for field in report.STAT_FIELDS:
        values = [getattr(r, field) for r in group if getattr(r, field) is not None]
        result[field] = dict(n=len(values), median=median(values) if values else None)
        if field == "max_rss_bytes":
            result[field]["peak_mib"] = max(values) / 2**20 if values else None
    return result


def summary(group, timeout):
    ok = [r for r in group if r.success(timeout)]
    n, k = len(group), len(ok)
    matches = sum(r.table1_match for r in ok)
    times = sorted(r.seconds for r in ok)
    counts = Counter(r.status for r in group)
    return dict(n=n, successes=k, statuses={s: counts[s] for s in report.STATUSES},
                late_sat=counts["SAT"] - k, timeout_rate=counts["TIMEOUT"] / n,
                collision_success_rate=k / n, reference_path_recovery_rate=matches / n,
                conditional_path_conformity=matches / k if k else None, table1_matches=matches,
                output_equal_rate=sum(r.output_equal for r in ok) / k if k else None,
                group_c_rate=sum(r.group_c_match for r in ok) / k if k else None,
                mean_group_c_bits=mean(r.group_c_satisfied for r in ok) if k else None,
                par2_seconds=mean(r.par2(timeout) for r in group), success_seconds=times,
                median_seconds=median(times) if times else None,
                cumulative=[[t, i / n] for i, t in enumerate(times, 1) if i == k or times[i] != t],
                solver_all=solver(group),
                solver_by_status={s: solver([r for r in group if r.status == s])
                                  for s in report.STATUSES})


def aggregate(records, runs):
    n = len(records)
    unique = {tuple(sorted(tuple(m) for m in r["messages"])) for r in records.values()}
    patterns = defaultdict(list)
    for seed, record in records.items():
        patterns[tuple(row[0] for row in record["xor"])].append(seed)

    def pattern(words, seeds):
        return dict(delta_w=words, seeds=seeds, count=len(seeds), frequency=len(seeds) / n,
                    seconds=[runs[s].seconds for s in seeds],
                    solver={f: [getattr(runs[s], f) for s in seeds] for f in report.STAT_FIELDS})

    def cells(field, i, j):
        return [r[field][i][j] for r in records.values()]

    return dict(scope="post-hoc exploratory", n=n, unique_pairs=len(unique),
                duplicate_rate=1 - len(unique) / n if n else None, pattern_count=len(patterns),
                patterns=sorted([pattern(w, s) for w, s in patterns.items()], key=lambda p: -p["count"]),
                match_rate=matrix(lambda i, j: sum(cells("matches", i, j)) / n if n else None),
                hw_counts=matrix(lambda i, j: Counter(cells("hw", i, j))),
                table1_counts=Counter(r["table1_words"] for r in records.values()))


def public_run(row, run, timeout):
    # Only publish known CSV fields. Never pass through diagnostics or log paths.
    fields = ("phase config status verified working_equal output_equal group_a_match group_b_match "
              "table1_match group_c_match started_at finished_at cnf_sha256 mapping_sha256 attempt")
    data = {f: row[f] or None for f in fields.split()}
    for f in ("seed schedule_order table1_words group_c_satisfied conflicts decisions propagations "
              "max_rss_bytes workers nvars nclauses").split():
        data[f] = int(row[f]) if row[f] else None
    for f in ("solver_seconds", "decode_seconds", "verify_seconds"):
        data[f] = float(row[f]) if row[f] else None
    return dict(data, success=run.success(timeout), par2_seconds=run.par2(timeout),
                censored=run.status == "TIMEOUT", error_present=bool(row["error"]))


def load_phase(phase):
    folder = ROOT / "docs/experiments" / phase
    manifest = report.read_manifest(folder / "manifest.json")
    runs = report.read_runs(folder / "runs.csv", manifest)
    expected = (folder / "report.md").read_text()
    with redirect_stdout(StringIO()) as stream:
        report.report(manifest, runs)
    if stream.getvalue() != expected:
        raise ValueError("".join(unified_diff(expected.splitlines(True), stream.getvalue().splitlines(True),
                                              fromfile=f"{phase}/report.md", tofile="recomputed")))
    seeds, timeout = manifest["seeds"], manifest["timeout_seconds"]
    design = (list(range(101, 201)), 300) if phase == "formal" else (list(range(1, 6)), 60)
    if (manifest["phase"] != phase or (seeds, timeout) != design
            or tuple(manifest["configs"]) != report.CONFIGS):
        raise ValueError(f"unexpected {phase} design")
    with (folder / "runs.csv").open(newline="") as stream:
        rows = {(r["config"], int(r["seed"])): r for r in csv.DictReader(stream)}
    for (mask, seed), row in rows.items():
        if (row["phase"] != phase or int(row["workers"]) != manifest["workers"]
                or int(row["nvars"]) != manifest["nvars"]
                or int(row["nclauses"]) != manifest["nclauses"][mask]):
            raise ValueError(f"metadata mismatch at {phase}/{mask}/{seed}")
    archives = {}
    for line in (folder / "collisions.jsonl").read_text().splitlines():
        item = json.loads(line)
        key = item["config"], item["seed"]
        if (key in archives or key not in rows or item["phase"] != phase
                or item["attempt"] != rows[key]["attempt"]):
            raise ValueError(f"invalid archive key {phase}/{key}")
        archives[key] = item
    if archives.keys() != {key for key, r in runs.items() if r.success(timeout)}:
        raise ValueError(f"{phase} archive differs from verified on-time runs")
    return manifest, runs, rows, archives


def prepare(phase, inputs, reference):
    manifest, runs, rows, archives = inputs
    seeds, timeout = manifest["seeds"], manifest["timeout_seconds"]
    meta = {k: manifest[k] for k in ("phase", "seeds", "timeout_seconds", "workers", "solver_version")}
    meta["environment"] = {k: manifest["environment"][k] for k in
                           ("cpu", "os", "memory_limit_bytes", "memory_limit_enforced")}
    configs = {}
    files = {}
    for mask in report.CONFIGS:
        group = {s: runs[mask, s] for s in seeds}
        configs[mask] = summary(list(group.values()), timeout)
        files[f"{mask}/runs"] = [public_run(rows[mask, s], group[s], timeout) for s in seeds]
        records = {}
        for s in seeds:
            if (mask, s) in archives:
                item = archives[mask, s]
                records[s] = collision([item["m1_hex"], item["m2_hex"]], reference,
                                       mask, item, rows[mask, s])
        files[f"{mask}/collisions"] = records
        files[f"{mask}/aggregate"] = aggregate(records, group)
    files["summary"] = dict(meta, configs=configs)
    files["comparisons"] = comparisons(runs, seeds, timeout)
    return files


def main():
    inputs = {phase: load_phase(phase) for phase in ("pilot", "formal")}
    reference = literature()
    files = {"reference_path": reference}
    for phase, batch in inputs.items():
        result = prepare(phase, batch, reference["xor"])
        files.update({f"{phase}/{name}": data for name, data in result.items()})
        print(f"{phase}: {len(batch[1])} runs, {len(batch[3])} verified collisions")
    files.update(prepare_followups(ROOT / "docs/experiments/followups"))
    files.update(prepare_round2(
        ROOT / "docs/experiments/followups-v2",
        ROOT / "docs/experiments/formal",
        ROOT / "docs/experiments/pilot",
    ))
    for name, data in files.items():
        path = OUTPUT / (name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(path, lambda stream: json.dump(data, stream, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
