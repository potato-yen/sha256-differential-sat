"""Boolean gate relations and ripple-carry modular addition."""

from itertools import combinations, product


def equal(left, right):
    """Constrain two signed literals to have the same truth value."""
    return [(-left, right), (left, -right)]


class CNF:
    def __init__(self):
        self.true = 1
        self.nvars = 1
        self.clauses = [(self.true,)]

    def variable(self):
        self.nvars += 1
        return self.nvars

    def variables(self, count):
        return tuple(self.variable() for _ in range(count))

    def constant_word(self, value):
        return tuple(self.true if (value >> i) & 1 else -self.true for i in range(32))

    def and2(self, a, b):
        out = self.variable()
        self.clauses.extend([(-a, -b, out), (a, -out), (b, -out)])
        return out

    def _parity(self, inputs):
        out = self.variable()
        for values in product((False, True), repeat=len(inputs)):
            # Exclude this input row when the output disagrees with parity.
            row = tuple(-lit if value else lit for lit, value in zip(inputs, values))
            self.clauses.append(row + (out if sum(values) % 2 else -out,))
        return out

    def xor2(self, a, b):
        return self._parity((a, b))

    def xor3(self, a, b, c):
        return self._parity((a, b, c))

    def majority(self, a, b, c):
        out = self.variable()
        for x, y in combinations((a, b, c), 2):
            self.clauses.extend([(-x, -y, out), (x, y, -out)])
        return out

    def choose(self, selector, yes, no):
        out = self.variable()
        self.clauses.extend([
            (-selector, -yes, out), (-selector, yes, -out),
            (selector, -no, out), (selector, no, -out),
        ])
        return out

    def add(self, left, right):
        """Add equal nonempty LSB-first words, discarding the final carry."""
        width = len(left)
        if not width or width != len(right):
            raise ValueError("addition operands must have the same nonzero width")
        result = [self.xor2(left[0], right[0])]
        if width == 1:
            return tuple(result)
        carry = self.and2(left[0], right[0])
        for i in range(1, width):
            result.append(self.xor3(left[i], right[i], carry))
            if i + 1 < width:
                carry = self.majority(left[i], right[i], carry)
        return tuple(result)
