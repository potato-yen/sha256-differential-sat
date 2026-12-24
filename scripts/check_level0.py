"""Level-0 propagation check of Follow-up Round 2, project P3.

See docs/followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md. For each studied
18-step variant this records whether the four core target literals M1/M2
e8[31] and e9[31], and the other Group C unit-condition literals, are fixed at
decision level 0:

- Stage 1, pure BCP (method M-A): an independent two-watched-literal Python
  BCP fixpoint, cross-checked against the probe run with
  --preprocess=0 --lucky=0 --decisions=0;
- Stage 2, initial preprocessing with no decision (method M-C): the read-only
  Kissat 4.0.4 probe (scripts/patches/kissat-4.0.4-level0-probe.patch, built
  by make build-kissat-probe) with --lucky=0 --decisions=0, on every variant
  and in six sub-switch and effort configurations;
- Stage 3, a full default search: the first level-0 fixing of each target or
  its representative, with phase and counters, on 20 seeds.

Gates for the tool, as opposed to observations: the original Kissat tree and
binary are unchanged; the probe matches the original run for run (status,
model and every integer statistics counter); and the units in DRAT proofs from
the unmodified Kissat are a subset of the probe's level-0 events. A gate that
ran and did not pass is named in report.md and makes this command exit 1, so a
failure cannot be skipped silently by a script that only checks the status.

Probe states: fixed_true, fixed_false, unfixed, eliminated_via_repr (with
the representative's resolved state) and eliminated_bve (not decidable, never
guessed). The outcomes for the real variants are observations, not
acceptance criteria: tool correctness rests on synthetic CNFs with known
answers (tests/test_level0.py). Never refute a target by adding its negation
and checking UNSAT; that is failed-literal probing, a stronger inference than
passive level-0 derivation. Probe run times are diagnostics, never
performance measurements.

Usage: python3 -m scripts.check_level0 OUTPUT_DIR [--stages 1 2 3] [--variants ...]
"""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
from statistics import median
import subprocess
import sys
import tempfile
from time import monotonic

from encoder.controls import ORIGINAL_GROUPS
from scripts.followup import verify_variant_batch, write_variant_batch

SOURCE = "docs/followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md"
MESSAGES = ("M1", "M2")
# The nine studied variants of plan §2.3 (scripts/followup.py is read-only for P3).
P3_VARIANTS = ("none", "B+Cs9+Cs10", "B", "B+Cs9", "B+Cs10", "B+W9+W10", "A+B", "B+Cs4+Cs5+Cs6+Cs7+Cs8", "B+C")
# Words of the Proposition 2 chain whose M1/M2 bits are reported as diagnostics.
CHAIN_WORDS = (0, 1, 2, 9, 10, 12, 13, 14, 15, 16, 17)


def read_dimacs(path):
    """Return (nvars, clauses) of a DIMACS CNF; comment lines are skipped."""
    nvars = nclauses = None
    clauses, current = [], []
    with open(path, encoding="ascii") as stream:
        for line in stream:
            if line.startswith("c"):
                continue
            if line.startswith("p"):
                _, fmt, nvars, nclauses = line.split()
                if fmt != "cnf":
                    raise ValueError(f"{path}: not a CNF")
                nvars, nclauses = int(nvars), int(nclauses)
                continue
            for token in line.split():
                literal = int(token)
                if literal == 0:
                    clauses.append(current)
                    current = []
                else:
                    current.append(literal)
    if nvars is None or current or len(clauses) != nclauses:
        raise ValueError(f"{path}: malformed DIMACS")
    return nvars, clauses


def bcp_fixpoint(nvars, clauses):
    """Unit propagation to fixpoint from the input unit clauses.

    Returns {"assignment": {var: bool}, "conflict": bool, "input_units": int,
    "propagations": int}. On conflict the assignment is the partial one at the
    point of conflict, and the formula is unsatisfiable.
    """
    value = [None] * (nvars + 1)
    watches = {}
    trail, conflict, input_units = [], False, 0

    def assign(literal):
        var = abs(literal)
        if value[var] is None:
            value[var] = literal > 0
            trail.append(literal)
            return True
        return value[var] == (literal > 0)

    clause_list = []
    for clause in clauses:
        clause = list(dict.fromkeys(clause))
        if any(-literal in clause for literal in clause):
            continue  # tautology
        if any(not 0 < abs(literal) <= nvars for literal in clause):
            raise ValueError("literal out of range")
        if not clause:
            conflict = True
        elif len(clause) == 1:
            input_units += 1
            conflict |= not assign(clause[0])
        else:
            index = len(clause_list)
            clause_list.append(clause)
            for literal in clause[:2]:
                watches.setdefault(literal, []).append(index)

    def false(literal):
        current = value[abs(literal)]
        return current is not None and current != (literal > 0)

    head = 0
    while not conflict and head < len(trail):
        falsified = -trail[head]
        head += 1
        pending = watches.get(falsified, [])
        kept = []
        for position, index in enumerate(pending):
            clause = clause_list[index]
            if clause[0] == falsified:
                clause[0], clause[1] = clause[1], clause[0]
            other = clause[0]
            if value[abs(other)] == (other > 0):
                kept.append(index)
                continue
            for k in range(2, len(clause)):
                if not false(clause[k]):
                    clause[1], clause[k] = clause[k], clause[1]
                    watches.setdefault(clause[1], []).append(index)
                    break
            else:
                kept.append(index)
                if not assign(other):
                    conflict = True
                    kept.extend(pending[position + 1:])
                    break
        watches[falsified] = kept
    assignment = {abs(lit): lit > 0 for lit in trail}
    return {"assignment": assignment, "conflict": conflict, "input_units": input_units,
            "propagations": head}


def literal_state(assignment, literal):
    """fixed_true, fixed_false or unfixed for a signed literal under a level-0 assignment."""
    var = abs(literal)
    if var not in assignment:
        return "unfixed"
    return "fixed_true" if assignment[var] == (literal > 0) else "fixed_false"


def target_literals(mapping):
    """Positive literals of every Group C unit condition, per message, in condition order.

    The four core targets (e8[31] and e9[31] of M1 and M2) come first. All
    literals are looked up in mapping.json, never hard-coded.
    """
    units = [(group["word"], bit) for group in ORIGINAL_GROUPS if group["kind"] == "unit"
             for bit in group["bits"]]
    if any(group["value"] != 1 for group in ORIGINAL_GROUPS if group["kind"] == "unit"):
        raise ValueError("expected every Group C unit condition to require 1")
    core = [(word, bit) for word, bit in units if word[1] in (8, 9)]
    rest = [item for item in units if item not in core]
    targets = {}
    for (kind, step, register), bit in core + rest:
        if kind != "after_step":
            raise ValueError(f"unexpected unit condition word {kind!r}")
        for message in MESSAGES:
            targets[f"{message}.{register}{step}[{bit}]"] = mapping["messages"][message][kind][step][register][bit]
    return targets


CORE_TARGETS = ("M1.e8[31]", "M2.e8[31]", "M1.e9[31]", "M2.e9[31]")


def chain_summary(mapping, assignment):
    """Per chain word: bits fixed in M1, in M2, and fixed equal in both."""
    out = {}
    m1, m2 = (mapping["messages"][m]["W"] for m in MESSAGES)
    for t in CHAIN_WORDS:
        s1 = [literal_state(assignment, v) for v in m1[t]]
        s2 = [literal_state(assignment, v) for v in m2[t]]
        out[f"W{t}"] = dict(
            m1_fixed=sum(s != "unfixed" for s in s1), m2_fixed=sum(s != "unfixed" for s in s2),
            both_fixed_equal=sum(a != "unfixed" and a == b for a, b in zip(s1, s2)),
        )
    return out


def stage1(cnf_dir, variants, mapping):
    targets = target_literals(mapping)
    results = {}
    for name in variants:
        start = monotonic()
        nvars, clauses = read_dimacs(cnf_dir / f"{name}.cnf")
        fixpoint = bcp_fixpoint(nvars, clauses)
        assignment = fixpoint["assignment"]
        results[name] = dict(
            conflict=fixpoint["conflict"],
            input_units=fixpoint["input_units"],
            fixed_variables=len(assignment),
            propagations=fixpoint["propagations"],
            targets={label: literal_state(assignment, lit) for label, lit in targets.items()},
            chain=chain_summary(mapping, assignment),
            seconds=round(monotonic() - start, 3),  # diagnostic only, not a performance measurement
        )
    return results


def stage1_report(manifest, results):
    lines = [
        "## Stage 1: pure BCP",
        "Python BCP fixpoint over each variant CNF.",
        "### Core targets", "",
        "| Variant | Clauses | Input units | Fixed variables | Conflict | " + " | ".join(CORE_TARGETS) + " |",
        "|---|---:|---:|---:|---|" + "---|" * len(CORE_TARGETS),
    ]
    for name, row in results.items():
        lines.append(f"| `{name}` | {manifest['nclauses'][name]} | {row['input_units']} | {row['fixed_variables']} "
                     f"| {'yes' if row['conflict'] else 'no'} | "
                     + " | ".join(row["targets"][t] for t in CORE_TARGETS) + " |")
    others = [t for t in next(iter(results.values()))["targets"] if t not in CORE_TARGETS]
    lines += ["", "### Other Group C unit-condition literals", "",
              "| Variant | " + " | ".join(others) + " |", "|---|" + "---|" * len(others)]
    for name, row in results.items():
        lines.append(f"| `{name}` | " + " | ".join(row["targets"][t] for t in others) + " |")
    lines += ["", "### Proposition 2 chain words (bits fixed M1 / M2 / both equal, of 32)", "",
              "| Variant | " + " | ".join(f"W{t}" for t in CHAIN_WORDS) + " |",
              "|---|" + "---:|" * len(CHAIN_WORDS)]
    for name, row in results.items():
        lines.append(f"| `{name}` | " + " | ".join(
            f"{c['m1_fixed']} / {c['m2_fixed']} / {c['both_fixed_equal']}" for c in row["chain"].values()) + " |")
    states = Counter(s for row in results.values() for s in row["targets"].values())
    lines += ["", f"Target states over all variants: {dict(sorted(states.items()))}. Stage 1 cannot see "
              "equivalences, so no literal is reported as eliminated here."]
    return "\n\n".join(lines[:2]) + "\n\n" + "\n".join(lines[2:]) + "\n"




# ---------------------------------------------------------------------------
# Kissat probe (Stages 1-3, method M-C) and the tool gates
# ---------------------------------------------------------------------------

KISSAT = "build/kissat-4.0.4/build/kissat"
KISSAT_PROBE = "build/kissat-4.0.4-probe/build/kissat"
KISSAT_TREE = "build/kissat-4.0.4"
KISSAT_COMMIT = "8af8e56f174b778aef3aa45af9f739b2a5f492c2"
PROBE_PATCH = "scripts/patches/kissat-4.0.4-level0-probe.patch"
TIMEOUT = 300
KILL_GRACE = 2

STAGE1_OPTIONS = ("--preprocess=0", "--lucky=0", "--decisions=0")
# Stage 2 master switch (plan §2.4). probeinit and eliminateinit stay at their defaults.
STAGE2_GATE = ("--lucky=0", "--decisions=0", "--preprocess=1", "--probe=1", "--preprocessprobe=1")
SUBSWITCHES = ("preprocesscongruence", "preprocessbackbone", "preprocessweep", "preprocessfactor")


def _switches(*on, extra=()):
    return tuple(f"--{name}={int(name in on)}" for name in SUBSWITCHES) + extra


STAGE2_CONFIGS = {
    "substitute-only": _switches(),
    "congruence-only": _switches("preprocesscongruence"),
    "backbone-only": _switches("preprocessbackbone"),
    "sweep-only": _switches("preprocessweep"),
    "default": _switches(*SUBSWITCHES),
    "sweepcomplete": _switches(*SUBSWITCHES, extra=("--sweepcomplete=1",)),
}
STAGE2_SWEEP_VARIANTS = ("B", "B+W9+W10", "A+B")
STAGE3_VARIANTS = ("B", "B+W9+W10", "A+B", "B+Cs4+Cs5+Cs6+Cs7+Cs8")
STAGE3_SEEDS = tuple(range(201, 221))
DRIFT_SEEDS = tuple(range(201, 206))
DRAT_VARIANT, DRAT_SEEDS = "B", (201, 202, 203)
STATUS = {"s SATISFIABLE": "SAT", "s UNSATISFIABLE": "UNSAT", "s UNKNOWN": "UNKNOWN"}
COUNTER = re.compile(r"^c ([a-z_]+):\s+(\d+)\b", re.M)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_statistics(stdout):
    """Integer counters of 'c name: value' lines. Hyphenated time and memory lines are skipped."""
    return {name: int(value) for name, value in COUNTER.findall(stdout)}


def run_kissat(binary, cnf, options=(), *, lits=(), seed=None, timeout=TIMEOUT, probe=True, proof=None):
    """Run Kissat once; with probe=True also read the level-0 event log."""
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        log = Path(tmp) / "level0.jsonl"
        env.pop("KISSAT_LEVEL0_LOG", None)
        if probe:
            env["KISSAT_LEVEL0_LOG"] = str(log)
            env["KISSAT_LEVEL0_LITS"] = " ".join(map(str, lits))
        command = [str(binary), *options, "--statistics"]
        if seed is not None:
            command.append(f"--seed={seed}")
        command.append(str(cnf))
        if proof is not None:
            command.append(str(proof))
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        timed_out = False
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.send_signal(signal.SIGTERM)
            try:
                stdout, stderr = process.communicate(timeout=KILL_GRACE)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
        if process.returncode not in (0, 10, 20) and not timed_out:
            raise RuntimeError(f"{command}: exit {process.returncode}: {stderr.strip()[:200]}")
        status = next((STATUS[line] for line in stdout.splitlines() if line in STATUS), "TIMEOUT" if timed_out else None)
        events = []
        if probe and log.exists():
            events = [json.loads(line) for line in log.read_text().splitlines()]
    snapshot = next((e for e in events if e["event"] == "snapshot"), None)
    return dict(status=status, timed_out=timed_out, stats=parse_statistics(stdout),
                model=[line for line in stdout.splitlines() if line.startswith("v ")],
                events=[e for e in events if e["event"] != "snapshot"], snapshot=snapshot)


def snapshot_states(run, targets):
    """{label: {direct, repr, resolved}} from the probe snapshot, keyed like targets."""
    by_lit = {item["elit"]: item for item in (run["snapshot"] or {}).get("lits", [])}
    return {label: {k: by_lit[lit][k] for k in ("direct", "repr", "resolved")} if lit in by_lit else None
            for label, lit in targets.items()}


def first_fixing(events, literal):
    """First level-0 fixing of a literal or of any representative it was substituted by.

    Substitution events map eliminated external literals to signed
    representatives; the first fixed event on any literal of that chain, with
    its value translated back to the target, is returned (None if never fixed).
    """
    representative = {}
    for event in events:
        if event["event"] == "substituted":
            representative[abs(event["elit"])] = event["repr"] if event["elit"] > 0 else -event["repr"]
    chain, current = {}, literal
    while abs(current) not in chain:
        chain[abs(current)] = 1 if current > 0 else -1
        step = representative.get(abs(current))
        if step is None:
            break
        current = step if current > 0 else -step
    for event in events:
        if event["event"] == "fixed" and abs(event["elit"]) in chain:
            sign = chain[abs(event["elit"])] * (1 if event["elit"] > 0 else -1)
            return dict(value="fixed_true" if sign > 0 else "fixed_false", via=event["elit"],
                        **{k: event[k] for k in ("phase", "conflicts", "decisions", "propagations")})
    return None


STAGE2_COUNTERS = ("units", "substituted", "congruent", "sweep_units", "eliminated", "conflicts", "decisions")


def stage2_entry(run, targets):
    stats = run["stats"]
    return dict(status=run["status"], states=snapshot_states(run, targets),
                counters={k: stats.get(k) for k in STAGE2_COUNTERS},
                no_search=stats.get("decisions") == 0 and stats.get("conflicts") == 0)


def stage1_probe(probe, cnf_dir, variants, mapping, python):
    """Probe with STAGE1_OPTIONS must fix exactly the literals the Python BCP fixes."""
    targets = target_literals(mapping)
    out = {}
    for name in variants:
        run = run_kissat(probe, cnf_dir / f"{name}.cnf", STAGE1_OPTIONS, lits=targets.values())
        fixed = {e["elit"] for e in run["events"] if e["event"] == "fixed"}
        nvars, clauses = read_dimacs(cnf_dir / f"{name}.cnf")
        assignment = bcp_fixpoint(nvars, clauses)["assignment"]
        expected = {v if b else -v for v, b in assignment.items()}
        out[name] = dict(probe_fixed=len(fixed), python_fixed=len(expected), agree=fixed == expected,
                         no_search=run["stats"].get("decisions") == 0,
                         states={k: v["resolved"] for k, v in snapshot_states(run, targets).items()})
        if python is not None:
            out[name]["targets_agree"] = out[name]["states"] == python[name]["targets"]
    return out


def stage2(probe, cnf_dir, variants, mapping):
    targets = target_literals(mapping)
    default = {name: stage2_entry(run_kissat(probe, cnf_dir / f"{name}.cnf", STAGE2_GATE, lits=targets.values()),
                                  targets) for name in variants}
    sweep = {}
    for name in (v for v in STAGE2_SWEEP_VARIANTS if v in variants):
        sweep[name] = {config: stage2_entry(run_kissat(probe, cnf_dir / f"{name}.cnf", STAGE2_GATE + options,
                                                       lits=targets.values()), targets)
                       for config, options in STAGE2_CONFIGS.items()}
    return dict(default=default, configurations=sweep)


def stage3(probe, cnf_dir, variants, mapping, seeds):
    targets = target_literals(mapping)
    out = {}
    for name in (v for v in STAGE3_VARIANTS if v in variants):
        rows = {}
        for seed in seeds:
            run = run_kissat(probe, cnf_dir / f"{name}.cnf", lits=targets.values(), seed=seed)
            rows[seed] = dict(
                status=run["status"],
                counters={k: run["stats"].get(k) for k in ("conflicts", "decisions", "propagations")},
                first=({label: first_fixing(run["events"], targets[label]) for label in CORE_TARGETS}),
                final=snapshot_states(run, {label: targets[label] for label in CORE_TARGETS}),
            )
        out[name] = rows
    return out


def drift_gate(original, probe, cnf_dir, variants, mapping, seeds):
    """The probe must reproduce the original run for run: status, model and every integer counter."""
    targets = target_literals(mapping)
    out = {}
    for name in (v for v in STAGE3_VARIANTS if v in variants):
        for seed in seeds:
            a = run_kissat(original, cnf_dir / f"{name}.cnf", seed=seed, probe=False)
            b = run_kissat(probe, cnf_dir / f"{name}.cnf", seed=seed, lits=targets.values())
            differing = sorted(k for k in set(a["stats"]) | set(b["stats"]) if a["stats"].get(k) != b["stats"].get(k))
            out[f"{name}/{seed}"] = dict(status=a["status"], same_status=a["status"] == b["status"],
                                         same_model=a["model"] == b["model"], differing_counters=differing,
                                         conflicts=a["stats"].get("conflicts"))
    return out


def proof_units(path):
    units = set()
    with open(path, encoding="ascii") as stream:
        for line in stream:
            parts = line.split()
            if len(parts) == 2 and parts[1] == "0" and parts[0] != "d":
                units.add(int(parts[0]))
    return units


def drat_check(original, probe, cnf_dir, mapping, seeds):
    """Units in the unmodified Kissat's DRAT proof must all be probe level-0 events.

    The probe may see more: input units and the sweep.c kissat_assign_unit
    path do not write proof lines, so the surplus must not exceed the input
    units plus sweep_units.
    """
    targets = target_literals(mapping)
    cnf = cnf_dir / f"{DRAT_VARIANT}.cnf"
    _, clauses = read_dimacs(cnf)
    inputs = {c[0] for c in clauses if len(c) == 1}
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for seed in seeds:
            proof = Path(tmp) / f"{seed}.drat"
            original_run = run_kissat(original, cnf, ("--no-binary",), seed=seed, probe=False, proof=proof)
            run = run_kissat(probe, cnf, seed=seed, lits=targets.values())
            fixed = {e["elit"] for e in run["events"] if e["event"] == "fixed"}
            drat = proof_units(proof)
            surplus = fixed - drat - inputs
            out[seed] = dict(status=original_run["status"], drat_units=len(drat), probe_fixed=len(fixed),
                             drat_subset=drat <= fixed, missing=sorted(drat - fixed)[:10], surplus=len(surplus),
                             sweep_units=run["stats"].get("sweep_units", 0),
                             passed=drat <= fixed and len(surplus) <= run["stats"].get("sweep_units", 0))
    return out


def original_integrity():
    status = subprocess.run(["git", "-C", KISSAT_TREE, "status", "--porcelain"], capture_output=True, text=True,
                            check=True).stdout
    head = subprocess.run(["git", "-C", KISSAT_TREE, "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    return dict(commit=head, clean=status == "", binary_sha256=sha256_file(KISSAT))


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _state(entry):
    if entry is None:
        return "—"
    if entry["direct"] == "eliminated_via_repr":
        return f"repr {entry['repr']} → {entry['resolved']}"
    return entry["direct"]


def gate_verdicts(results):
    """Every tool gate that ran, as name -> passed.

    These are the gates of the tool itself, so a failure makes the whole run
    worthless and main() exits non-zero on it. The stage outcomes for the real
    variants are observations and are never gated here.
    """
    gates = results.get("gates", {})
    verdicts = {}
    if "original_before" in gates and "original_after" in gates:
        before, after = gates["original_before"], gates["original_after"]
        verdicts["original_unchanged"] = before == after and before["clean"]
    if "stage1" in results and "stage1_probe" in results:
        verdicts["stage1_python_equals_probe"] = all(
            r["agree"] and r.get("targets_agree", True) and r["no_search"]
            for r in results["stage1_probe"].values())
    if "drift" in gates:
        verdicts["zero_drift"] = all(r["same_status"] and r["same_model"] and not r["differing_counters"]
                                     for r in gates["drift"].values())
    if "drat" in gates:
        verdicts["drat_subset"] = all(r["passed"] for r in gates["drat"].values())
    return verdicts


def probe_report(results, manifest):
    lines = []
    gates = results.get("gates", {})
    verdicts = gate_verdicts(results)
    if verdicts:
        lines += ["## Tool gates", ""]
        if "original_unchanged" in verdicts:
            integrity = gates["original_before"]
            lines.append(f"- Original Kissat unchanged: {'yes' if verdicts['original_unchanged'] else 'NO'} "
                         f"(commit {integrity['commit'][:7]}, binary {integrity['binary_sha256'][:12]}…).")
        if "stage1_python_equals_probe" in verdicts:
            lines.append(f"- Stage 1 Python BCP = probe `{' '.join(STAGE1_OPTIONS)}` on every variant: "
                         f"{'yes' if verdicts['stage1_python_equals_probe'] else 'NO'}.")
        if "zero_drift" in verdicts:
            drift, ok = gates["drift"], verdicts["zero_drift"]
            lines.append(f"- Same-host zero drift, probe vs original, {len(drift)} runs: {'yes' if ok else 'NO'}"
                         + ("" if ok else f" ({[k for k, r in drift.items() if r['differing_counters'] or not r['same_model']]})")
                         + ".")
        if "drat_subset" in verdicts:
            drat = gates["drat"]
            lines.append(f"- DRAT units ⊆ probe level-0 events (`{DRAT_VARIANT}`, seeds {', '.join(map(str, drat))}): "
                         f"{'yes' if verdicts['drat_subset'] else 'NO'} "
                         f"(proof units / probe events / surplus: "
                         + "; ".join(f"{r['drat_units']} / {r['probe_fixed']} / {r['surplus']}" for r in drat.values()) + ").")
        failed = sorted(name for name, passed in verdicts.items() if not passed)
        lines.append(f"- **Gates failed: {', '.join(failed)}. Read nothing below as evidence.**" if failed
                     else f"- All {len(verdicts)} gates that ran passed.")
    if "stage2" in results:
        stage = results["stage2"]
        lines += ["", "## Stage 2: initial preprocessing, no decision", "",
                  f"Options `{' '.join(STAGE2_GATE)}` (all four preprocessing sub-switches at their defaults).", "",
                  "| Variant | No search | units | substituted | congruent | sweep_units | " + " | ".join(CORE_TARGETS) + " |",
                  "|---|---|---:|---:|---:|---:|" + "---|" * len(CORE_TARGETS)]
        for name, row in stage["default"].items():
            c = row["counters"]
            lines.append(f"| `{name}` | {'yes' if row['no_search'] else 'NO'} | {c['units']} | {c['substituted']} "
                         f"| {c['congruent']} | {c['sweep_units']} | "
                         + " | ".join(_state(row["states"][t]) for t in CORE_TARGETS) + " |")
        if stage["configurations"]:
            lines += ["", "### Sub-switch and effort sensitivity", "",
                      "| Variant | Configuration | units | substituted | congruent | sweep_units | "
                      + " | ".join(CORE_TARGETS) + " |",
                      "|---|---|---:|---:|---:|---:|" + "---|" * len(CORE_TARGETS)]
            for name, configs in stage["configurations"].items():
                for config, row in configs.items():
                    c = row["counters"]
                    lines.append(f"| `{name}` | {config}{'' if row['no_search'] else ' (search!)'} | {c['units']} "
                                 f"| {c['substituted']} | {c['congruent']} | {c['sweep_units']} | "
                                 + " | ".join(_state(row["states"][t]) for t in CORE_TARGETS) + " |")
    if "stage3" in results:
        lines += ["", "## Stage 3: default search", "",
                  "First level-0 fixing of each core target (or its representative) per seed. Probe counters are "
                  "diagnostics only.", "",
                  "| Variant | Seeds | Status | Target | Fixed at level 0 | Phase of first fixing | "
                  "Conflicts at first fixing (min / median / max) | Final state (counts) |",
                  "|---|---:|---|---|---:|---|---:|---|"]
        for name, rows in results["stage3"].items():
            statuses = Counter(r["status"] for r in rows.values())
            for target in CORE_TARGETS:
                firsts = [r["first"][target] for r in rows.values() if r["first"][target]]
                conflicts = sorted(f["conflicts"] for f in firsts)
                spread = "—" if not conflicts else f"{conflicts[0]} / {median(conflicts):g} / {conflicts[-1]}"
                phases = Counter(f["phase"] for f in firsts)
                finals = Counter(_state(r["final"][target]) for r in rows.values())
                lines.append(f"| `{name}` | {len(rows)} | {dict(statuses)} | {target} | {len(firsts)}/{len(rows)} "
                             f"| {dict(phases) or '—'} | {spread} | {dict(finals)} |")
    return "\n".join(lines) + "\n"


def report(manifest, results):
    head = [
        "# Level-0 propagation check (P3)",
        f"Source: {manifest['source']}. Mapping {manifest['mapping_sha256'][:12]}…, {manifest['nvars']} variables. "
        "Every target state below is an observation; tool correctness rests on tests/test_level0.py and the gates.",
    ]
    text = "\n\n".join(head) + "\n\n"
    if {"gates", "stage1_probe", "stage2", "stage3"} & set(results):
        text += probe_report(results, manifest) + "\n"
    if "stage1" in results:
        text += stage1_report(manifest, results["stage1"])
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="new directory for cnf/, manifest.json, results.json and report.md")
    parser.add_argument("--variants", nargs="+", default=list(P3_VARIANTS))
    parser.add_argument("--stages", nargs="+", type=int, choices=(1, 2, 3), default=[1])
    parser.add_argument("--seeds", nargs="+", type=int, default=list(STAGE3_SEEDS), help="Stage 3 seeds")
    parser.add_argument("--kissat", default=KISSAT, help="original Kissat 4.0.4 (drift gate and DRAT)")
    parser.add_argument("--kissat-probe", default=KISSAT_PROBE)
    parser.add_argument("--skip-gates", action="store_true", help="skip the drift and DRAT gates (development only)")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"{args.output} exists; choose a new directory")
    uses_probe = bool(set(args.stages) & {2, 3})
    cnf_dir = args.output / "cnf"
    write_variant_batch(cnf_dir, args.variants)
    mapping, mapping_sha, base_sha, cnf_hashes, nclauses = verify_variant_batch(cnf_dir, args.variants)
    results = {}
    if uses_probe:
        results["gates"] = dict(original_before=original_integrity())
    if 1 in args.stages:
        results["stage1"] = stage1(cnf_dir, args.variants, mapping)
        if uses_probe or Path(args.kissat_probe).exists():
            results["stage1_probe"] = stage1_probe(args.kissat_probe, cnf_dir, args.variants, mapping, results["stage1"])
    if 2 in args.stages:
        results["stage2"] = stage2(args.kissat_probe, cnf_dir, args.variants, mapping)
    if 3 in args.stages:
        results["stage3"] = stage3(args.kissat_probe, cnf_dir, args.variants, mapping, args.seeds)
    if uses_probe and not args.skip_gates:
        results["gates"]["drift"] = drift_gate(args.kissat, args.kissat_probe, cnf_dir, args.variants, mapping,
                                               DRIFT_SEEDS)
        if DRAT_VARIANT in args.variants:
            results["gates"]["drat"] = drat_check(args.kissat, args.kissat_probe, cnf_dir, mapping, DRAT_SEEDS)
    if uses_probe:
        results["gates"]["original_after"] = original_integrity()
    manifest = dict(
        phase="level0", stages=sorted(args.stages), source=SOURCE, variants=args.variants,
        targets=target_literals(mapping), mapping_sha256=mapping_sha, base_body_sha256=base_sha,
        cnf_sha256=cnf_hashes, nvars=mapping["nvars"], nclauses=nclauses, python_version=platform.python_version(),
    )
    if uses_probe or "stage1_probe" in results:
        manifest.update(
            kissat_commit=KISSAT_COMMIT, probe_patch_sha256=sha256_file(PROBE_PATCH),
            probe_sha256=sha256_file(args.kissat_probe), kissat_sha256=sha256_file(args.kissat),
            stage1_options=list(STAGE1_OPTIONS), stage2_options=list(STAGE2_GATE),
            stage2_configurations={k: list(v) for k, v in STAGE2_CONFIGS.items()},
            stage3_seeds=args.seeds, timeout_seconds=TIMEOUT, drift_seeds=list(DRIFT_SEEDS),
            drat=dict(variant=DRAT_VARIANT, seeds=list(DRAT_SEEDS),
                      ran="drat" in results.get("gates", {})), platform=platform.platform(),
        )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    text = report(manifest, results)
    (args.output / "report.md").write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    failed = sorted(name for name, passed in gate_verdicts(results).items() if not passed)
    if failed:
        print(f"level-0 tool gates failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
