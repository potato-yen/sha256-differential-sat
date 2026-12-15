"""Check follow-up variant CNFs, C-trace evidence, the frozen W5 rule and the runner."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory
import unittest

from encoder.__main__ import write_batch
from encoder.collision import auxiliary_condition_atoms, encode_labelled_collision
from encoder.controls import CONTROLS_PATH, ORIGINAL_GROUPS, condition_clauses, original_conditions
from scripts.make_random_controls import build as build_controls, render as render_controls
from scripts.followup import (
    CONTROL_SETS, condition_holds, message_values,
    ATOMS, C_STEPS, E4_COPIES, PLANS, W5_CONDITION, pair_evidence, parse_variant, path_class,
    rule_passes, table1, validate_variants, verify_variant_batch, violated_atoms, w5_table,
    write_variant_batch,
)
from scripts.run_followup import main as run_followup_main
from scripts.step4_carry import TABLE1_E4, TABLE1_W5, analyse, runs, sigma1, summary
from scripts.summarize_followup import control_section, read_batch, report
from scripts.w5_rule import archive_records
from test_cnf import pin_block, propagate

ROOT = Path(__file__).resolve().parents[1]
DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")
FORMAL_MAPPING_SHA = "860f52d67bae69b890df8859cd276bb9ed7d4df5e85ae179feacf81b48521e29"
STANDARD = {"none": "000", "C": "001", "B": "010", "B+C": "011",
            "A": "100", "A+C": "101", "A+B": "110", "A+B+C": "111"}


def body(path, header_lines):
    return path.read_bytes().split(b"\n", header_lines)[header_lines]


def clauses(path, header_lines):
    return Counter(body(path, header_lines).splitlines())


class VariantGrammarTests(unittest.TestCase):
    def test_tokens(self):
        self.assertEqual(parse_variant("none"), frozenset())
        self.assertEqual(len(parse_variant("A")), 18)
        self.assertEqual(len(parse_variant("B")), 36)
        self.assertEqual(parse_variant("Ba") | parse_variant("Be"), parse_variant("B"))
        self.assertEqual(parse_variant("B+W6"), parse_variant("B") | {"W6"})
        self.assertEqual(parse_variant("Cs5"), {f"C{k}" for k in range(8, 22)})
        self.assertEqual(set().union(*(parse_variant(f"Cs{s}") for s in C_STEPS)), parse_variant("C"))
        self.assertEqual(sum(len(r) for r in C_STEPS.values()), 32)
        self.assertEqual(len(ATOMS), 18 + 36 + 32 + 5 * 32)
        self.assertEqual(parse_variant("R2"), {f"R2.{k}" for k in range(32)})
        self.assertEqual(len(parse_variant("A+B+R0")), 18 + 36 + 32)
        for bad in ("", "D", "W18", "Cs3", "A+W4", "B+Ba", "C32", "A+", "R5", "R0+R0.3"):
            with self.assertRaises(ValueError, msg=bad):
                parse_variant(bad)
        with self.assertRaises(ValueError):
            validate_variants(["Ba+Be", "B"])

    def test_plans_are_valid(self):
        for name, plan in PLANS.items():
            validate_variants(list(plan["variants"]))
            for pair in plan["contrasts"]:
                self.assertTrue(set(pair) <= set(plan["variants"]), (name, pair))
            for variant in plan["rule_variants"]:
                atoms = parse_variant(variant)
                self.assertTrue(parse_variant("A") <= atoms, (name, variant))
                # A rule variant must not enforce the W5 conditions it is meant to predict.
                self.assertFalse(atoms & {f"C{k}" for k in W5_CONDITION.values()}, (name, variant))


class VariantCNFTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        root = Path(scratch.name)
        cls.formal = root / "formal"
        write_batch(cls.formal)
        cls.variants = sorted({*STANDARD, "Ba", "Be", "B+W6", "Cs5", "A+Cs9+Cs10", "e4+W5"})
        cls.batch = root / "variants"
        write_variant_batch(cls.batch, cls.variants)

    def test_shared_mapping_and_formal_bodies(self):
        mapping, mapping_sha, _base, hashes, nclauses = verify_variant_batch(self.batch, self.variants)
        self.assertEqual(mapping_sha, FORMAL_MAPPING_SHA)
        self.assertEqual((self.batch / "mapping.json").read_bytes(), (self.formal / "mapping.json").read_bytes())
        self.assertEqual(mapping["nvars"], 23033)
        for name, mask in STANDARD.items():
            self.assertEqual(body(self.batch / f"{name}.cnf", 4), body(self.formal / f"abc-{mask}.cnf", 3), name)
        self.assertEqual(nclauses["Ba"] + nclauses["Be"] - nclauses["none"], nclauses["B"])
        self.assertEqual(nclauses["e4+W5"] - nclauses["none"], 128)
        self.assertEqual(len(hashes), len(self.variants))

    def test_every_variant_is_a_subset_of_111(self):
        # Both literature pairs satisfy 111 (tests/test_cnf.py), so they witness every variant.
        full = clauses(self.formal / "abc-111.cnf", 3)
        for name in self.variants:
            self.assertFalse(clauses(self.batch / f"{name}.cnf", 4) - full, name)

    def test_tampering_is_detected(self):
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "cnf"
            write_variant_batch(copy, ["B+W6"])
            path = copy / "B+W6.cnf"
            lines = path.read_bytes().splitlines(keepends=True)
            path.write_bytes(b"".join(lines[:-1]))
            with self.assertRaises(ValueError):
                verify_variant_batch(copy, ["B+W6"])
        with self.assertRaises(FileExistsError):
            write_variant_batch(self.batch, ["A"])


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        cls.pairs = [(bytes.fromhex(raw[i]), bytes.fromhex(raw[i + 1])) for i in (0, 2)]
        cls.reference = table1(DRIVER)

    def test_literature_pairs_satisfy_every_atom(self):
        for left, right in self.pairs:
            evidence = pair_evidence(DRIVER, left, right, self.reference)
            self.assertEqual(evidence["deviations"], [])
            self.assertEqual(violated_atoms(evidence, set(ATOMS)), [])
            self.assertEqual(path_class(evidence["deviations"]), "full")

    def test_violations_are_reported_per_atom(self):
        evidence = pair_evidence(DRIVER, *self.pairs[0], self.reference)
        evidence["deviations"] = sorted(E4_COPIES) + [("W", 6)]
        flags = list(evidence["flags"][1])
        flags[W5_CONDITION[30]] = "0"
        evidence["flags"][1] = "".join(flags)
        self.assertEqual(violated_atoms(evidence, set(ATOMS)), ["W6", "e4", "C21"])
        self.assertEqual(violated_atoms(evidence, parse_variant("Ba+C0")), [])
        self.assertEqual(path_class(sorted(E4_COPIES)), "e4_only")
        self.assertEqual(path_class(evidence["deviations"]), "other")
        self.assertTrue(rule_passes(evidence["flags"]))
        self.assertFalse(rule_passes(evidence["flags"], (30,)))

    def test_formal_archive_reproduces_note_table(self):
        records = list(archive_records(ROOT / "docs/experiments/formal/collisions.jsonl", "100", DRIVER))
        counts, counterexamples = w5_table(records)
        self.assertEqual(counts, Counter({("full", True, True): 17, ("full", True, False): 11,
                                          ("e4_only", False, False): 72}))
        self.assertEqual(counterexamples, [])


class Step4CarryTests(unittest.TestCase):
    def test_helpers(self):
        self.assertEqual(sigma1(TABLE1_E4), TABLE1_W5)
        self.assertEqual(runs(0x200C0600), [(9, 2), (18, 2), (29, 1)])

    def test_formal_archive_findings(self):
        stats = summary(analyse(ROOT / "docs/experiments/formal/collisions.jsonl",
                                {"100", "110"}, DRIVER))
        self.assertEqual(sorted(stats), [("100", "e4_only"), ("100", "full"), ("110", "full")])
        for key, s in stats.items():
            n = s["n"]
            self.assertEqual((s["zero_d3_h3"], s["signed_e4"], s["step5_2_31"]), (n, n, n), key)
        deviating, full = stats["100", "e4_only"], stats["100", "full"]
        self.assertEqual((deviating["n"], deviating["table1_xor"], deviating["xor_patterns"]), (72, 0, 20))
        self.assertEqual((full["n"], full["table1_xor"], full["sigma_table1"]), (28, 28, 28))
        self.assertEqual(deviating["mechanism"], Counter(xor=46, sign=26))
        self.assertEqual(full["bit30"], Counter({"pass": 17, "sign": 11}))
        self.assertEqual(stats["110", "full"]["mechanism"], Counter({"pass": 100}))


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cnf, cls.messages, cls.groups = encode_labelled_collision()
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        cls.blocks = [bytes.fromhex(line) for line in raw]

    def test_committed_sets_are_reproducible(self):
        self.assertEqual(CONTROLS_PATH.read_text(encoding="utf-8"), render_controls(build_controls(DRIVER)))
        self.assertEqual(len(CONTROL_SETS), 5)

    def test_original_records_match_the_encoder(self):
        for trace in self.messages.values():
            self.assertEqual([condition_clauses(trace, c) for c in original_conditions()],
                             auxiliary_condition_atoms(trace))

    def test_controls_are_matched_and_distinct(self):
        originals = original_conditions()
        for controls in CONTROL_SETS:
            self.assertEqual(len(controls), 32)
            for original, control in zip(originals, controls):
                group = next(g for g in ORIGINAL_GROUPS if original["bit"] in g["bits"]
                             and all(g.get(k) == original.get(k) for k in ("kind", "left", "right", "word")))
                for key in ("kind", "left", "right", "word"):
                    self.assertEqual(control.get(key), original.get(key))
                self.assertNotIn(control["bit"], group["bits"])
            keys = [(c["kind"], c.get("left"), c.get("right"), c.get("word"), c["bit"]) for c in controls]
            self.assertEqual(len(set(keys)), 32)
        self.assertNotEqual(CONTROL_SETS[0], CONTROL_SETS[1])

    def test_literature_pairs_satisfy_control_clauses_in_cnf(self):
        control_clauses = [clause for _atom, clause in self.groups[3]]
        self.assertEqual(len({atom for atom, _ in self.groups[3]}), 5 * 32)
        clauses = self.cnf.clauses + [c for group in self.groups[:3] for _a, c in group] + control_clauses
        for left, right in zip(self.blocks[::2], self.blocks[1::2]):
            pins = pin_block(self.messages["M1"], left) | pin_block(self.messages["M2"], right)
            propagate(clauses, pins)  # raises if any clause is violated

    def test_evaluator_matches_c_flags_on_formal_collisions(self):
        checked = failing = 0
        for line in (ROOT / "docs/experiments/formal/collisions.jsonl").read_text().splitlines()[:150]:
            row = json.loads(line)
            for message in (row["m1_hex"], row["m2_hex"]):
                block = bytes.fromhex(message)
                flags = subprocess.check_output([DRIVER, "--dashboard"], input=block).decode().splitlines()[21]
                values = message_values(DRIVER, block)
                mine = "".join("1" if condition_holds(values, c) else "0" for c in original_conditions())
                self.assertEqual(mine, flags)
                checked += 1
                failing += flags.count("0")
        self.assertGreater(failing, 0)
        self.assertEqual(checked, 300)


class RunnerTests(unittest.TestCase):
    def test_control_ties(self):
        names = ["C", "R0", "R1", "R2", "R3", "R4"]
        manifest = {"seeds": [201], "control_groups": {"none": names}}
        runs = {(name, 201): {"success": False, "par2": 600} for name in names}
        self.assertIn("1 of 6 (6 tied)", control_section(manifest, runs))
        runs["R0", 201] = {"success": True, "par2": 10}
        self.assertIn("2 of 6 (5 tied)", control_section(manifest, runs))

    def test_holdout_guard_and_end_to_end_report(self):
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        left, right = bytes.fromhex(raw[0]), bytes.fromhex(raw[1])
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            mapping_dir = base / "probe"
            write_variant_batch(mapping_dir, ["none"])
            mapping = json.loads((mapping_dir / "mapping.json").read_text())
            assignment = {}
            for name, block in (("M1", left), ("M2", right)):
                for w, bits in enumerate(mapping["messages"][name]["W"][:16]):
                    word = int.from_bytes(block[4 * w:4 * w + 4], "big")
                    for i, lit in enumerate(bits):
                        assignment[lit] = bool((word >> i) & 1)
            literals = [v if value else -v for v, value in sorted(assignment.items())]
            witness = base / "witness.txt"
            witness.write_text("s SATISFIABLE\nv " + " ".join(map(str, literals)) + " 0\n"
                               "c conflicts: 7\nc decisions: 8\nc propagations: 9\n")
            fake = base / "fake-kissat"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys\n"
                "if '--version' in sys.argv:\n"
                "    print('4.0.4'); raise SystemExit(0)\n"
                "seed = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--seed='))\n"
                "if seed == '299': print('s UNSATISFIABLE'); raise SystemExit(20)\n"
                "if seed == '201' or sys.argv[-1].endswith('/A+B.cnf'):\n"
                f"    sys.stdout.write(pathlib.Path({str(witness)!r}).read_text()); raise SystemExit(10)\n"
                "print('s UNKNOWN'); print('c conflicts: 3'); raise SystemExit(0)\n")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            common = ["--timeout", "5", "--workers", "2", "--git-revision", "deadbeef",
                      "--kissat", str(fake), "--trace-driver", DRIVER]

            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as guard:
                run_followup_main([str(base / "holdout"), "--plan", "w5-holdout", "--seeds", "150", "201", *common])
            self.assertNotEqual(guard.exception.code, 0)

            out = base / "bdec"
            args = [str(out), "--plan", "b-decomposition", "--variants", "B", "B+W6", "A+B",
                    "--seeds", "201", "202", *common]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_followup_main(args), 0)
                first = (out / "runs.csv").read_bytes()
                self.assertEqual(run_followup_main(args), 0)
            self.assertEqual((out / "runs.csv").read_bytes(), first)

            rows = list(csv.DictReader(io.StringIO(first.decode())))
            sat = [r for r in rows if r["status"] == "SAT"]
            self.assertEqual(len(rows), 6)
            self.assertEqual(sorted((r["variant"], r["seed"]) for r in sat),
                             [("A+B", "201"), ("A+B", "202"), ("B", "201"), ("B+W6", "201")])
            self.assertTrue(all(r["verified"] == "yes" and r["table1_match"] == "yes" for r in sat))

            manifest, runs, timeout = read_batch(out / "manifest.json", out / "runs.csv")
            self.assertEqual(manifest["contrasts"], [["B", "B+W6"], ["B", "A+B"], ["B+W6", "A+B"]])
            text = report(manifest, runs, timeout)
            self.assertIn("| `A+B` | 54 | 2 / 0 / 0 / 0 | 2/2 |", text)
            self.assertIn("| `B` → `A+B` | +50.0 |", text)
            self.assertIn("| full Table 1 | 2 | 2 | 2 |", text)
            self.assertIn("Seeds 201–202 (2)", text)

            for field in ("phase", "plan", "workers", "nvars", "nclauses"):
                with self.subTest(field=field):
                    altered = base / "altered.csv"
                    with altered.open("w", newline="") as stream:
                        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                        writer.writeheader()
                        writer.writerow({**rows[0], field: "mismatch"})
                        writer.writerows(rows[1:])
                    with self.assertRaisesRegex(ValueError, field):
                        read_batch(out / "manifest.json", altered)

            other = base / "unsat"
            args = [str(other), "--plan", "w5-holdout", "--seeds", "201", "205", "299", *common]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_followup_main(args), 1)
            text = report(*read_batch(other / "manifest.json", other / "runs.csv"))
            self.assertIn("Seeds 201, 205, 299 (3)", text)
            self.assertIn("1 / 1 / 1 / 0", text)


if __name__ == "__main__":
    unittest.main()
