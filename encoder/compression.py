"""Bit-level SHA-256 compression through step 17 for one raw block."""

from functools import reduce

# FIPS 180-4 §§5.3.3 and 4.2.2. The step numbers pick the first 18 constants.
IV = (
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
)
K = (
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786,
)
STEPS = 18
REGISTERS = "abcdefgh"


def rotr(word, amount):
    return word[amount:] + word[:amount]


def shr(word, amount, zero):
    return word[amount:] + (zero,) * amount


def bitwise(gate, *words):
    return tuple(gate(*column) for column in zip(*words))


def compress(cnf):
    """Allocate a new input and return LSB-first literal words for its trace."""
    schedule = [cnf.variables(32) for _ in range(16)]
    for t in range(16, STEPS):
        x, y = schedule[t-15], schedule[t-2]
        small0 = bitwise(cnf.xor3, rotr(x, 7), rotr(x, 18), shr(x, 3, -cnf.true))
        small1 = bitwise(cnf.xor3, rotr(y, 17), rotr(y, 19), shr(y, 10, -cnf.true))
        schedule.append(reduce(cnf.add, (small1, schedule[t-7], small0, schedule[t-16])))

    state = tuple(cnf.constant_word(value) for value in IV)
    after_step, sigma0_words, sigma1_words, h_plus_sigma1 = [], [], [], []
    for t, step_constant in enumerate(K):
        a, b, c, d, e, f, g, h = state
        sigma0 = bitwise(cnf.xor3, rotr(a, 2), rotr(a, 13), rotr(a, 22))
        sigma1 = bitwise(cnf.xor3, rotr(e, 6), rotr(e, 11), rotr(e, 25))
        ch = bitwise(cnf.choose, e, f, g)
        maj = bitwise(cnf.majority, a, b, c)
        partial = cnf.add(h, sigma1)
        t1 = reduce(cnf.add, (partial, ch, cnf.constant_word(step_constant), schedule[t]))
        t2 = cnf.add(sigma0, maj)
        state = (cnf.add(t1, t2), a, b, c, cnf.add(d, t1), e, f, g)
        after_step.append(dict(zip(REGISTERS, state)))
        sigma0_words.append(sigma0)
        sigma1_words.append(sigma1)
        h_plus_sigma1.append(partial)

    return {
        "W": schedule,
        "after_step": after_step,
        "Sigma0": sigma0_words,
        "Sigma1": sigma1_words,
        "step8_h_plus_sigma1": h_plus_sigma1[8],
    }
