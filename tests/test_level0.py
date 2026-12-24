"""Tool checks for the P3 level-0 propagation script (Stage 1, pure BCP).

Correctness is established on synthetic CNFs with known answers (plan §4
Step 4, controls 1-4 at the Stage 1 level) and on structural facts of the real
CNFs. The level-0 states of the nine studied 18-step variants are research
observations and are deliberately not asserted here.
"""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory
import unittest

from scripts.check_level0 import (
    CORE_TARGETS, bcp_fixpoint, literal_state, main, read_dimacs, target_literals,
)
from scripts.followup import verify_variant_batch, write_variant_batch
from test_cnf import pin_block, propagate

DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")


def naive_fixpoint(nvars, clauses):
    """Reference propagation: rescan every clause until nothing changes."""
    model = {}
    while True:
        changed = False
        for clause in clauses:
            if any(abs(l) in model and model[abs(l)] == (l > 0) for l in clause):
                continue
            free = list(dict.fromkeys(l for l in clause if abs(l) not in model))
            if not free:
                return model, True
            if len(free) == 1:
                model[abs(free[0])] = free[0] > 0
                changed = True
        if not changed:
            return model, False


def states(cnf, nvars):
    result = bcp_fixpoint(nvars, cnf)
    return {v: literal_state(result["assignment"], v) for v in range(1, nvars + 1)}, result


class SyntheticControlTests(unittest.TestCase):
    def test_negative_control(self):
        # Control 1: symmetric, satisfiable, no units: nothing is fixed.
        got, result = states([[1, 2, 3], [-1, -2, -3]], 3)
        self.assertEqual(set(got.values()), {"unfixed"})
        self.assertEqual((result["input_units"], result["conflict"]), (0, False))

    def test_chain_positive_control(self):
        # Control 2: (a) ∧ (¬a ∨ b) ∧ (¬b ∨ c) ∧ (¬d).
        got, result = states([[1], [-1, 2], [-2, 3], [-4]], 4)
        self.assertEqual(got, {1: "fixed_true", 2: "fixed_true", 3: "fixed_true", 4: "fixed_false"})
        self.assertEqual((result["input_units"], result["conflict"]), (2, False))
        self.assertEqual(literal_state(result["assignment"], -4), "fixed_true")

    def test_contradiction(self):
        self.assertTrue(bcp_fixpoint(2, [[1], [-1, 2], [-2]])["conflict"])
        self.assertTrue(bcp_fixpoint(1, [[1], [-1]])["conflict"])
        self.assertTrue(bcp_fixpoint(1, [[]])["conflict"])

    def test_equivalences_are_not_fixed(self):
        # Control 3 at Stage 1: x ↔ y and u ↔ ¬v with a free ternary clause stay unfixed.
        got, _ = states([[-1, 2], [-2, 1], [3, 4], [-3, -4], [1, 3, 5]], 5)
        self.assertEqual(set(got.values()), {"unfixed"})

    def test_stage2_gadgets_are_unfixed_by_bcp(self):
        # Control 4 at Stage 1: (a ∨ b) ∧ (a ∨ ¬b) and the four ternary sweep clauses imply a,
        # but only by resolution, which pure BCP does not perform.
        for cnf in ([[1, 2], [1, -2]], [[1, 2, 3], [1, 2, -3], [1, -2, 3], [1, -2, -3]]):
            got, _ = states(cnf, 3)
            self.assertEqual(got[1], "unfixed")

    def test_tautologies_and_duplicates(self):
        got, result = states([[1, -1, 2], [3, 3], [-3, 2, 2]], 3)
        self.assertEqual(got, {1: "unfixed", 2: "fixed_true", 3: "fixed_true"})
        self.assertEqual(result["input_units"], 1)
        with self.assertRaises(ValueError):
            bcp_fixpoint(2, [[3]])

    def test_matches_naive_fixpoint(self):
        rng = random.Random(7)
        for trial in range(400):
            nvars = rng.randint(3, 12)
            clauses = [[rng.choice((-1, 1)) * rng.randint(1, nvars) for _ in range(rng.randint(1, 3))]
                       for _ in range(rng.randint(1, 30))]
            expected, conflict = naive_fixpoint(nvars, clauses)
            result = bcp_fixpoint(nvars, clauses)
            self.assertEqual(result["conflict"], conflict, (trial, clauses))
            if not conflict:
                self.assertEqual(result["assignment"], expected, (trial, clauses))

    def test_read_dimacs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.cnf"
            path.write_text("c comment\np cnf 3 2\n1 -2\n 0 3 0\n")
            self.assertEqual(read_dimacs(path), (3, [[1, -2], [3]]))
            path.write_text("p cnf 3 2\n1 -2 0\n")
            with self.assertRaises(ValueError):
                read_dimacs(path)


class RealCNFStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.dir = Path(scratch.name) / "cnf"
        cls.variants = ["B", "B+Cs9+Cs10", "B+C"]
        write_variant_batch(cls.dir, cls.variants)
        cls.mapping = verify_variant_batch(cls.dir, cls.variants)[0]

    def test_core_targets_are_the_cs9_cs10_unit_clauses(self):
        # The only clauses B+Cs9+Cs10 adds to B are the four positive core-target units.
        targets = target_literals(self.mapping)
        self.assertEqual(list(targets)[:4], list(CORE_TARGETS))
        self.assertEqual(len(targets), 14)
        _, base = read_dimacs(self.dir / "B.cnf")
        _, extra = read_dimacs(self.dir / "B+Cs9+Cs10.cnf")
        added = sorted(map(tuple, extra[len(base):]))
        self.assertEqual(extra[:len(base)], base)
        self.assertEqual(added, sorted((targets[t],) for t in CORE_TARGETS))

    def test_fixed_literals_agree_with_known_collisions(self):
        # Soundness: both literature pairs satisfy B and B+C, so BCP may only fix what they agree with.
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        blocks = [bytes.fromhex(line) for line in raw]
        messages = self.mapping["messages"]
        for name in ("B", "B+C"):
            nvars, clauses = read_dimacs(self.dir / f"{name}.cnf")
            result = bcp_fixpoint(nvars, clauses)
            self.assertFalse(result["conflict"])
            for left, right in zip(blocks[::2], blocks[1::2]):
                model = propagate(clauses, pin_block(messages["M1"], left) | pin_block(messages["M2"], right))
                wrong = [v for v, value in result["assignment"].items() if model[v] != value]
                self.assertEqual(wrong, [], name)


class CommandLineTests(unittest.TestCase):
    def test_writes_manifest_results_and_report(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(out), "--variants", "none", "B+Cs9"]), 0)
            manifest = json.loads((out / "manifest.json").read_text())
            results = json.loads((out / "results.json").read_text())
            self.assertEqual(manifest["variants"], ["none", "B+Cs9"])
            self.assertEqual(set(results), {"none", "B+Cs9"})
            self.assertEqual(set(results["none"]["targets"]), set(manifest["targets"]))
            self.assertIn("| `B+Cs9` |", (out / "report.md").read_text())
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(out)])


if __name__ == "__main__":
    unittest.main()
