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
from unittest import mock

from scripts.check_level0 import (
    CORE_TARGETS, DRAT_VARIANT, STAGE1_OPTIONS, STAGE2_CONFIGS, STAGE2_GATE, bcp_fixpoint, first_fixing,
    gate_verdicts, literal_state, main, probe_report, read_dimacs, run_kissat, target_literals,
)
from scripts.followup import verify_variant_batch, write_variant_batch
from test_cnf import pin_block, propagate

DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")
KISSAT = os.environ.get("KISSAT", "build/kissat-4.0.4/build/kissat")
KISSAT_PROBE = os.environ.get("KISSAT_PROBE", "build/kissat-4.0.4-probe/build/kissat")
HAVE_PROBE = Path(KISSAT_PROBE).is_file()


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


def write_cnf(directory, name, nvars, clauses):
    path = Path(directory) / f"{name}.cnf"
    path.write_text(f"p cnf {nvars} {len(clauses)}\n" + "".join(" ".join(map(str, c)) + " 0\n" for c in clauses))
    return path


def guarded_php(n, first, guard):
    """PHP(n+1, n) on variables first.., every clause extended with guard: forces guard true."""
    var = lambda i, j: first + i * n + j  # noqa: E731
    clauses = [[var(i, j) for j in range(n)] + [guard] for i in range(n + 1)]
    clauses += [[-var(i, j), -var(k, j), guard] for j in range(n) for i in range(n + 1) for k in range(i + 1, n + 1)]
    return clauses


def stage2(*on, extra=()):
    off = {f"--{name}=0" for name in ("preprocesscongruence", "preprocessbackbone", "preprocessweep", "preprocessfactor")}
    switches = [s for s in off if s[2:-2] not in on] + [f"--{name}=1" for name in on]
    return (*STAGE2_GATE, *sorted(switches), *extra)


@unittest.skipUnless(HAVE_PROBE, f"no level-0 probe at {KISSAT_PROBE}; run make build-kissat-probe")
class ProbeControlTests(unittest.TestCase):
    """Synthetic controls 1-6 of plan §4 Step 4 with Kissat counter qualifications."""

    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = scratch.name

    def run_probe(self, name, nvars, clauses, options, lits):
        run = run_kissat(KISSAT_PROBE, write_cnf(self.dir, name, nvars, clauses), options, lits=lits)
        states = {item["elit"]: item for item in run["snapshot"]["lits"]}
        return run, run["stats"], states

    def test_1_negative(self):
        for options in (STAGE1_OPTIONS, STAGE2_GATE):
            _, stats, states = self.run_probe("neg", 3, [[1, 2, 3], [-1, -2, -3]], options, [1, 2, 3])
            self.assertEqual((stats["units"], stats["substituted"], stats["congruent"], stats["decisions"]), (0, 0, 0, 0))
            self.assertEqual({s["direct"] for s in states.values()}, {"unfixed"})

    def test_2_chain_and_python_agree(self):
        clauses = [[1], [-1, 2], [-2, 3], [-4]]
        run, stats, states = self.run_probe("chain", 4, clauses, STAGE1_OPTIONS, [1, 2, 3, 4])
        self.assertEqual(stats["units"], 4)
        self.assertEqual({k: v["direct"] for k, v in states.items()},
                         {1: "fixed_true", 2: "fixed_true", 3: "fixed_true", 4: "fixed_false"})
        python = bcp_fixpoint(4, clauses)["assignment"]
        self.assertEqual({e["elit"] for e in run["events"] if e["event"] == "fixed"},
                         {v if b else -v for v, b in python.items()})
        unsat = run_kissat(KISSAT_PROBE, write_cnf(self.dir, "contra", 2, [[1], [-1, 2], [-2]]), STAGE1_OPTIONS)
        self.assertEqual(unsat["status"], "UNSAT")

    def test_3_unfixed_equivalences(self):
        # x <-> y and u <-> -v with a free ternary clause.
        _, stats, states = self.run_probe("eq", 5, [[-1, 2], [-2, 1], [3, 4], [-3, -4], [1, 3, 5]],
                                          STAGE2_GATE, [1, 2, 3, 4])
        self.assertTrue(stats["substituted"] >= 2 or stats["congruent"] >= 1)
        self.assertEqual(stats["decisions"], 0)
        for x, y in ((1, 2), (3, 4)):
            pair = sorted([states[x]["direct"], states[y]["direct"]])
            self.assertEqual(pair, ["eliminated_via_repr", "unfixed"])
            eliminated = states[x] if states[x]["direct"] != "unfixed" else states[y]
            self.assertEqual(eliminated["resolved"], "unfixed")
        # The u <-> -v pair is recorded with an inverted representative.
        self.assertTrue(states[4]["repr"] == -3 or states[3]["repr"] == -4)

    def test_4a_substitute(self):
        clauses = [[1, 2], [1, -2], [2, 3, -1]]
        _, off, states_off = self.run_probe("sub", 3, clauses, STAGE1_OPTIONS, [1])
        _, on, states_on = self.run_probe("sub", 3, clauses, stage2(), [1])
        self.assertEqual((off["units"], states_off[1]["direct"]), (0, "unfixed"))
        self.assertGreaterEqual(on["units"], 1)
        self.assertEqual((on["decisions"], states_on[1]["direct"]), (0, "fixed_true"))

    def test_4b_sweep(self):
        clauses = [[1, 2, 3], [1, 2, -3], [1, -2, 3], [1, -2, -3]]
        _, off, states_off = self.run_probe("sweep", 3, clauses, stage2(), [1])
        _, on, states_on = self.run_probe("sweep", 3, clauses, stage2("preprocessweep"), [1])
        self.assertEqual((off["units"], states_off[1]["direct"]), (0, "unfixed"))
        self.assertGreaterEqual(on["sweep_units"], 1)
        self.assertEqual((on["decisions"], states_on[1]["direct"]), (0, "fixed_true"))

    def test_4c_congruence_and_backbone(self):
        # g1 = a AND b, g2 = a AND b: congruence closure merges g1 and g2.
        clauses = [[-3, 1], [-3, 2], [3, -1, -2], [-4, 1], [-4, 2], [4, -1, -2], [3, 5], [-4, -5, 1]]
        _, off, states_off = self.run_probe("cong", 5, clauses, stage2(), [3, 4])
        _, on, states_on = self.run_probe("cong", 5, clauses, stage2("preprocesscongruence"), [3, 4])
        self.assertEqual((off["congruent"], states_off[4]["direct"]), (0, "unfixed"))
        self.assertGreaterEqual(on["congruent"], 1)
        self.assertEqual(states_on[4]["direct"], "eliminated_via_repr")
        self.assertEqual(states_on[4]["repr"], 3)
        # Backbone: qualified by its counter only (see the pull request: the final substitute
        # pass already finds the binary failed literals of every backbone gadget tried).
        _, bb, _ = self.run_probe("bb", 4, [[-1, 2], [-1, 3], [-2, -3], [1, 4, 2]], stage2("preprocessbackbone"), [1])
        self.assertGreaterEqual(bb["backbone_computations"], 1)
        self.assertEqual(bb["decisions"], 0)

    def test_5a_representative_fixed_after_substitution(self):
        # Guards g, u are forced false; y <-> g and u <-> -v are substituted first, the guards are
        # fixed afterwards, and y and v resolve through their (signed) representatives.
        n, m = 3, 12
        y, v, g, u = 2 * m + 1, 2 * m + 2, 2 * m + 3, 2 * m + 4
        clauses = guarded_php(n, 1, -g) + guarded_php(n, m + 1, -u) + [[-g, y], [-y, g], [u, v], [-u, -v]]
        run, stats, states = self.run_probe("repr", u, clauses, ("--lucky=0",), [y, v, g, u])
        self.assertGreaterEqual(stats["substituted"], 2)
        order = [e["event"] for e in run["events"]]
        self.assertLess(order.index("substituted"), order.index("fixed"))
        self.assertEqual(states[y]["direct"], "eliminated_via_repr")
        self.assertEqual((states[y]["resolved"], states[v]["resolved"]), ("fixed_false", "fixed_true"))
        self.assertEqual(first_fixing(run["events"], y)["value"], "fixed_false")
        self.assertEqual(first_fixing(run["events"], v)["value"], "fixed_true")

    def test_5b_learned_units_after_conflicts(self):
        n, m = 3, 12
        y, g = 2 * m + 1, 2 * m + 3
        clauses = guarded_php(n, 1, -g) + [[-g, y], [-y, g]]
        run, stats, states = self.run_probe("learn", g, clauses, ("--preprocess=0", "--lucky=0"), [y, g])
        self.assertGreater(stats["conflicts"], 0)
        first = first_fixing(run["events"], g)
        self.assertGreater(first["conflicts"], 0)
        self.assertIn(first["phase"], ("focused", "stable"))
        self.assertEqual((states[g]["direct"], states[y]["direct"]), ("fixed_false", "fixed_false"))

    def test_6_bve(self):
        clauses = [[9, 2, 3], [-9, 4, 5], [6, 7, 8], [-6, -7, -8]]
        _, stats, states = self.run_probe("bve", 9, clauses, ("--fastel=1", "--lucky=0", "--decisions=0"), [9])
        self.assertGreaterEqual(stats["eliminated"], 1)
        self.assertEqual(states[9]["direct"], "eliminated_bve")
        self.assertEqual(states[9]["resolved"], "eliminated_bve")

    def test_inactive_without_log(self):
        run = run_kissat(KISSAT_PROBE, write_cnf(self.dir, "quiet", 3, [[1, 2, 3]]), STAGE2_GATE, probe=False)
        self.assertEqual((run["events"], run["snapshot"]), ([], None))

    def test_configurations_are_well_formed(self):
        self.assertEqual(set(STAGE2_CONFIGS), {"substitute-only", "congruence-only", "backbone-only",
                                               "sweep-only", "default", "sweepcomplete"})
        self.assertNotIn("--probeinit=0", sum(STAGE2_CONFIGS.values(), STAGE2_GATE))


@unittest.skipUnless(HAVE_PROBE and Path(KISSAT).is_file(), "needs the original Kissat and the probe")
class ProbeDriftTests(unittest.TestCase):
    def test_probe_reproduces_original_on_b(self):
        with TemporaryDirectory() as tmp:
            cnf_dir = Path(tmp) / "cnf"
            write_variant_batch(cnf_dir, ["B"])
            targets = target_literals(verify_variant_batch(cnf_dir, ["B"])[0])
            a = run_kissat(KISSAT, cnf_dir / "B.cnf", seed=201, probe=False)
            b = run_kissat(KISSAT_PROBE, cnf_dir / "B.cnf", seed=201, lits=targets.values())
        self.assertEqual(a["status"], "SAT")
        self.assertEqual((a["status"], a["model"], a["stats"]), (b["status"], b["model"], b["stats"]))
        self.assertTrue(b["events"])


class ProbeReportTests(unittest.TestCase):
    """The report tables of the probe stages, on synthetic results."""

    def stage2_entry(self, **counters):
        base = dict(units=1, substituted=2, congruent=3, sweep_units=4, eliminated=0, conflicts=0, decisions=0)
        return dict(status="UNKNOWN", no_search=True, states={t: None for t in CORE_TARGETS},
                    counters={**base, **counters})

    def test_sub_switch_table_shows_the_congruence_counter(self):
        results = {"stage2": {"default": {"B": self.stage2_entry()},
                              "configurations": {"B": {"no-congruence": self.stage2_entry(congruent=0)}}}}
        text = probe_report(results, {})
        self.assertIn("| Variant | Configuration | units | substituted | congruent | sweep_units |", text)
        self.assertIn("| `B` | no-congruence | 1 | 2 | 0 | 4 |", text)

    def test_stage3_conflict_median_averages_an_even_count(self):
        rows = {}
        for seed, conflicts in zip(range(201, 205), (10, 20, 30, 41)):
            rows[seed] = dict(status="SAT",
                              counters=dict(conflicts=conflicts, decisions=1, propagations=2),
                              first={t: dict(conflicts=conflicts, phase="focused") for t in CORE_TARGETS},
                              final={t: None for t in CORE_TARGETS})
        text = probe_report({"stage3": {"B": rows}}, {})
        self.assertIn("| 10 / 25 / 41 |", text)          # not the upper-middle 30


class CommandLineTests(unittest.TestCase):
    def test_writes_manifest_results_and_report(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(out), "--variants", "none", "B+Cs9"]), 0)
            manifest = json.loads((out / "manifest.json").read_text())
            results = json.loads((out / "results.json").read_text())
            self.assertEqual(manifest["variants"], ["none", "B+Cs9"])
            self.assertEqual(set(results["stage1"]), {"none", "B+Cs9"})
            self.assertEqual(set(results["stage1"]["none"]["targets"]), set(manifest["targets"]))
            if HAVE_PROBE:  # Stage 1 is cross-checked against the probe whenever it is built
                self.assertTrue(all(r["agree"] and r["targets_agree"] for r in results["stage1_probe"].values()))
            self.assertIn("| `B+Cs9` |", (out / "report.md").read_text())
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(out)])

    def test_gate_verdicts_cover_every_gate_that_ran(self):
        integrity = dict(commit="a" * 40, clean=True, binary_sha256="b" * 64)
        results = {
            "gates": {
                "original_before": integrity, "original_after": integrity,
                "drift": {"B/201": dict(same_status=True, same_model=True, differing_counters=[])},
                "drat": {201: dict(passed=True)},
            },
            "stage1": {}, "stage1_probe": {"B": dict(agree=True, targets_agree=True, no_search=True)},
        }
        self.assertEqual(gate_verdicts(results), dict(original_unchanged=True, stage1_python_equals_probe=True,
                                                      zero_drift=True, drat_subset=True))
        self.assertEqual(gate_verdicts({"stage1": {}}), {})          # Stage 1 alone gates nothing
        broken = json.loads(json.dumps(results))                     # a dirty tree, a drifting counter, a bad proof
        broken["gates"]["original_after"] = dict(integrity, binary_sha256="c" * 64)
        broken["gates"]["drift"]["B/201"]["differing_counters"] = ["conflicts"]
        broken["gates"]["drat"]["201"]["passed"] = False
        broken["stage1_probe"]["B"]["agree"] = False
        self.assertEqual(set(k for k, v in gate_verdicts(broken).items() if not v),
                         {"original_unchanged", "stage1_python_equals_probe", "zero_drift", "drat_subset"})

    def test_failed_gate_exits_non_zero(self):
        disagreeing = {"none": dict(probe_fixed=1, python_fixed=2, agree=False, no_search=True,
                                    states={}, targets_agree=False)}
        with TemporaryDirectory() as tmp, mock.patch("scripts.check_level0.stage1_probe",
                                                     return_value=disagreeing):
            out = Path(tmp) / "run"
            with redirect_stdout(io.StringIO()) as text, redirect_stderr(io.StringIO()) as err:
                # Any existing path makes main cross-check Stage 1; the probe itself is mocked out.
                self.assertEqual(main([str(out), "--variants", "none", "--kissat-probe", __file__]), 1)
            self.assertIn("Gates failed: stage1_python_equals_probe", text.getvalue())
            self.assertIn("level-0 tool gates failed", err.getvalue())
            self.assertIn("probe `" + " ".join(STAGE1_OPTIONS) + "` on every variant: NO",
                          (out / "report.md").read_text())

    @unittest.skipUnless(HAVE_PROBE, "needs make build-kissat-probe")
    def test_drat_gate_is_skipped_without_its_variant(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            self.assertNotIn(DRAT_VARIANT, ["none"])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(out), "--stages", "2", "--variants", "none",
                                       "--kissat-probe", KISSAT_PROBE, "--kissat", KISSAT]), 0)
            manifest = json.loads((out / "manifest.json").read_text())
            results = json.loads((out / "results.json").read_text())
            self.assertFalse(manifest["drat"]["ran"])
            self.assertNotIn("drat", results["gates"])
            self.assertIn("| `none` | yes |", (out / "report.md").read_text())


if __name__ == "__main__":
    unittest.main()
