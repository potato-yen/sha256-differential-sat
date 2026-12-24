"""Tests for the CaDiCaL runner and reports of Follow-up Round 2 project P1."""

from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import random
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from scripts.followup import write_variant_batch
from scripts.run_cadical_experiment import (
    CADICAL_COMMIT, CADICAL_VERSION, P1_VARIANTS, classify, main as run_main, parse_cadical_stats, status_line,
)
from scripts.summarize_cadical import (
    CROSS_KEYS, FACTORS, MASK_TO_VARIANT, VARIANT_TO_MASK, batch_report, cross_family, cross_report,
    deterministic_variants, read_cadical, seed_label,
)
from scripts.summarize_experiment import CONFIGS

DRIVER = "build/cnf_trace_driver"
TIMEOUT = 300.0

# A real CaDiCaL 2.2.1 tail: statistics after SIGTERM, with the MB resident-set line.
REAL_STDOUT = """c CaDiCaL 2.2.1 Radiant
c
c caught signal 15 (SIGTERM)
c
c --- [ statistics ] ---------------------------------------------------------
c
c chronological:              1271        2.47 %  of conflicts
c conflicts:                 51431    18132.26    per second
c decisions:               1079991   380756.21    per second
c propagations:           12545075        4.42 M  per second
c
c --- [ resources ] ----------------------------------------------------------
c
c total real time since initialization:      2.84    seconds
c maximum resident set size of process:    120.75    MB
c
c raising signal 15 (SIGTERM)
"""


class StatisticsTests(unittest.TestCase):
    def test_real_stdout_sample(self):
        stats = parse_cadical_stats(REAL_STDOUT)
        self.assertEqual(stats, {"conflicts": 51431, "decisions": 1079991, "propagations": 12545075,
                                 "max_rss_bytes": round(120.75 * 1024 * 1024)})
        self.assertIsNone(status_line(REAL_STDOUT))

    def test_missing_values_stay_empty(self):
        self.assertEqual(parse_cadical_stats("c conflicts:  7\n"),
                         {"conflicts": 7, "decisions": "", "propagations": "", "max_rss_bytes": ""})

    def test_status_line_and_classification(self):
        sat = "c x\ns SATISFIABLE\nv 1 0\n"
        self.assertEqual(status_line(sat), "SATISFIABLE")
        self.assertEqual(classify(10, sat, False, 1.0, TIMEOUT), "SAT")
        self.assertEqual(classify(20, "s UNSATISFIABLE\n", False, 1.0, TIMEOUT), "UNSAT")
        self.assertEqual(classify(0, "s UNKNOWN\n", False, 1.0, TIMEOUT), "UNKNOWN")
        # CaDiCaL catches SIGTERM, prints statistics and re-raises: exit code 143 (not a signal
        # death) with no status line is still a timeout, and so is a normal exit code.
        self.assertEqual(classify(143, REAL_STDOUT, True, TIMEOUT, TIMEOUT), "TIMEOUT")
        self.assertEqual(classify(0, REAL_STDOUT, False, TIMEOUT, TIMEOUT), "TIMEOUT")
        self.assertEqual(classify(10, sat, False, TIMEOUT, TIMEOUT), "SAT")
        # A status line wins over the clock and over the signal: a SAT that raced the terminate is
        # still decoded, verified and scored as a Late SAT, and a surprise UNSAT stays visible.
        self.assertEqual(classify(10, sat, True, TIMEOUT, TIMEOUT), "SAT")
        self.assertEqual(classify(20, "s UNSATISFIABLE\n", True, TIMEOUT, TIMEOUT), "UNSAT")
        # A conflict budget stops CaDiCaL with exit 0 and no status line at all.
        budget_out = "c conflicts: 5000\nc exit 0\n"
        self.assertEqual(classify(0, budget_out, False, 1.0, TIMEOUT, budget=True), "UNKNOWN")
        with self.assertRaises(ValueError):
            classify(0, budget_out, False, 1.0, TIMEOUT)
        for args in ((1, "c nothing\n", False, 1.0), (10, "s UNSATISFIABLE\n", False, 1.0)):
            with self.assertRaises(ValueError):
                classify(*args, TIMEOUT)


def fake_cadical(path, witness_path, *, timeout_seed=None, unsat_seed=None, error_seed=None):
    """A stand-in CaDiCaL: SAT with the given witness, or UNKNOWN / UNSAT / a broken result."""
    path.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, sys, time\n"
        f"if '--version' in sys.argv:\n    print({CADICAL_VERSION!r}); raise SystemExit(0)\n"
        "seed = int(next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--seed=')))\n"
        "stats = 'c conflicts: %d\\nc decisions: %d\\nc propagations: 9\\n' % (seed * 3, seed * 5)\n"
        "stats += 'c maximum resident set size of process:    120.75    MB\\n'\n"
        f"if seed == {error_seed!r}:\n    print('s SATISFIABLE'); print('v 1 0'); raise SystemExit(10)\n"
        f"if seed == {unsat_seed!r}:\n    print('s UNSATISFIABLE'); print(stats); raise SystemExit(20)\n"
        f"if seed == {timeout_seed!r}:\n"
        "    time.sleep(30); print('s UNKNOWN'); raise SystemExit(0)\n"
        f"sys.stdout.write(pathlib.Path({str(witness_path)!r}).read_text() + stats)\n"
        "raise SystemExit(10)\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        raw = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        left, right = bytes.fromhex(raw[0]), bytes.fromhex(raw[1])
        probe = cls.root / "probe"
        write_variant_batch(probe, ["none"])
        mapping = json.loads((probe / "mapping.json").read_text())
        assignment = {}
        for name, block in (("M1", left), ("M2", right)):
            for w, bits in enumerate(mapping["messages"][name]["W"][:16]):
                word = int.from_bytes(block[4 * w:4 * w + 4], "big")
                for i, lit in enumerate(bits):
                    assignment[lit] = bool((word >> i) & 1)
        literals = [v if value else -v for v, value in sorted(assignment.items())]
        cls.witness = cls.root / "witness.txt"
        cls.witness.write_text("s SATISFIABLE\nv " + " ".join(map(str, literals)) + " 0\n")

    def common(self, fake):
        return ["--timeout", "5", "--workers", "2", "--git-revision", "deadbeef",
                "--cadical", str(fake), "--trace-driver", DRIVER]

    def test_version_and_commit_are_locked(self):
        bad = self.root / "bad-cadical"
        bad.write_text("#!/bin/sh\necho 2.1.0\n")
        bad.chmod(bad.stat().st_mode | stat.S_IEXEC)
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            run_main([str(self.root / "v"), "--phase", "pilot", "--seeds", "1", *self.common(bad)])
        self.assertIn(f"expected CaDiCaL {CADICAL_VERSION}", err.getvalue())
        # The real build is not a git checkout here, so the commit check must also bite.
        fake = fake_cadical(self.root / "fake-cadical", self.witness)
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            run_main([str(self.root / "c"), "--phase", "pilot", "--seeds", "1", *self.common(fake)])
        self.assertIn(f"expected CaDiCaL commit {CADICAL_COMMIT}", err.getvalue())

    def test_cli_guards(self):
        fake = fake_cadical(self.root / "fake-cadical", self.witness)
        cases = [
            (["--phase", "pilot", "--seeds", "1", "1"], "distinct"),
            (["--phase", "pilot", "--seeds", "1", "--shard-seeds", "1", "1"], "distinct"),
            (["--phase", "pilot", "--solver-option", "--seed=3"], "--seed"),
            (["--phase", "pilot", "--conflict-limit", "0"], "positive"),
            (["--phase", "pilot", "--workers", "0"], "positive"),
        ]
        for extra, expected in cases:
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                run_main([str(self.root / "guard"), *self.common(fake), *extra])
            self.assertIn(expected, err.getvalue())

    def test_batch_resume_shard_and_reporting(self):
        fake = fake_cadical(self.root / "fake-cadical", self.witness, timeout_seed=4, error_seed=5)
        commit = {"solver_commit": CADICAL_COMMIT, "solver_compiler": "fake", "solver_build_flags": "-O3"}
        with mock.patch("scripts.run_cadical_experiment.solver_build", return_value=commit):
            out = self.root / "batch"
            args = [str(out), "--phase", "pilot", "--variants", "B", "B+C", "--seeds", "1", "2", "3",
                    *self.common(fake)]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_main(args), 0)
                first = (out / "runs.csv").read_bytes()
                self.assertEqual(run_main(args), 0)          # resume changes nothing
            self.assertEqual((out / "runs.csv").read_bytes(), first)
            rows = list(csv.DictReader(io.StringIO(first.decode())))
            self.assertEqual(len(rows), 6)
            self.assertTrue(all(r["status"] == "SAT" and r["verified"] == "yes" for r in rows))
            self.assertTrue(all(r["table1_match"] == "yes" for r in rows))
            self.assertEqual({int(r["max_rss_bytes"]) for r in rows}, {round(120.75 * 1024 * 1024)})

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run_main([str(out), "--phase", "pilot", "--variants", "B", "--seeds", "1", *self.common(fake)])

            # A timeout keeps its statistics; a witness that decodes to nothing is an ERROR.
            bad = self.root / "bad"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_main([str(bad), "--phase", "pilot", "--variants", "B", "--seeds", "4", "5",
                                           "--timeout", "1", *self.common(fake)[2:]]), 1)
            with (bad / "runs.csv").open(newline="", encoding="utf-8") as stream:
                rows = {int(r["seed"]): r for r in csv.DictReader(stream)}
            self.assertEqual(rows[4]["status"], "TIMEOUT")
            self.assertEqual(rows[5]["status"], "ERROR")
            self.assertTrue(rows[5]["error"])

            # Sharding: two machines run disjoint seeds of the same plan and the shards combine.
            shards = []
            for index, seeds in enumerate((["1", "2"], ["3"])):
                shard = self.root / f"shard{index}"
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(run_main([str(shard), "--phase", "pilot", "--variants", "B", "B+C",
                                               "--seeds", "1", "2", "3", "--shard-seeds", *seeds,
                                               *self.common(fake)]), 0)
                shards.append(shard)
            manifest, runs, timeout = read_cadical(shards[0] / "manifest.json", shards[0] / "runs.csv",
                                                   [(shards[1] / "manifest.json", shards[1] / "runs.csv")])
            self.assertEqual(len(runs), 6)
            self.assertEqual(timeout, 5.0)
            text = batch_report(manifest, runs, timeout, resamples=200, permutations=200)
            self.assertIn("Seed diagnostics (decision D5)", text)
            self.assertIn("Distinct conflicts", text)
            self.assertIn("| `B` | 3 | 3 | 3 | 1 | 1 / 3 |", text)  # one witness, three seeds
            self.assertIn("CaDiCaL pilot batch", text)

            # Every row must also match its own shard manifest, field by field.
            for field, value in (("workers", "99"), ("nvars", "1"), ("nclauses", "1"), ("plan", "followup")):
                tampered = self.root / f"tampered-{field}"
                shutil.copytree(shards[0], tampered)
                rows = (tampered / "runs.csv").read_text(encoding="utf-8").splitlines()
                header = rows[0].split(",")
                body = rows[1].split(",")
                body[header.index(field)] = value
                (tampered / "runs.csv").write_text("\n".join([rows[0], ",".join(body), *rows[2:]]) + "\n",
                                                   encoding="utf-8")
                with self.subTest(field=field), self.assertRaises(ValueError) as caught:
                    read_cadical(tampered / "manifest.json", tampered / "runs.csv",
                                 [(shards[1] / "manifest.json", shards[1] / "runs.csv")])
                self.assertIn(field, str(caught.exception))

            diag = self.root / "diag"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_main([str(diag), "--phase", "diagnostic", "--variants", "B", "--seeds", "1", "2",
                                           "--conflict-limit", "5000", *self.common(fake)]), 0)
            self.assertEqual(json.loads((diag / "manifest.json").read_text())["solver_options"], ["-c", "5000"])
            for extra in (["--phase", "pilot", "--conflict-limit", "5000"], ["--phase", "diagnostic"]):
                with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                    run_main([str(self.root / "mix"), *extra, "--variants", "B", *self.common(fake)])
                self.assertIn("--conflict-limit is required for, and only for", err.getvalue())


def formal_manifest():
    return dict(plan="cadical", phase="formal", timeout_seconds=300, workers=12, solver_version="2.2.1",
                solver_commit=CADICAL_COMMIT, solver_compiler="g++", solver_build_flags="-O3",
                solver_options=[], git_revision="deadbeef", environment=dict(cpu="test", os="test"),
                python_version="3.12.0", source="docs/followups/round2/FOLLOWUP_P1_CADICAL.md",
                variants={n: [] for n in [*VARIANT_TO_MASK, "B+Cs9+Cs10"]})


def fake_row(seconds, timeout, *, success=True, deviations="", conflicts="10"):
    return dict(status="SAT" if success else "TIMEOUT", seconds=seconds, success=success,
                par2=seconds if success else 2 * timeout, deviations=deviations, conflicts=conflicts,
                decisions="11", propagations="12", max_rss_bytes="1000", delta_w="0",
                table1_match="yes" if not deviations else "no", m1_hex="aa", m2_hex="bb",
                group_c_m1_flags="1" * 64, group_c_m2_flags="1" * 64,
                table1_words="18", seed=0)


def synthetic(variants, seeds, timeout, effect, rng):
    runs = {}
    for name in variants:
        for seed in seeds:
            seconds = max(0.01, rng.gauss(effect(name), 2.0))
            row = fake_row(min(seconds, timeout), timeout, success=seconds <= timeout)
            row["seed"] = seed
            runs[name, seed] = row
    return runs


class CrossSolverTests(unittest.TestCase):
    """Family P1-D must treat the two solvers as independent samples."""

    def setUp(self):
        self.timeout = 300.0
        rng = random.Random(7)
        seeds_c, seeds_k = list(range(101, 141)), list(range(101, 141))
        # CaDiCaL: B helps; Kissat: B helps twice as much, so Solver x B is real.
        cad = synthetic([*VARIANT_TO_MASK, "B+Cs9+Cs10"], seeds_c, self.timeout,
                        lambda n: 60 - 20 * ("B" in n) - 3 * n.endswith("Cs10"), rng)
        kis = synthetic(CONFIGS, seeds_k, self.timeout, lambda m: 60 - 40 * (m[1] == "1"), rng)
        bridge = synthetic(["B", "B+Cs9+Cs10"], seeds_k, self.timeout,
                           lambda n: 40 - 3 * n.endswith("Cs10"), rng)
        base = dict(timeout_seconds=300, workers=12, solver_options=[], git_revision="deadbeef",
                    environment=dict(cpu="test", os="test"), python_version="3.12.0",
                    variants={}, source="docs/followups/round2/FOLLOWUP_P1_CADICAL.md")
        self.cad = (dict(base, plan="cadical", phase="formal", seeds=seeds_c, solver_version="2.2.1",
                         solver_commit=CADICAL_COMMIT, solver_compiler="g++", solver_build_flags="-O3",
                         variants={n: [] for n in [*VARIANT_TO_MASK, "B+Cs9+Cs10"]}), cad, self.timeout)
        self.kis = (dict(base, phase="formal", seeds=seeds_k, solver_version="4.0.4"), kis, self.timeout)
        self.bridge = (dict(base, plan="kissat-bridge", phase="followup", seeds=seeds_k,
                            solver_version="4.0.4", variants={"B": [], "B+Cs9+Cs10": []}), bridge, self.timeout)

    def family(self):
        return cross_family(self.cad, self.kis, self.bridge, "par2", resamples=200, permutations=2000)

    def test_seed_order_of_one_solver_does_not_matter(self):
        before = self.family()
        kissat_runs = self.kis[1]
        seeds = self.kis[0]["seeds"]
        shuffled = list(seeds)
        random.Random(3).shuffle(shuffled)
        relabelled = {(name, new): kissat_runs[name, old] for name, old in kissat_runs for new in [
            shuffled[seeds.index(old)]]}
        self.kis = (dict(self.kis[0], seeds=sorted(shuffled)), relabelled, self.timeout)
        after = self.family()
        for a, b in zip(before, after):
            self.assertEqual(a["key"], b["key"])
            self.assertAlmostEqual(a["perm"]["diff"], b["perm"]["diff"], places=12)
            self.assertEqual(a["perm"]["pvalue"], b["perm"]["pvalue"])
            self.assertEqual(a["ci"]["ci95"], b["ci"]["ci95"])
            self.assertEqual(a["p_adj"], b["p_adj"])

    def test_family_covers_eight_contrasts_and_detects_the_planted_difference(self):
        items = {item["key"]: item for item in self.family()}
        self.assertEqual(tuple(items), CROSS_KEYS)
        self.assertEqual(len(CROSS_KEYS), 8)
        self.assertEqual(len(FACTORS), 7)
        self.assertEqual(MASK_TO_VARIANT["010"], "B")
        b = items["B"]
        self.assertGreater(b["perm"]["diff"], 0)          # CaDiCaL's B effect is less negative
        self.assertLess(b["p_adj"], 0.05)
        self.assertGreater(items["A"]["p_adj"], 0.05)     # no A difference was planted

    def test_cross_report_sections(self):
        text = cross_report(self.cad, self.kis, self.bridge, resamples=200, permutations=2000)
        self.assertIn("Family P1-D", text)
        self.assertIn("Solver × (B→B+Cs9+Cs10)", text)
        self.assertIn("Solver × A × B × C", text)
        self.assertIn("RMST(300 s)", text)
        self.assertIn("Kissat bridge", text)
        self.assertIn("| m5 |", text)                    # within one solver this change is M5, not M6
        self.assertIn("not that the", text)              # the no-equivalence caveat
        for key in CROSS_KEYS[:7]:
            self.assertIn(f"Solver × {key} ", text)

    def test_seed_label_keeps_gaps_visible(self):
        self.assertEqual(seed_label([101, 102, 103]), "101–103")
        self.assertEqual(seed_label([101, 103, 104]), "101, 103, 104")
        manifest, runs, timeout = self.cad
        kept = [s for s in manifest["seeds"] if s != 120]
        text = cross_report((dict(manifest, seeds=kept), runs, timeout), self.kis, self.bridge,
                            resamples=50, permutations=200)
        self.assertIn("seeds 101, 102, 103", text)
        self.assertNotIn("seeds 101–140;", text)


class BatchReportTests(unittest.TestCase):
    def test_deterministic_variants_are_named_and_their_contrasts_flagged(self):
        """Decision D5: under locked defaults a fast variant runs one search for every seed."""
        timeout, seeds = 300.0, list(range(101, 111))
        runs = {}
        for name in [*VARIANT_TO_MASK, "B+Cs9+Cs10"]:
            for index, seed in enumerate(seeds):
                # B+C and B+Cs9+Cs10 finish before the first random walk: identical statistics,
                # only the wall clock differs. Every other variant varies with the seed.
                frozen = name in ("B+C", "B+Cs9+Cs10")
                row = fake_row(1.0 + index * 0.1 if frozen else 40.0 + index, timeout,
                               conflicts="1011" if frozen else str(20000 + index))
                row["seed"] = seed
                if not frozen:
                    row["decisions"] = str(500000 + index)
                runs[name, seed] = row
        manifest = dict(formal_manifest(), seeds=seeds)
        self.assertEqual(deterministic_variants(manifest, runs), ["B+C", "B+Cs9+Cs10"])
        # Equal counters but a different witness is not one repeated search.
        other = {**runs, ("B+C", seeds[0]): dict(runs["B+C", seeds[0]], m1_hex="cc")}
        self.assertEqual(deterministic_variants(manifest, other), ["B+Cs9+Cs10"])
        text = batch_report(manifest, runs, timeout, resamples=100, permutations=100)
        self.assertIn("Seed sensitivity of each variant (decision D5)", text)
        self.assertIn("one identical search for all 10 seeds", text)
        self.assertIn("`B+C`, `B+Cs9+Cs10`", text)
        self.assertIn("**both** arms are deterministic (b2)", text)      # B+Cs9+Cs10 → B+C
        self.assertIn("one deterministic arm (a2, a6, b1, x4)", text)

    def test_formal_report_has_every_family(self):
        timeout = 300.0
        rng = random.Random(11)
        seeds = list(range(101, 131))
        runs = synthetic([*VARIANT_TO_MASK, "B+Cs9+Cs10"], seeds, timeout,
                         lambda n: 60 - 20 * ("B" in n) - 3 * n.endswith("Cs10"), rng)
        for seed in seeds:
            runs["B+C", seed]["deviations"] = "W6"
            runs["A+C", seed]["deviations"] = ""
            runs["A", seed]["deviations"] = "e4;f5;g6;h7"
        manifest = dict(plan="cadical", phase="formal", seeds=seeds, timeout_seconds=300, workers=12,
                        solver_version="2.2.1", solver_commit=CADICAL_COMMIT, solver_compiler="g++",
                        solver_build_flags="-O3", solver_options=[], git_revision="deadbeef",
                        environment=dict(cpu="test", os="test"), python_version="3.12.0",
                        source="docs/followups/round2/FOLLOWUP_P1_CADICAL.md",
                        variants={n: [] for n in [*VARIANT_TO_MASK, "B+Cs9+Cs10"]})
        text = batch_report(manifest, runs, timeout, resamples=200, permutations=500)
        for heading in ("Family P1-A:", "Family P1-A′:", "Family P1-B:", "Family P1-C:",
                        "Frozen W5 rule on `A`", "Exploratory edges"):
            self.assertIn(heading, text)
        self.assertIn("`B` (010)", text)
        # The ABC codes appear in the outcomes table; the family tables reuse the frozen
        # change labels of summarize_followup, which name the variants only.
        self.assertIn("| `B+Cs9+Cs10` |", text)
        self.assertIn("| a1 | `none` → `B` |", text)
        self.assertIn("(B→B+C) − (none→C)", text)
        self.assertNotIn("Seed diagnostics", text)       # formal batches do not carry the D5 table
        self.assertIn("capped time", text)


if __name__ == "__main__":
    unittest.main()
