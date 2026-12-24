"""Unit tests for the Round 2 shared statistics module (S0).

The numbered tests cover the seven required items of FOLLOWUP_V2_PLAN.md §4.1.
"""

from itertools import combinations, product
from math import comb, exp
from pathlib import Path
import random
from statistics import mean
import unittest

from scripts import stats_v2 as s
from scripts.summarize_experiment import factorial_effects, read_manifest, read_runs
from scripts.summarize_followup import bootstrap_ci, read_batch

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / "docs" / "experiments" / "formal"
FOLLOWUPS = ROOT / "docs" / "experiments" / "followups"


class RoundOneBootstrapTest(unittest.TestCase):
    """Item 1: bit-for-bit agreement with summarize_followup.bootstrap_ci."""

    def test_matches_round_one_intervals(self):
        checked = 0
        for batch in ("w5-holdout", "b-decomposition", "c-context", "c-random"):
            manifest, runs, _ = read_batch(FOLLOWUPS / batch / "manifest.json", FOLLOWUPS / batch / "runs.csv")
            seeds = manifest["seeds"]
            for before, after in manifest["contrasts"]:
                diffs = [runs[after, x]["par2"] - runs[before, x]["par2"] for x in seeds]
                self.assertEqual(s.paired_bootstrap_ci(diffs, label=None, resamples=5000), bootstrap_ci(diffs))
                checked += 1
        self.assertGreaterEqual(checked, 4)

    def test_label_derives_an_independent_stream(self):
        diffs = [float(i % 7 - 3) for i in range(40)]
        self.assertNotEqual(s.paired_bootstrap_ci(diffs, label="x", resamples=500),
                            s.paired_bootstrap_ci(diffs, label="y", resamples=500))
        self.assertEqual(s.paired_bootstrap_ci(diffs, label="x", resamples=500),
                         s.paired_bootstrap_ci(diffs, label="x", resamples=500))


class ExactEnumerationTest(unittest.TestCase):
    """Item 2: Monte Carlo p-values converge to exact enumeration at small n."""

    def test_sign_flip(self):
        diffs = [3.0, -1.0, 2.5, 4.0, -0.5, 1.5, 2.0, -2.0, 3.5, 0.5]
        total = sum(diffs)
        hits = sum(abs(sum(d if sign else -d for d, sign in zip(diffs, signs))) >= abs(total) - s.FLOAT_TOL
                   for signs in product((True, False), repeat=len(diffs)))
        exact = hits / 2 ** len(diffs)
        result = s.paired_sign_flip_pvalue(diffs, permutations=40000, label="enum")
        self.assertAlmostEqual(result["pvalue"], exact, delta=0.005)

    def test_studentized_permutation(self):
        a = [1.0, 2.5, 3.0, 4.5, 6.0]
        b = [3.5, 5.0, 6.5, 7.0, 9.5]
        _, t_obs = s._welch_t(a, b)
        pooled = a + b
        splits = list(combinations(range(10), 5))
        hits = 0
        for chosen in splits:
            left = [pooled[i] for i in chosen]
            right = [pooled[i] for i in range(10) if i not in chosen]
            hits += abs(s._welch_t(left, right)[1]) >= abs(t_obs) - s.FLOAT_TOL
        exact = hits / len(splits)
        result = s.studentized_permutation_pvalue(a, b, permutations=40000, label="enum")
        self.assertAlmostEqual(result["pvalue"], exact, delta=0.006)


class AsymmetricDifferencesTest(unittest.TestCase):
    """Item 3: zero mean, strong skew: sign-flip over-rejects, bootstrap-t does not.

    d = +9 with probability 0.1 and −1 otherwise (E[d] = 0), n = 20. In a
    preliminary run with 400 replicates and 999 draws, sign-flip rejected
    10.8 % at α = 0.05 and bootstrap-t 0.8 %. At n = 100 the two were close
    (3.5 % and 3.0 %), and for centred lognormal(0, 1.5) differences both
    over-rejected (13.5 % and 10 %): the bootstrap-t advantage is a
    small-sample, not a universal, property.
    """

    def test_type_one_error(self):
        rng = random.Random(1)
        replicates, sign_flip, bootstrap = 300, 0, 0
        for k in range(replicates):
            diffs = [9.0 if rng.random() < 0.1 else -1.0 for _ in range(20)]
            sign_flip += s.paired_sign_flip_pvalue(diffs, permutations=499, label=str(k))["pvalue"] < 0.05
            bootstrap += s.paired_studentized_bootstrap_pvalue(diffs, resamples=499, label=str(k))["pvalue"] < 0.05
        self.assertGreater(sign_flip / replicates, 0.08)
        self.assertLess(bootstrap / replicates, 0.05)
        self.assertLess(bootstrap, sign_flip)

    def test_detects_a_shift(self):
        rng = random.Random(2)
        diffs = [rng.gauss(-1.0, 1.0) for _ in range(30)]
        self.assertLess(s.paired_studentized_bootstrap_pvalue(diffs, resamples=2000)["pvalue"], 0.01)
        self.assertLess(s.paired_sign_flip_pvalue(diffs, permutations=2000)["pvalue"], 0.01)


class RestrictedMeanTest(unittest.TestCase):
    """Item 4: under censoring at tau only, KM RMST equals mean capped time."""

    def test_equals_mean_capped_time(self):
        rng = random.Random(3)
        tau = 300.0
        for _ in range(50):
            rows = []
            for _ in range(100):
                seconds = rng.choice([rng.uniform(0, 400), round(rng.uniform(0, 50)), 301.0])
                rows.append({"status": rng.choice(["SAT", "SAT", "TIMEOUT", "UNKNOWN"]), "seconds": seconds})
            capped = s.capped_times(rows, tau)
            events = [r["status"] == "SAT" and r["seconds"] <= tau for r in rows]
            result = s.kaplan_meier_rmst(capped, events, tau)
            self.assertLess(abs(result["rmst"] - sum(capped) / len(capped)), 1e-12)
            self.assertEqual(result["censored_rate"], events.count(False) / len(events))

    def test_curve_and_ties(self):
        result = s.kaplan_meier_rmst([1, 1, 2, 4], [True, False, True, False], 4)
        # S drops to 3/4 at t=1; the censored tie leaves after the event; 2 at risk at t=2.
        self.assertEqual(result["survival_curve"], [(0.0, 1.0), (1.0, 0.75), (2.0, 0.375)])
        self.assertAlmostEqual(result["rmst"], 1 + 0.75 + 0.375 * 2)

    def test_late_sat_is_censored(self):
        rows = [{"status": "SAT", "seconds": 301.0}, {"status": "SAT", "seconds": 10.0}]
        self.assertEqual(s.capped_times(rows, 300), [300.0, 10.0])
        self.assertEqual(s.par2_times(rows, 300), [600, 10.0])


class DegenerateDataTest(unittest.TestCase):
    """Item 5: degenerate inputs return pvalue=1.0 and degenerate=True."""

    def test_degenerate(self):
        for diffs in ([0.0] * 100, [600.0 - 600.0] * 100):
            for result in (s.paired_studentized_bootstrap_pvalue(diffs, resamples=10),
                           s.paired_sign_flip_pvalue(diffs, permutations=10),
                           s.paired_sign_test_pvalue(diffs)):
                self.assertEqual((result["pvalue"], result["degenerate"]), (1.0, True))
        constant = [-5.0] * 10
        self.assertTrue(s.paired_studentized_bootstrap_pvalue(constant)["degenerate"])
        self.assertEqual(s.mcnemar_exact_pvalue(0, 0), {"b": 0, "c": 0, "pvalue": 1.0, "degenerate": True})
        tied = s.studentized_permutation_pvalue([600.0] * 5, [600.0] * 5, permutations=10)
        self.assertEqual((tied["pvalue"], tied["degenerate"]), (1.0, True))
        self.assertTrue(s.paired_relative_ci([0.0] * 5, [1.0] * 5)["degenerate"])
        self.assertTrue(s.independent_ratio_diff_ci([1.0], [0.0], [1.0], [1.0])["degenerate"])

    def test_no_effective_resample_is_degenerate(self):
        """Spread in the data but none in any resample leaves no reference distribution."""
        result = s.paired_studentized_bootstrap_pvalue([0.0, 1.0], resamples=1)
        self.assertEqual((result["effective_resamples"], result["pvalue"]), (0, 1.0))
        self.assertTrue(result["degenerate"])
        kept = s.paired_studentized_bootstrap_pvalue([0.0, 1.0], resamples=1, label="b")
        self.assertEqual(kept["effective_resamples"], 1)
        self.assertFalse(kept["degenerate"])

    def test_constant_samples_at_different_values_are_degenerate(self):
        """Documented limit: zero spread in both arms is degenerate even when the means differ."""
        apart = s.studentized_permutation_pvalue([600.0] * 100, [300.0] * 100, permutations=10)
        self.assertEqual((apart["diff"], apart["pvalue"], apart["degenerate"]), (300.0, 1.0, True))
        self.assertIsNone(apart["t_obs"])


class FactorialContrastTest(unittest.TestCase):
    """Item 6: per-seed contrasts average to summarize_experiment.factorial_effects."""

    def test_formal_data(self):
        manifest = read_manifest(FORMAL / "manifest.json")
        runs = read_runs(FORMAL / "runs.csv", manifest)
        seeds, timeout = manifest["seeds"], manifest["timeout_seconds"]
        by_seed = {x: {mask: runs[mask, x] for mask in s.CONFIGS} for x in seeds}
        contrasts = s.factorial_seed_contrasts(by_seed, s.CONFIGS, timeout)
        expected = {name: par2 for name, _, par2 in factorial_effects(runs, seeds, timeout)}
        self.assertEqual(len(contrasts), 9)
        for name, par2 in expected.items():
            values = contrasts[name]
            self.assertEqual(len(values), len(seeds))
            self.assertEqual(mean(values), par2)
        y = {m: s.par2_times([runs[m, x] for x in seeds], timeout) for m in s.CONFIGS}
        self.assertEqual(contrasts["rev-B"][0], (y["011"][0] - y["010"][0]) - (y["001"][0] - y["000"][0]))
        self.assertEqual(contrasts["rev-AB"][-1], (y["111"][-1] - y["110"][-1]) - (y["001"][-1] - y["000"][-1]))
        capped = s.factorial_seed_contrasts(by_seed, s.CONFIGS, timeout, metric="capped")
        self.assertTrue(all(abs(v) <= 4 * timeout for v in capped["A × B × C"]))

    def test_named_cells(self):
        names = {"000": "none", "001": "C", "010": "B", "011": "B+C",
                 "100": "A", "101": "A+C", "110": "A+B", "111": "A+B+C"}
        cells = {name: {"status": "SAT", "seconds": float(i)} for i, name in enumerate(names.values())}
        contrasts = s.factorial_seed_contrasts({101: cells}, names, 300)
        self.assertEqual(contrasts["A"], [4.0])  # each A=1 cell is 4 s slower than its A=0 partner
        self.assertEqual(contrasts["rev-B"], [0.0])
        with self.assertRaises(ValueError):
            s.factorial_seed_contrasts({101: {"none": cells["none"]}}, names, 300)


class SeedOrderInvarianceTest(unittest.TestCase):
    """Item 7: cross-solver functions ignore the seed order of either sample."""

    def test_shuffling_one_sample(self):
        rng = random.Random(4)
        a = [rng.uniform(1, 600) for _ in range(30)]
        b = [rng.uniform(1, 600) for _ in range(30)]
        den_a = [rng.uniform(1, 600) for _ in range(30)]
        den_b = [rng.uniform(1, 600) for _ in range(30)]
        order = list(range(30))
        rng.shuffle(order)
        b2, den_b2 = [b[i] for i in order], [den_b[i] for i in order]
        kw = dict(label="P1-D")
        self.assertEqual(s.independent_two_sample_diff_ci(a, b, resamples=500, **kw),
                         s.independent_two_sample_diff_ci(a, b2, resamples=500, **kw))
        self.assertEqual(s.studentized_permutation_pvalue(a, b, permutations=500, **kw),
                         s.studentized_permutation_pvalue(a, b2, permutations=500, **kw))
        self.assertEqual(s.independent_ratio_diff_ci(a, den_a, b, den_b, resamples=500, **kw),
                         s.independent_ratio_diff_ci(a, den_a, b2, den_b2, resamples=500, **kw))


class ExactTestsTest(unittest.TestCase):
    def test_sign_test(self):
        result = s.paired_sign_test_pvalue([1, 2, 3, -1, 0, 4, 5, 6, 7, 8, 9])
        self.assertEqual((result["n_pos"], result["n_neg"], result["n_tie"]), (9, 1, 1))
        self.assertAlmostEqual(result["pvalue"], 2 * (1 + 10) / 1024)

    def test_mcnemar(self):
        self.assertAlmostEqual(s.mcnemar_exact_pvalue(1, 9)["pvalue"], 2 * 11 / 1024)
        self.assertEqual(s.mcnemar_exact_pvalue(5, 5)["pvalue"], 1.0)

    def test_fisher(self):
        # Fisher's lady tasting tea: [[3, 1], [1, 3]] → 34/70.
        self.assertAlmostEqual(s.fisher_exact_pvalue(3, 1, 1, 3), 34 / 70)
        self.assertAlmostEqual(s.fisher_exact_pvalue(10, 0, 0, 10), 2 / comb(20, 10))
        self.assertEqual(s.fisher_exact_pvalue(2, 2, 2, 2), 1.0)


class HolmTest(unittest.TestCase):
    def test_adjustment(self):
        adjusted = s.holm_adjust([0.01, 0.04, 0.03, 0.5])
        for got, want in zip(adjusted, [0.04, 0.09, 0.09, 0.5]):
            self.assertAlmostEqual(got, want)
        self.assertEqual(s.holm_adjust([0.6, 0.7]), [1.0, 1.0])
        self.assertEqual(s.holm_adjust([0.2]), [0.2])


class ClassifyEffectTest(unittest.TestCase):
    def classify(self, rel, ci, primary, sensitivity=None, **kw):
        sensitivity = primary if sensitivity is None else sensitivity
        return s.classify_effect(delta=rel, rel_delta=rel, rel_ci95=ci,
                                 p_adj_primary=primary, p_adj_sensitivity=sensitivity, **kw)

    def test_labels(self):
        self.assertEqual(self.classify(-0.30, (-0.5, -0.1), 0.001)["label"], "\u2212")
        self.assertEqual(self.classify(0.20, (0.05, 0.4), 0.001)["label"], "+")
        self.assertEqual(self.classify(0.03, (0.01, 0.06), 0.001)["label"], "0a")
        self.assertEqual(self.classify(0.03, (0.01, 0.12), 0.001)["label"], "0a*")
        self.assertEqual(self.classify(0.01, (-0.05, 0.08), 0.4)["label"], "0b")
        self.assertEqual(self.classify(0.01, (-0.2, 0.3), 0.4)["label"], "0c")
        self.assertEqual(self.classify(None, None, 0.001)["label"], "0c")

    def test_robustness(self):
        self.assertEqual(self.classify(-0.3, (-0.5, -0.1), 0.001, 0.002)["robustness"], "robust")
        self.assertEqual(self.classify(-0.3, (-0.5, -0.1), 0.001, 0.2)["robustness"], "divergent")
        self.assertEqual(self.classify(-0.3, (-0.5, 0.1), 0.2, 0.01)["robustness"], "divergent")
        self.assertEqual(self.classify(0.0, (-0.5, 0.5), 0.6, 0.7)["robustness"], "consistent_null")
        self.assertEqual(self.classify(0.0, (-0.5, 0.5), 1.0, degenerate=True)["robustness"], "degenerate")


class DiagnosticsTest(unittest.TestCase):
    def test_skew_and_censoring(self):
        right_skewed = [exp(x / 10) for x in range(50)]
        result = s.difference_diagnostics(right_skewed, censored_before=10, censored_after=10)
        self.assertGreater(result["skewness"], s.ASYMMETRY_SKEWNESS)
        self.assertTrue(result["asymmetry_flag"])
        symmetric = s.difference_diagnostics([-2.0, -1.0, 0.0, 1.0, 2.0], censored_before=0, censored_after=2)
        self.assertEqual((symmetric["skewness"], symmetric["zeros"]), (0.0, 1))
        self.assertTrue(symmetric["asymmetry_flag"])  # 40 % vs 0 % censored
        self.assertIsNone(s.difference_diagnostics([1.0, 1.0, 1.0])["skewness"])

    def test_derive_seed(self):
        self.assertEqual(s.derive_seed(256, "a"), s.derive_seed(256, "a"))
        self.assertNotEqual(s.derive_seed(256, "a"), s.derive_seed(257, "a"))
        self.assertLess(s.derive_seed(256, "a"), 2 ** 64)

    def test_relative_ci(self):
        before = [100.0 + i for i in range(20)]
        after = [80.0 + i for i in range(20)]
        result = s.paired_relative_ci(before, after, resamples=1000)
        self.assertAlmostEqual(result["rel_delta"], -20 / 109.5)
        lo, hi = result["ci95"]
        self.assertLess(lo, result["rel_delta"])
        self.assertGreater(hi, result["rel_delta"])


if __name__ == "__main__":
    unittest.main()
