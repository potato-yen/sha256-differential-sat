"""Fixed-input CaDiCaL checks for the P1 variants (make test-cnf-cadical).

Both 18-step literature collision pairs (Sanadhya & Sarkar 2008, Tables 3
and 4) are pinned on all 1,024 message input bits of each of the nine P1
variants: 18 runs must be SAT, decode through mapping.json to the pinned
blocks and pass the C reference check of every variant atom. Two
counterexamples on the base variant must be UNSAT: a block paired with
itself (the distinctness constraint) and a block paired with the all-zero
block, whose final states differ.
"""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from scripts.followup import parse_variant, table1, verify_variant_batch, write_variant_batch
from scripts.run_cadical_experiment import P1_VARIANTS, classify
from scripts.run_experiment import decode_witness
from scripts.run_followup import verify_variant_pair
from test_cnf import c_trace, pin_block

CADICAL = os.environ.get("CNF_TEST_CADICAL")
DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")


@unittest.skipUnless(CADICAL, "run make test-cnf-cadical to exercise CaDiCaL")
class FixedInputCadicalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.cnf_dir = cls.root / "cnf"
        write_variant_batch(cls.cnf_dir, list(P1_VARIANTS))
        cls.mapping = verify_variant_batch(cls.cnf_dir, list(P1_VARIANTS))[0]
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        blocks = [bytes.fromhex(line) for line in raw]
        cls.pairs = list(zip(blocks[::2], blocks[1::2]))
        cls.reference = table1(DRIVER)

    def solve(self, variant, left, right):
        messages = self.mapping["messages"]
        pins = pin_block(messages["M1"], left) | pin_block(messages["M2"], right)
        lines = (self.cnf_dir / f"{variant}.cnf").read_text().splitlines(keepends=True)
        header = next(i for i, line in enumerate(lines) if line.startswith("p cnf"))
        _, _, nvars, nclauses = lines[header].split()
        units = [f"{var if value else -var} 0\n" for var, value in pins.items()]
        instance = self.root / "fixed.cnf"
        instance.write_text("".join(lines[:header]) + f"p cnf {nvars} {int(nclauses) + len(units)}\n"
                            + "".join(lines[header + 1:]) + "".join(units))
        result = subprocess.run([CADICAL, str(instance)], capture_output=True, text=True, timeout=120)
        return classify(result.returncode, result.stdout, False, 0.0, 120), result.stdout

    def test_literature_pairs_on_every_variant(self):
        sat = 0
        for variant in P1_VARIANTS:
            for left, right in self.pairs:
                with self.subTest(variant=variant, prefix=left[:4].hex()):
                    status, stdout = self.solve(variant, left, right)
                    self.assertEqual(status, "SAT")
                    decoded = decode_witness(stdout, self.mapping)
                    self.assertEqual(decoded, (left, right))
                    verify_variant_pair(DRIVER, self.reference, parse_variant(variant), left, right)
                    sat += 1
        self.assertEqual(sat, 18)

    def test_counterexamples_are_unsat(self):
        block = self.pairs[0][0]
        zero = bytes(64)
        self.assertNotEqual(c_trace(zero)[2][-1], c_trace(block)[2][-1])
        for left, right in ((block, block), (zero, block)):
            self.assertEqual(self.solve("none", left, right)[0], "UNSAT")


if __name__ == "__main__":
    unittest.main()
