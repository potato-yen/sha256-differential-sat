"""Exploratory follow-up variants of the A/B/C constraints and their independent checks.

The follow-up experiments of docs/followups/round1/FOLLOWUP_DESIGN.md
select *subsets* of the formal A, B and C clauses. Every variant therefore keeps the
formal base CNF, the formal ``mapping.json`` and the clause order of the formal
groups; only the appended constraint clauses differ. Results are exploratory and
must be reported apart from the eight formal configurations.

Variant grammar: atoms joined by ``+`` (``none`` selects no constraint).

====================  =========================================================
Token                 Selected clauses (Table 1 / Table 2 of Sanadhya & Sarkar)
====================  =========================================================
``A``                 ``ΔW0..ΔW17`` (all of Group A)
``B``                 post-step ``Δa`` and ``Δe`` of steps 0..17 (all of Group B)
``C``                 the 32 approved Table 2 bit conditions on both messages
``Ba`` / ``Be``       only the ``Δa`` / only the ``Δe`` half of Group B
``W<t>``              one message word difference ``ΔW<t>``, t = 0..17
``a<t>`` / ``e<t>``   one post-step register difference, t = 0..17
``Cs<step>``          the Table 2 conditions listed under that step, 4..10
``C<k>``              Table 2 bit condition ``k`` (0..31, C-driver flag order)
``R<j>``              matched random control set ``j`` for C (encoder/controls.py)
``R<j>.<k>``          its condition replacing C condition ``k``
====================  =========================================================
"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from encoder.__main__ import build_mapping, clause_body
from encoder.collision import encode_labelled_collision
from encoder.controls import CONTROLS_PATH, load_control_sets, resolve

STEPS = 18
COLUMNS = "Wabcdefgh"
# Empty only while scripts/make_random_controls.py creates the file for the first time.
CONTROL_SETS = load_control_sets() if CONTROLS_PATH.exists() else []
ATOMS = (
    tuple(f"W{t}" for t in range(STEPS))
    + tuple(f"{r}{t}" for t in range(STEPS) for r in "ae")
    + tuple(f"C{k}" for k in range(32))
    + tuple(f"R{j}.{k}" for j in range(len(CONTROL_SETS)) for k in range(32))
)
# Table 2 step -> indices into the 32 approved conditions (count_group_c_message order).
C_STEPS = {
    4: range(0, 8), 5: range(8, 22), 6: range(22, 23), 7: range(23, 27),
    8: range(27, 30), 9: range(30, 31), 10: range(31, 32),
}
# Step 5 of Table 2: ~W5[i] = Sigma1(e4)[i], bits in the order of conditions 13..21.
W5_BITS = (3, 4, 7, 12, 16, 18, 23, 25, 30)
W5_CONDITION = dict(zip(W5_BITS, range(13, 22)))
# Frozen before the hold-out batch: the eight indices selected post hoc from formal
# configuration 100 (seeds 101-200). Bit 30 is deliberately excluded.
W5_RULE_BITS = (3, 4, 7, 12, 16, 18, 23, 25)
# Register copies of e4 under the update f <- e, g <- f, h <- g (zero-based steps).
E4_COPIES = frozenset({("e", 4), ("f", 5), ("g", 6), ("h", 7)})
FORMAL_SEEDS = range(101, 201)
DEFAULT_SEEDS = tuple(range(201, 301))

C_BACKGROUNDS = ("none", "A", "B", "A+B")
C_SUBSETS = ("Cs4", "Cs5", "Cs6", "Cs7", "Cs8", "Cs9+Cs10", "C")


def _on(background, subset):
    return subset if background == "none" else f"{background}+{subset}"


PLANS = {
    # Note §4, step 1: does the eight-index W5 rule separate full-path from
    # e4-deviating collisions on seeds that played no part in choosing it?
    "w5-holdout": dict(
        variants=("A",),
        contrasts=(),
        rule_variants=("A",),
        disjoint_from=FORMAL_SEEDS,
    ),
    # Note §4, step 2: split B into its a and e halves, and add one ΔW word at a time.
    "b-decomposition": dict(
        variants=("none", "Ba", "Be", "B", "B+W4", "B+W5", "B+W6", "B+W7", "B+W8", "A+B"),
        contrasts=(
            ("none", "Ba"), ("none", "Be"), ("none", "B"), ("Ba", "B"), ("Be", "B"),
            ("B", "B+W4"), ("B", "B+W5"), ("B", "B+W6"), ("B", "B+W7"), ("B", "B+W8"),
            ("B", "A+B"), ("B+W6", "A+B"),
        ),
        rule_variants=("A+B",),
        disjoint_from=(),
    ),
    # Note §4, step 3: does the effect of the same Table 2 step depend on A and B?
    # Backgrounds none, A, B and A+B cover the formal contrasts 000->001,
    # 100->101, 010->011 and 110->111 one Table 2 step at a time.
    "c-context": dict(
        variants=tuple(
            variant
            for background in C_BACKGROUNDS
            for variant in (background, *(_on(background, s) for s in C_SUBSETS))
        ),
        contrasts=tuple(
            (background, _on(background, subset))
            for background in C_BACKGROUNDS for subset in C_SUBSETS
        ),
        rule_variants=("A", *(f"A+{s}" for s in C_SUBSETS if "Cs5" not in s and s != "C")),
        disjoint_from=(),
    ),
}


CONTROLS = tuple(f"R{j}" for j in range(len(CONTROL_SETS)))
PLANS["c-random"] = dict(
    # Is the effect of C specific to the Table 2 conditions, or would any 32
    # witness-compatible conditions of the same form on the same words do the same?
    variants=tuple(
        variant
        for background in C_BACKGROUNDS
        for variant in (background, *(_on(background, x) for x in ("C", *CONTROLS)))
    ),
    contrasts=tuple(
        (background, _on(background, x))
        for background in C_BACKGROUNDS for x in ("C", *CONTROLS)
    ),
    rule_variants=("A", *(f"A+{x}" for x in CONTROLS)),
    disjoint_from=(),
    control_groups={background: [_on(background, x) for x in ("C", *CONTROLS)]
                    for background in C_BACKGROUNDS},
)


# Round 2 (docs/followups/round2/FOLLOWUP_V2_PLAN.md). Kept apart from PLANS, which
# the Round 1 dashboard data and archives enumerate. Pre-specified families are
# lists of (id, before, after); interaction_contrasts are (id, (before, after),
# (before, after)) and test the first change minus the second.
FOLLOWUP_V2_SEEDS = tuple(range(301, 401))
PRIOR_SEEDS = tuple(range(101, 301))  # formal 101-200 and Round 1 201-300
BRIDGE_SEEDS = tuple(range(101, 201))
P2_SOURCE = "docs/followups/round2/FOLLOWUP_P2_ABLATION.md"
P1_SOURCE = "docs/followups/round2/FOLLOWUP_P1_CADICAL.md"
BC_REST = "B+Cs4+Cs5+Cs6+Cs7+Cs8"  # B+C without Cs9 and Cs10
AC_REST = "A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10"  # A+C without Cs5
# Binary path events, each "verified on-time success and ..." over all seeds.
PATH_EVENTS = {
    "table1_full": "full Table 1 conformity",
    "no_e4_slash": "no Δe4 diagonal deviation (Δe4, Δf5, Δg6, Δh7)",
    "w457_zero": "no ΔW4, ΔW5 or ΔW7 deviation",
}


def _v2_plan(**plan):
    families = ("replication_contrasts", "primary_contrasts", "secondary_contrasts", "path_contrasts")
    pairs = []
    for field in families:
        pairs += [(before, after) for _, before, after in plan.get(field, ())]
    for _, *changes in plan.get("interaction_contrasts", ()):
        pairs += changes
    plan["contrasts"] = tuple(dict.fromkeys(pairs))
    plan.setdefault("rule_variants", ())
    return plan


V2_PLANS = {
    # P2-a: is Cs9+Cs10 needed for the B+C speed-up, and what do the other 30 C conditions add?
    "ablation-bc": _v2_plan(
        variants=("B", "B+Cs9+Cs10", "B+C", BC_REST, "B+Cs9", "B+Cs10", f"{BC_REST}+Cs10", f"{BC_REST}+Cs9"),
        aliases={BC_REST: "B+C\\Cs9+Cs10", f"{BC_REST}+Cs10": "B+C\\Cs9", f"{BC_REST}+Cs9": "B+C\\Cs10"},
        replication_contrasts=(("r1", "B", "B+C"), ("r2", "B", "B+Cs9+Cs10")),
        replication_metric="par2",
        replication_gate=True,
        primary_contrasts=(("c1", "B", BC_REST), ("c2", BC_REST, "B+C"), ("c3", "B+Cs9+Cs10", "B+C")),
        path_contrasts=(("p1", "B", BC_REST),),
        path_events=("w457_zero",),
        secondary_contrasts=(("s1", "B", "B+Cs9"), ("s2", "B", "B+Cs10"),
                             ("s3", f"{BC_REST}+Cs10", "B+C"), ("s4", f"{BC_REST}+Cs9", "B+C")),
        interaction_contrasts=(("c2−r2", (BC_REST, "B+C"), ("B", "B+Cs9+Cs10")),),
        disjoint_from=PRIOR_SEEDS,
        default_seeds=FOLLOWUP_V2_SEEDS,
        source=P2_SOURCE,
    ),
    # P2-b: is Cs5 needed for the A+C path convergence (no Δe4 diagonal)?
    "ablation-ac": _v2_plan(
        variants=("A", "A+Cs5", "A+C", AC_REST),
        aliases={AC_REST: "A+C\\Cs5"},
        replication_contrasts=(("r1", "A", "A+C"), ("r2", "A", "A+Cs5")),
        replication_metric="path",
        replication_gate=False,
        primary_family="eff",  # the path families are this batch's main confirmatory focus
        primary_contrasts=(("a1", "A", AC_REST), ("a2", AC_REST, "A+C"), ("a3", "A+Cs5", "A+C")),
        path_contrasts=(("a1", "A", AC_REST), ("a2", AC_REST, "A+C"), ("a3", "A+Cs5", "A+C")),
        path_events=("table1_full", "no_e4_slash"),
        rule_variants=("A", AC_REST),
        disjoint_from=PRIOR_SEEDS,
        default_seeds=FOLLOWUP_V2_SEEDS,
        source=P2_SOURCE,
    ),
    # P1 (decision D2): the Kissat bridge batch on the CaDiCaL formal seeds 101-200.
    # Within one solver B -> B+Cs9+Cs10 is M5 (FOLLOWUP_P1_CADICAL.md Family P1-B);
    # M6 is the cross-solver effect difference, which summarize_cadical.py tests.
    "kissat-bridge": _v2_plan(
        variants=("B", "B+Cs9+Cs10"),
        primary_contrasts=(("m5", "B", "B+Cs9+Cs10"),),
        disjoint_from=(),
        default_seeds=BRIDGE_SEEDS,
        source=P1_SOURCE,
    ),
}
ALL_PLANS = {**PLANS, **V2_PLANS}
V2_FIELDS = ("aliases", "replication_contrasts", "replication_metric", "replication_gate",
             "primary_family", "primary_contrasts", "secondary_contrasts", "interaction_contrasts",
             "path_contrasts", "path_events")


def parse_variant(name):
    """Return the frozenset of atoms selected by a variant name."""
    if not isinstance(name, str) or not name:
        raise ValueError("variant name must be a nonempty string")
    if name == "none":
        return frozenset()
    atoms = set()
    for token in name.split("+"):
        if token == "A":
            selected = [f"W{t}" for t in range(STEPS)]
        elif token == "B":
            selected = [f"{r}{t}" for t in range(STEPS) for r in "ae"]
        elif token == "C":
            selected = [f"C{k}" for k in range(32)]
        elif token in ("Ba", "Be"):
            selected = [f"{token[1]}{t}" for t in range(STEPS)]
        elif (match := re.fullmatch(r"R(\d+)", token)) and int(match[1]) < len(CONTROL_SETS):
            selected = [f"{token}.{k}" for k in range(32)]
        elif (match := re.fullmatch(r"Cs(\d+)", token)) and int(match[1]) in C_STEPS:
            selected = [f"C{k}" for k in C_STEPS[int(match[1])]]
        elif token in ATOMS:
            selected = [token]
        else:
            raise ValueError(f"unknown variant token {token!r} in {name!r}")
        if atoms.intersection(selected):
            raise ValueError(f"variant {name!r} selects an atom twice")
        atoms.update(selected)
    return frozenset(atoms)


def ordered_atoms(atoms):
    return [atom for atom in ATOMS if atom in atoms]


def validate_variants(variants):
    if not variants or len(set(variants)) != len(variants):
        raise ValueError("variants must be a nonempty list of distinct names")
    seen = {}
    for name in variants:
        atoms = parse_variant(name)
        if atoms in seen.values():
            other = next(k for k, v in seen.items() if v == atoms)
            raise ValueError(f"variants {other!r} and {name!r} select the same clauses")
        seen[name] = atoms
    return seen


def cnf_filename(name):
    return f"{name}.cnf"


def variant_bodies(variants):
    """Encode once and return (nvars, mapping bytes, base body, {variant: extra body})."""
    cnf, messages, labelled = encode_labelled_collision()
    base_body = clause_body(cnf.clauses)
    mapping_bytes = build_mapping(cnf, messages, base_body)
    extras = {}
    for name, atoms in validate_variants(variants).items():
        # Keep the formal A, B, C group order and the clause order within each group.
        clauses = [clause for group in labelled for atom, clause in group if atom in atoms]
        extras[name] = (len(clauses), clause_body(clauses))
    return cnf.nvars, len(cnf.clauses), mapping_bytes, base_body, extras


def render_variant(name, nvars, base_count, mapping_sha, base_body, extra):
    count, body = extra
    header = (
        f"c variant {name}\n"
        f"c atoms {' '.join(ordered_atoms(parse_variant(name))) or '-'}\n"
        f"c mapping_sha256 {mapping_sha}\n"
        f"p cnf {nvars} {base_count + count}\n"
    )
    return header.encode("ascii") + base_body + body


def write_variant_batch(output, variants):
    """Create a new directory holding mapping.json and one CNF per variant."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output path already exists: {output}")
    nvars, base_count, mapping_bytes, base_body, extras = variant_bodies(variants)
    mapping_sha = sha256(mapping_bytes).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".cnf-", dir=output.parent) as scratch:
        batch = Path(scratch) / "batch"
        batch.mkdir()
        (batch / "mapping.json").write_bytes(mapping_bytes)
        for name, extra in extras.items():
            (batch / cnf_filename(name)).write_bytes(
                render_variant(name, nvars, base_count, mapping_sha, base_body, extra))
        output.mkdir()
        batch.rename(output)


def verify_variant_batch(cnf_dir, variants):
    """Check every variant CNF byte for byte against a fresh encoding."""
    nvars, base_count, mapping_bytes, base_body, extras = variant_bodies(variants)
    if (cnf_dir / "mapping.json").read_bytes() != mapping_bytes:
        raise ValueError("mapping.json differs from the formal encoder output")
    mapping_sha = sha256(mapping_bytes).hexdigest()
    hashes, nclauses = {}, {}
    for name, extra in extras.items():
        raw = (cnf_dir / cnf_filename(name)).read_bytes()
        if raw != render_variant(name, nvars, base_count, mapping_sha, base_body, extra):
            raise ValueError(f"{cnf_filename(name)} differs from the expected variant clauses")
        hashes[name] = sha256(raw).hexdigest()
        nclauses[name] = base_count + extra[0]
    return json.loads(mapping_bytes), mapping_sha, sha256(base_body).hexdigest(), hashes, nclauses


# ---------------------------------------------------------------------------
# Independent evidence from the C reference implementation
# ---------------------------------------------------------------------------

def _driver(driver, option, block=b""):
    return subprocess.check_output([driver, option], input=block, timeout=10).decode().splitlines()


def table1(driver):
    """Table 1 XOR differences as the C driver hard-codes them: 18 rows x 9 columns."""
    rows = [[int(x, 16) for x in line.split()] for line in _driver(driver, "--table1")]
    if len(rows) != STEPS or any(len(row) != 9 for row in rows):
        raise ValueError("unexpected --table1 output from the C driver")
    return rows


def _rotr(x, n):
    return ((x >> n) | (x << (32 - n))) & 0xFFFFFFFF


def message_values(driver, block):
    """One message's words from the C trace, shaped like a mapping.json message trace.

    W and the post-step registers come from the C reference. Sigma0/Sigma1 of step t
    (of the pre-step a and e) and the step-8 partial sum are evaluated here from
    those C values, matching the observation points of docs/encoding/cnf_encoding_spec.md.
    """
    lines = subprocess.check_output([driver], input=block, timeout=10).decode().splitlines()
    schedule = [int(x, 16) for x in lines[0].split()]
    rows = [dict(zip("abcdefgh", (int(x, 16) for x in lines[i].split()))) for i in range(1, STEPS + 2)]
    initial, states = rows[0], rows[1:]
    before = [initial, *states[:-1]]
    big0 = lambda x: _rotr(x, 2) ^ _rotr(x, 13) ^ _rotr(x, 22)  # noqa: E731
    big1 = lambda x: _rotr(x, 6) ^ _rotr(x, 11) ^ _rotr(x, 25)  # noqa: E731
    return dict(
        W=schedule, after_step=states,
        Sigma0=[big0(s["a"]) for s in before], Sigma1=[big1(s["e"]) for s in before],
        step8_h_plus_sigma1=(before[8]["h"] + big1(before[8]["e"])) & 0xFFFFFFFF,
    )


def condition_holds(values, condition):
    """Evaluate one single-bit condition record (encoder/controls.py) on message values."""
    bit = condition["bit"]
    if condition["kind"] == "unit":
        return (resolve(values, condition["word"]) >> bit) & 1 == condition["value"]
    left = (resolve(values, condition["left"]) >> bit) & 1
    right = (resolve(values, condition["right"]) >> bit) & 1
    return (left != right) == condition["negate"]


def pair_evidence(driver, left, right, reference):
    """Recompute both traces in C and compare every Table 1 cell and C condition."""
    verdict = json.loads(subprocess.check_output([driver, "--verify-pair"], input=left + right, timeout=10))
    traces, flags = [], []
    for index, block in enumerate((left, right), 1):
        lines = _driver(driver, "--dashboard", block)
        schedule = [int(x, 16) for x in lines[0].split()]
        states = [[int(x, 16) for x in lines[t + 2].split()] for t in range(STEPS)]
        traces.append([[schedule[t], *states[t]] for t in range(STEPS)])
        bits = lines[21]
        if (len(bits) != 32 or set(bits) - set("01")
                or bits.count("1") != verdict[f"group_c_m{index}_satisfied"]):
            raise ValueError("C trace flags disagree with the pair verification")
        flags.append(bits)
    xor = [[traces[0][t][j] ^ traces[1][t][j] for j in range(9)] for t in range(STEPS)]
    deviations = [(COLUMNS[j], t) for t in range(STEPS) for j in range(9) if xor[t][j] != reference[t][j]]
    if 162 - len(deviations) != verdict["table1_words"]:
        raise ValueError("Table 1 count differs from the C pair verification")
    values = [message_values(driver, block) for block in (left, right)]
    for v, trace in zip(values, traces):
        if [v["W"][t] for t in range(STEPS)] != [row[0] for row in trace]:
            raise ValueError("C trace calls disagree")
    return dict(verdict=verdict, xor=xor, deviations=deviations, flags=flags, values=values)


def violated_atoms(evidence, atoms):
    """Atoms of a variant that the C-recomputed pair does not satisfy."""
    bad = set(evidence["deviations"])
    column = {"W": "W", "a": "a", "e": "e"}
    violated = []
    for atom in ordered_atoms(atoms):
        if atom[0] == "C":
            k = int(atom[1:])
            if not all(flags[k] == "1" for flags in evidence["flags"]):
                violated.append(atom)
        elif atom[0] == "R":
            j, k = map(int, atom[1:].split("."))
            if not all(condition_holds(v, CONTROL_SETS[j][k]) for v in evidence["values"]):
                violated.append(atom)
        elif (column[atom[0]], int(atom[1:])) in bad:
            violated.append(atom)
    return violated


def path_class(deviations):
    """Classify a collision's Table 1 conformity for the W5 rule check."""
    cells = frozenset(map(tuple, deviations))
    if not cells:
        return "full"
    if cells == E4_COPIES:
        return "e4_only"
    return "other"


def rule_passes(flags, bits=W5_RULE_BITS):
    """Both messages satisfy ~W5[i] = Sigma1(e4)[i] at every listed bit."""
    return all(message[W5_CONDITION[b]] == "1" for message in flags for b in bits)


def format_deviations(deviations):
    return ";".join(f"{c}{t}" for c, t in deviations)


def parse_deviations(text):
    return [(item[0], int(item[1:])) for item in text.split(";") if item]


def w5_table(records):
    """Cross-tabulate path class against the frozen rule for (deviations, flags, label) records."""
    counts = Counter()
    counterexamples = []
    for deviations, flags, label in records:
        cls = path_class(deviations)
        passed8 = rule_passes(flags)
        passed9 = rule_passes(flags, W5_BITS)
        counts[cls, passed8, passed9] += 1
        if (cls == "full") != passed8:
            kind = "fail_but_full" if cls == "full" else "pass_but_deviates"
            counterexamples.append(dict(label=label, kind=kind, path=cls,
                                        deviations=format_deviations(deviations)))
    return counts, counterexamples


def format_w5_table(counts, counterexamples, timeouts=None):
    lines = [
        f"Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in {list(W5_RULE_BITS)}.",
        "",
        "| Path class | n | pass 8 indices | pass all 9 indices |",
        "|---|---:|---:|---:|",
    ]
    for cls, label in (("full", "full Table 1"), ("e4_only", "only Δe4 and copies deviate"),
                       ("other", "other deviations")):
        n = sum(v for (c, _p8, _p9), v in counts.items() if c == cls)
        p8 = sum(v for (c, p8, _p9), v in counts.items() if c == cls and p8)
        p9 = sum(v for (c, _p8, p9), v in counts.items() if c == cls and p9)
        lines.append(f"| {label} | {n} | {p8} | {p9} |")
    kinds = Counter(item["kind"] for item in counterexamples)
    lines += [
        "",
        f"- Pass but deviate from Table 1: {kinds['pass_but_deviates']}",
        f"- Fail but conform to Table 1: {kinds['fail_but_full']}",
    ]
    if timeouts is not None:
        lines.append(f"- Runs without a verified on-time collision (not classified): {timeouts}")
    lines.append("- Zero counterexamples do not establish logical equivalence.")
    for item in counterexamples:
        lines.append(f"  - {item['label']}: {item['kind']} ({item['path']}: {item['deviations'] or '-'})")
    return "\n".join(lines)
