"""Fixed-IV collision model and its three optional clause groups."""

from .cnf import CNF, equal
from .compression import REGISTERS, compress
from .controls import labelled_controls

# Sanadhya & Sarkar (2008), Table 1 (PDF p. 6), in zero-based step order.
# Columns are XOR masks for W (A) and the post-step registers a and e (B).
DIFFERENTIAL_PATH = (
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0x80000000, 0x80000000, 0x80000000),
    (0x22140240, 0, 0x20040200),
    (0x42851098, 0, 0x80000000),
    (0x22140240, 0, 0),
    (0, 0, 0x80000000),
    (0x22140240, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0x80000000, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
    (0, 0, 0),
)


def word_difference(left, right, mask):
    clauses = []
    for i, (x, y) in enumerate(zip(left, right)):
        clauses.extend(equal(x, -y if (mask >> i) & 1 else y))
    return clauses


def auxiliary_condition_atoms(trace):
    """Apply the approved Table 2 subset to one message, one clause list per bit condition.

    The 32 entries follow Table 2 order, which is also the flag order of
    ``count_group_c_message`` in tests/cnf_trace_driver.c.
    """
    state = trace["after_step"]
    w = trace["W"]
    atoms = []

    def relate(left, right, indices, negate_left=False):
        for i in indices:
            atoms.append(equal(-left[i] if negate_left else left[i], right[i]))

    def require_one(word, indices):
        atoms.extend([(word[i],)] for i in indices)

    # Table 2 (PDF p. 7), Step 4: MAJ, IF and the two a-column equations.
    relate(state[3]["b"], state[3]["c"], (31,))
    relate(state[3]["f"], state[3]["g"], (31,))
    relate(w[4], trace["Sigma0"][4], (9, 18, 29), negate_left=True)
    relate(w[4], trace["Sigma1"][4], (6, 20, 25), negate_left=True)
    # Step 5: MAJ, IF (the equality uses step-3 registers) and the a column.
    relate(state[4]["a"], state[4]["c"], (31,), negate_left=True)
    require_one(state[4]["e"], (31,))
    relate(state[3]["e"], state[3]["f"], (9, 18, 29))
    relate(w[5], trace["Sigma1"][5], (3, 4, 7, 12, 16, 18, 23, 25, 30), negate_left=True)
    # Steps 6 (MAJ), 7 (IF), 8 (a column), 9 and 10 (IF).
    relate(state[5]["a"], state[5]["b"], (31,))
    require_one(state[6]["e"], (9, 18, 29, 31))
    relate(w[8], trace["step8_h_plus_sigma1"], (6, 9, 18), negate_left=True)
    require_one(state[8]["e"], (31,))
    require_one(state[9]["e"], (31,))
    return atoms


def auxiliary_conditions(trace):
    """Apply the approved Table 2 subset to one message."""
    return [clause for atom in auxiliary_condition_atoms(trace) for clause in atom]


def labelled_constraints(left, right):
    """Return groups A, B and C as lists of ``(atom, clause)`` pairs.

    Atoms are the smallest independently selectable constraints used by the
    exploratory follow-up variants: ``W<t>`` (one Table 1 message word),
    ``a<t>`` and ``e<t>`` (one post-step register word) and ``C<k>`` (Table 2
    bit condition ``k`` on both messages). The clauses of one group appear in
    exactly the order of the formal CNFs.
    """
    left_states, right_states = left["after_step"], right["after_step"]
    group_a, group_b = [], []
    for t, (w_mask, a_mask, e_mask) in enumerate(DIFFERENTIAL_PATH):
        group_a.extend((f"W{t}", c) for c in word_difference(left["W"][t], right["W"][t], w_mask))
        group_b.extend((f"a{t}", c) for c in word_difference(left_states[t]["a"], right_states[t]["a"], a_mask))
        group_b.extend((f"e{t}", c) for c in word_difference(left_states[t]["e"], right_states[t]["e"], e_mask))
    group_c = [
        (f"C{k}", clause)
        for trace in (left, right)
        for k, atom in enumerate(auxiliary_condition_atoms(trace))
        for clause in atom
    ]
    return group_a, group_b, group_c


def encode_labelled_collision():
    """Return the base CNF, mapping traces and labelled groups A, B, C and the C controls.

    The fourth group holds the matched random controls of encoder/controls.py. The
    formal configurations never use it.
    """
    cnf = CNF()
    left, right = compress(cnf), compress(cnf)
    differences = tuple(
        cnf.xor2(x, y)
        for w in range(16)
        for x, y in zip(left["W"][w], right["W"][w])
    )
    cnf.clauses.append(differences)

    left_states, right_states = left["after_step"], right["after_step"]
    for register in REGISTERS:
        cnf.clauses.extend(word_difference(left_states[-1][register], right_states[-1][register], 0))
    groups = (*labelled_constraints(left, right), labelled_controls(left, right))
    return cnf, {"M1": left, "M2": right}, groups


def encode_collision():
    cnf, messages, labelled = encode_labelled_collision()
    groups = tuple([clause for _atom, clause in group] for group in labelled[:3])
    return cnf, messages, groups
