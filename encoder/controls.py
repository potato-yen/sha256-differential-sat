"""Matched random control conditions for Group C.

Group C keeps the Table 2 bit conditions that all four known messages satisfy
(Sanadhya & Sarkar 2008, Tables 3 and 4). A control set replaces each of the 32
conditions by one of the same form on the same word(s) at another bit index,
chosen at random among the indices where the four known messages agree, with the
polarity (or unit value) they agree on. Every control set is therefore satisfied
by both literature pairs, so any variant that adds it to A and/or B stays
satisfiable. The draw is made offline by scripts/make_random_controls.py and
committed to random_controls.json; the encoder only reads it.
"""

import json
from pathlib import Path

from .cnf import equal

CONTROLS_PATH = Path(__file__).with_name("random_controls.json")

# The 13 Table 2 rows of Group C in condition order (count_group_c_message order).
# A word is (field, *index) into one message's mapping trace. "negate" means
# left[i] != right[i]; a unit row requires word[i] = value.
ORIGINAL_GROUPS = (
    dict(kind="relate", left=("after_step", 3, "b"), right=("after_step", 3, "c"), bits=(31,), negate=False),
    dict(kind="relate", left=("after_step", 3, "f"), right=("after_step", 3, "g"), bits=(31,), negate=False),
    dict(kind="relate", left=("W", 4), right=("Sigma0", 4), bits=(9, 18, 29), negate=True),
    dict(kind="relate", left=("W", 4), right=("Sigma1", 4), bits=(6, 20, 25), negate=True),
    dict(kind="relate", left=("after_step", 4, "a"), right=("after_step", 4, "c"), bits=(31,), negate=True),
    dict(kind="unit", word=("after_step", 4, "e"), bits=(31,), value=1),
    dict(kind="relate", left=("after_step", 3, "e"), right=("after_step", 3, "f"), bits=(9, 18, 29), negate=False),
    dict(kind="relate", left=("W", 5), right=("Sigma1", 5),
         bits=(3, 4, 7, 12, 16, 18, 23, 25, 30), negate=True),
    dict(kind="relate", left=("after_step", 5, "a"), right=("after_step", 5, "b"), bits=(31,), negate=False),
    dict(kind="unit", word=("after_step", 6, "e"), bits=(9, 18, 29, 31), value=1),
    dict(kind="relate", left=("W", 8), right=("step8_h_plus_sigma1",), bits=(6, 9, 18), negate=True),
    dict(kind="unit", word=("after_step", 8, "e"), bits=(31,), value=1),
    dict(kind="unit", word=("after_step", 9, "e"), bits=(31,), value=1),
)


def original_conditions():
    """The 32 Group C conditions as single-bit records, in condition order."""
    out = []
    for group in ORIGINAL_GROUPS:
        for bit in group["bits"]:
            record = {k: v for k, v in group.items() if k != "bits"}
            record["bit"] = bit
            out.append(record)
    return out


def resolve(trace, word):
    value = trace[word[0]]
    for index in word[1:]:
        value = value[index]
    return value


def condition_clauses(trace, condition):
    """Clauses for one single-bit condition on one message's mapping trace."""
    bit = condition["bit"]
    if condition["kind"] == "unit":
        literal = resolve(trace, condition["word"])[bit]
        return [(literal if condition["value"] else -literal,)]
    left = resolve(trace, condition["left"])[bit]
    right = resolve(trace, condition["right"])[bit]
    return equal(-left if condition["negate"] else left, right)


def load_control_sets(path=CONTROLS_PATH):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    sets = []
    for conditions in data["sets"]:
        sets.append([
            {**c, **{k: tuple(c[k]) for k in ("left", "right", "word") if k in c}}
            for c in conditions
        ])
    return sets


def labelled_controls(left, right, sets=None):
    """Control atoms ``R<j>.<k>`` (set j, replacing condition k) on both messages."""
    sets = load_control_sets() if sets is None else sets
    return [
        (f"R{j}.{k}", clause)
        for j, conditions in enumerate(sets)
        for trace in (left, right)
        for k, condition in enumerate(conditions)
        for clause in condition_clauses(trace, condition)
    ]
