"""Check that the fixed-input validator pins and verifies all message bits."""

import unittest
from unittest.mock import patch

from scripts.run_fixed_input_checks import decode_fixed_pair, fixed_batch


class FixedInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first, second = bytes(range(64)), bytes(reversed(range(64)))
        with patch("scripts.run_fixed_input_checks.subprocess.check_output",
                   return_value=f"{first.hex()}\n{second.hex()}\n"):
            cls.pair, cls.inputs, cls.formulas = fixed_batch(("000", "111"), "driver", 3)
        cls.literals = []
        for block, inputs in zip(cls.pair, cls.inputs):
            little_endian_words = b"".join(block[i:i + 4][::-1] for i in range(0, 64, 4))
            for i, literal in enumerate(inputs):
                bit = (little_endian_words[i // 8] >> (i % 8)) & 1
                cls.literals.append(literal if bit else -literal)

    def test_both_formulas_pin_entire_pair(self):
        self.assertEqual(len(set(map(abs, self.literals))), 1024)
        for formula in self.formulas.values():
            with self.subTest(clauses=len(formula.splitlines()) - 1):
                rows = formula.splitlines()
                self.assertEqual(len(rows) - 1, int(rows[0].split()[-1]))
                self.assertTrue({f"{lit} 0".encode() for lit in self.literals}.issubset(rows))

    def test_decoding_requires_complete_matching_literals(self):
        def witness(literals):
            return "v " + " ".join(map(str, literals)) + " 0\n"

        self.assertEqual(tuple(decode_fixed_pair(witness(self.literals), self.inputs, self.pair)), self.pair)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            decode_fixed_pair(witness(self.literals[1:]), self.inputs, self.pair)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            decode_fixed_pair(witness(self.literals + [-self.literals[0]]), self.inputs, self.pair)
        with self.assertRaisesRegex(ValueError, "differ"):
            decode_fixed_pair(witness([-self.literals[0], *self.literals[1:]]), self.inputs, self.pair)
