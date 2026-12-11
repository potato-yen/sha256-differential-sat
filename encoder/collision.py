"""Fixed-IV collision model and its three optional clause groups."""

from .cnf import CNF, equal
from .compression import REGISTERS, compress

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


def auxiliary_conditions(trace):
    """Apply the approved Table 2 subset to one message."""
    state = trace["after_step"]
    w = trace["W"]
    clauses = []

    def relate(left, right, indices, negate_left=False):
        for i in indices:
            clauses.extend(equal(-left[i] if negate_left else left[i], right[i]))

    def require_one(word, indices):
        clauses.extend((word[i],) for i in indices)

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
    return clauses


def encode_collision():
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

    group_a, group_b = [], []
    for t, (w_mask, a_mask, e_mask) in enumerate(DIFFERENTIAL_PATH):
        group_a.extend(word_difference(left["W"][t], right["W"][t], w_mask))
        group_b.extend(word_difference(left_states[t]["a"], right_states[t]["a"], a_mask))
        group_b.extend(word_difference(left_states[t]["e"], right_states[t]["e"], e_mask))
    group_c = auxiliary_conditions(left) + auxiliary_conditions(right)
    return cnf, {"M1": left, "M2": right}, (group_a, group_b, group_c)
