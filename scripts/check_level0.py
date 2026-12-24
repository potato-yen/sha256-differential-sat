"""Level-0 propagation check of Follow-up Round 2, project P3.

See docs/followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md. This module
implements Stage 1 (pure Boolean unit propagation, method M-A): an
occurrence-list, two-watched-literal BCP fixpoint over the input CNF. It
records, for each studied 18-step variant, whether the four core target
literals M1/M2 e8[31] and e9[31] and the other Group C unit-condition literals
are fixed at decision level 0.

Stage 1 has no equivalence substitution, so every literal is fixed_true,
fixed_false or unfixed. Stages 2 and 3 (the read-only Kissat probe, with the
eliminated_via_repr and eliminated_bve states) are separate work.

The outcomes for the real variants are observations, not acceptance criteria:
the tool is validated on synthetic CNFs with known answers (tests/test_level0.py).
Never refute a target by adding its negation and checking UNSAT; that is
failed-literal probing, a stronger inference than passive level-0 derivation.

Usage: python3 -m scripts.check_level0 OUTPUT_DIR [--variants ...]
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import sys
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


def report(manifest, results):
    lines = [
        "# Level-0 propagation check (P3), Stage 1: pure BCP",
        f"Source: {manifest['source']}. Python BCP fixpoint over each variant CNF "
        f"(mapping {manifest['mapping_sha256'][:12]}…, {manifest['nvars']} variables). "
        "These are observations; tool correctness rests on the synthetic tests in tests/test_level0.py.",
        "## Core targets", "",
        "| Variant | Clauses | Input units | Fixed variables | Conflict | " + " | ".join(CORE_TARGETS) + " |",
        "|---|---:|---:|---:|---|" + "---|" * len(CORE_TARGETS),
    ]
    for name, row in results.items():
        lines.append(f"| `{name}` | {manifest['nclauses'][name]} | {row['input_units']} | {row['fixed_variables']} "
                     f"| {'yes' if row['conflict'] else 'no'} | "
                     + " | ".join(row["targets"][t] for t in CORE_TARGETS) + " |")
    others = [t for t in next(iter(results.values()))["targets"] if t not in CORE_TARGETS]
    lines += ["", "## Other Group C unit-condition literals", "",
              "| Variant | " + " | ".join(others) + " |", "|---|" + "---|" * len(others)]
    for name, row in results.items():
        lines.append(f"| `{name}` | " + " | ".join(row["targets"][t] for t in others) + " |")
    lines += ["", "## Proposition 2 chain words (bits fixed M1 / M2 / both equal, of 32)", "",
              "| Variant | " + " | ".join(f"W{t}" for t in CHAIN_WORDS) + " |",
              "|---|" + "---:|" * len(CHAIN_WORDS)]
    for name, row in results.items():
        lines.append(f"| `{name}` | " + " | ".join(
            f"{c['m1_fixed']} / {c['m2_fixed']} / {c['both_fixed_equal']}" for c in row["chain"].values()) + " |")
    states = Counter(s for row in results.values() for s in row["targets"].values())
    lines += ["", f"Target states over all variants: {dict(sorted(states.items()))}. Stage 1 cannot see "
              "equivalences, so no literal is reported as eliminated here."]
    return "\n\n".join(lines[:2]) + "\n\n" + "\n".join(lines[2:]) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="new directory for cnf/, manifest.json, results.json and report.md")
    parser.add_argument("--variants", nargs="+", default=list(P3_VARIANTS))
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"{args.output} exists; choose a new directory")
    cnf_dir = args.output / "cnf"
    write_variant_batch(cnf_dir, args.variants)
    mapping, mapping_sha, base_sha, cnf_hashes, nclauses = verify_variant_batch(cnf_dir, args.variants)
    results = stage1(cnf_dir, args.variants, mapping)
    manifest = dict(
        phase="level0", stage=1, source=SOURCE, variants=args.variants, targets=target_literals(mapping),
        mapping_sha256=mapping_sha, base_body_sha256=base_sha, cnf_sha256=cnf_hashes, nvars=mapping["nvars"],
        nclauses=nclauses, python_version=platform.python_version(),
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.output / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    text = report(manifest, results)
    (args.output / "report.md").write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
