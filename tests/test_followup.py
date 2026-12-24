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
    CONTROL_SETS, condition_holds, message_values, AC_REST, ALL_PLANS, BC_REST, PRIOR_SEEDS, V2_PLANS,
    ATOMS, C_STEPS, E4_COPIES, PLANS, W5_CONDITION, pair_evidence, parse_variant, path_class,
    rule_passes, table1, validate_variants, verify_variant_batch, violated_atoms, w5_table,
    write_variant_batch,
)
from scripts.run_followup import main as run_followup_main
from scripts.step4_carry import TABLE1_E4, TABLE1_W5, analyse, runs, sigma1, summary
from scripts.summarize_followup import (
    control_section, paired_family, paired_table, path_event, read_batch, report, report_v2,
)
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
            self.assertFalse({"primary_contrasts", "python_version"} & set(manifest))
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

            with redirect_stderr(io.StringIO()):
                for seed in ("150", "250"):
                    with self.subTest(seed=seed), self.assertRaises(SystemExit) as guard:
                        run_followup_main([str(base / f"bc-{seed}"), "--plan", "ablation-bc", "--seeds", seed, *common])
                    self.assertNotEqual(guard.exception.code, 0)

            v2 = base / "ac"
            args = [str(v2), "--plan", "ablation-ac", "--variants", "A", "A+C", "--seeds", "301", "302", *common]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_followup_main(args), 0)
            manifest, runs, timeout = read_batch(v2 / "manifest.json", v2 / "runs.csv")
            self.assertEqual(manifest["source"], "docs/followups/round2/FOLLOWUP_P2_ABLATION.md")
            self.assertEqual(manifest["primary_contrasts"], [])
            self.assertEqual(manifest["replication_contrasts"], [["r1", "A", "A+C"]])
            self.assertEqual(manifest["path_events"], ["table1_full", "no_e4_slash"])
            self.assertIn("python_version", manifest)
            text = report_v2(manifest, runs, timeout, resamples=200, permutations=200)
            self.assertIn("# Round 2 batch `ablation-ac`", text)
            self.assertIn("Family `ablation-ac-rep:table1_full` (m = 1)", text)

            bridge = base / "bridge"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_followup_main([str(bridge), "--plan", "kissat-bridge", "--seeds", "101", *common]), 0)
            manifest = json.loads((bridge / "manifest.json").read_text())
            self.assertEqual(manifest["primary_contrasts"], [["m5", "B", "B+Cs9+Cs10"]])
            self.assertEqual(manifest["source"], "docs/followups/round2/FOLLOWUP_P1_CADICAL.md")


class RoundTwoPlanTests(unittest.TestCase):
    """Round 2 plans of docs/followups/round2/FOLLOWUP_P2_ABLATION.md §2 and §3."""

    def test_round_one_registry_is_unchanged(self):
        self.assertEqual(set(PLANS), {"w5-holdout", "b-decomposition", "c-context", "c-random"})
        self.assertFalse(set(PLANS) & set(V2_PLANS))
        self.assertEqual(ALL_PLANS, {**PLANS, **V2_PLANS})

    def test_plans_are_valid(self):
        for name, plan in V2_PLANS.items():
            variants = set(validate_variants(list(plan["variants"])))
            ids = []
            for field in ("replication_contrasts", "primary_contrasts", "secondary_contrasts", "interaction_contrasts"):
                for cid, *changes in plan.get(field, ()):
                    ids.append(cid)
                    names = set(changes) if field != "interaction_contrasts" else set(changes[0]) | set(changes[1])
                    self.assertTrue(names <= variants, (name, cid))
            self.assertEqual(len(ids), len(set(ids)), name)
            for _, before, after in plan.get("path_contrasts", ()):
                self.assertTrue({before, after} <= variants)
            self.assertFalse(set(plan["default_seeds"]) & set(plan["disjoint_from"]), name)
            for variant in plan["rule_variants"]:
                self.assertFalse(parse_variant(variant) & {f"C{k}" for k in W5_CONDITION.values()})
        self.assertEqual(V2_PLANS["ablation-bc"]["disjoint_from"], tuple(range(101, 301)))
        self.assertEqual(PRIOR_SEEDS, tuple(range(101, 301)))
        self.assertEqual(V2_PLANS["kissat-bridge"]["default_seeds"], tuple(range(101, 201)))
        self.assertEqual(V2_PLANS["kissat-bridge"]["disjoint_from"], ())
        self.assertEqual(len(V2_PLANS["ablation-bc"]["variants"]) + len(V2_PLANS["ablation-ac"]["variants"]), 12)
        self.assertEqual(parse_variant(BC_REST), parse_variant("B+C") - parse_variant("Cs9+Cs10"))
        self.assertEqual(parse_variant(AC_REST), parse_variant("A+C") - parse_variant("Cs5"))

    def test_clause_counts_and_known_witnesses(self):
        expected = {
            "B": 151706, "B+Cs9+Cs10": 151710, "B+C": 151820, BC_REST: 151816, "B+Cs9": 151708,
            "B+Cs10": 151708, f"{BC_REST}+Cs10": 151818, f"{BC_REST}+Cs9": 151818,
            "A": 150554, "A+Cs5": 150608, "A+C": 150668, AC_REST: 150614,
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_batch(root / "formal")
            write_variant_batch(root / "v2", list(expected))
            _mapping, mapping_sha, _base, _hashes, nclauses = verify_variant_batch(root / "v2", list(expected))
            self.assertEqual(mapping_sha, FORMAL_MAPPING_SHA)
            self.assertEqual(nclauses, expected)
            full = clauses(root / "formal" / "abc-111.cnf", 3)
            for name in expected:
                # Every variant is a subset of 111, which both literature pairs satisfy.
                self.assertFalse(clauses(root / "v2" / f"{name}.cnf", 4) - full, name)


def fake_run(seconds, *, success=True, deviations="", table1=None):
    return dict(status="SAT" if success else "TIMEOUT", seconds=seconds, success=success,
                par2=seconds if success else 600, deviations=deviations,
                table1_match=("yes" if not deviations else "no") if table1 is None else table1,
                conflicts="10", delta_w="0")


def fake_manifest(plan, seeds):
    fields = {k: [list(r) for r in v] if k.endswith("contrasts") and k != "interaction_contrasts" else v
              for k, v in V2_PLANS[plan].items()}
    fields["interaction_contrasts"] = [[c, list(a), list(b)] for c, a, b in fields.get("interaction_contrasts", [])]
    return dict(fields, plan=plan, seeds=list(seeds), variants={v: [] for v in V2_PLANS[plan]["variants"]},
                rule_variants=[], source=V2_PLANS[plan]["source"], timeout_seconds=300, workers=12,
                solver_version="4.0.4", solver_options=[], git_revision="deadbeef",
                environment=dict(cpu="test", os="test"), python_version="3.12.0")


class RoundTwoReportTests(unittest.TestCase):
    def test_path_events(self):
        row = fake_run(1.0, deviations="e4;f5;g6;h7")
        self.assertFalse(path_event(row, "table1_full"))
        self.assertFalse(path_event(row, "no_e4_slash"))
        self.assertTrue(path_event(row, "w457_zero"))
        self.assertFalse(path_event(fake_run(1.0, deviations="W6;W7"), "w457_zero"))
        self.assertFalse(path_event(fake_run(300.0, success=False), "w457_zero"))
        with self.assertRaises(ValueError):
            path_event(row, "other")

    def bc_runs(self, seeds, fast):
        runs = {}
        for i, seed in enumerate(seeds):
            jitter = (i % 5) * 0.1
            for name in V2_PLANS["ablation-bc"]["variants"]:
                seconds = 4.0 + jitter
                if name in fast:
                    seconds = 1.5 + jitter * 0.5
                deviations = "W4;W5;W6;W7;W8" if name in ("B", "B+Cs9", "B+Cs10", "B+Cs9+Cs10") else "W6;W8"
                runs[name, seed] = fake_run(seconds, deviations=deviations)
        return runs

    def test_replication_gate_and_labels(self):
        seeds = range(301, 341)
        manifest = fake_manifest("ablation-bc", seeds)
        fast = {"B+C", "B+Cs9+Cs10", f"{BC_REST}+Cs9", f"{BC_REST}+Cs10", "B+Cs9", "B+Cs10"}
        text = report_v2(manifest, self.bc_runs(seeds, fast), 300, resamples=300, permutations=300)
        self.assertIn("Replication gate: **passed**", text)
        self.assertIn("Family `ablation-bc-primary`", text)
        self.assertIn("Family `ablation-bc-path` (m = 1)", text)
        self.assertIn("Family `ablation-bc-sub`", text)
        self.assertIn("`B+C\\Cs9+Cs10`", text)
        lines = {line.split(" | ")[0][2:]: line for line in text.splitlines() if line.startswith("| c")}
        # c1: B -> B+C\Cs9+Cs10 is unchanged; c2 and c3 speed up by more than 10 %.
        self.assertIn("| −", lines["c2"])
        self.assertIn("| 0b |", lines["c1"])
        self.assertIn("| 0 / 0 / 40 (1.0000)", lines["c1"])
        # Path: B+C\Cs9+Cs10 locks W4, W5 and W7 on every seed.
        self.assertIn("| p1 | `B` → `B+C\\Cs9+Cs10` | 0 → 40 | +100.0 | 0 / 40 |", text)
        self.assertIn("| n/a |", text)  # the c2 − r2 interaction has no relative scale

        slow = report_v2(manifest, self.bc_runs(seeds, set()), 300, resamples=300, permutations=300)
        self.assertIn("Replication gate: **not passed**", slow)
        self.assertIn("read this family as descriptive only", slow)
        self.assertIn("degenerate", slow)

    def test_asymmetry_flag_prints_without_a_skewness(self):
        """A censoring-rate gap flags the row even when the differences have no spread."""
        seeds = range(101, 111)
        manifest = fake_manifest("kissat-bridge", seeds)
        runs = {}
        for seed in seeds:
            runs["B", seed] = fake_run(300.0, success=False)
            runs["B+Cs9+Cs10", seed] = fake_run(1.5)
        items = paired_family(manifest, runs, 300, "kissat-bridge-primary", "par2",
                              manifest["primary_contrasts"], resamples=50, permutations=50)
        self.assertEqual([item["id"] for item in items], ["m5"])  # M5 is the within-solver change
        self.assertIsNone(items[0]["diag"]["skewness"])
        self.assertTrue(items[0]["diag"]["asymmetry_flag"])
        self.assertIn("| — ⚑ | 10 / 0 |", paired_table(items))

    def test_requires_round_two_manifest(self):
        with self.assertRaises(ValueError):
            report_v2({"plan": "c-context"}, {}, 300)


if __name__ == "__main__":
    unittest.main()
