import unittest

from scripts import prepare_dashboard_data as dashboard
from scripts.summarize_experiment import Run


class Metrics(unittest.TestCase):
    def test_denominators_and_late_sat(self):
        hit = Run("SAT", 60, True, True, True, True, 64)
        miss = Run("SAT", 12, True, True, False, False, 30)
        late = Run("SAT", 61, True, True, True, True, 64)
        timeout = Run("TIMEOUT", 60)
        result = dashboard.summary([hit, miss, timeout, late], 60)
        self.assertEqual(result["collision_success_rate"], .5)
        self.assertEqual(result["reference_path_recovery_rate"], .25)
        self.assertEqual(result["conditional_path_conformity"], .5)
        self.assertEqual(result["par2_seconds"], 78)
        self.assertEqual(result["cumulative"], [[12, .25], [60, .5]])
        empty = dashboard.summary([timeout, late], 60)
        self.assertIsNone(empty["conditional_path_conformity"])
        self.assertIsNone(empty["median_seconds"])
        self.assertEqual(empty["reference_path_recovery_rate"], 0)
        self.assertIsNone(empty["solver_all"]["conflicts"]["median"])

    def test_unordered_pairs_and_full_schedule(self):
        def record(messages, last):
            return dict(messages=messages, table1_words=0,
                        xor=dashboard.matrix(lambda i, j: last if i == 17 else "00000000"),
                        hw=dashboard.matrix(lambda i, j: 1),
                        matches=dashboard.matrix(lambda i, j: False))

        records = {1: record(["a", "b"], "00000001"), 2: record(["b", "a"], "00000001"),
                   3: record(["c", "d"], "00000002")}
        data = dashboard.aggregate(records, {s: Run("SAT", s) for s in records})
        self.assertEqual(data["unique_pairs"], 2)
        self.assertEqual(data["pattern_count"], 2)
        self.assertEqual(data["patterns"][0]["seeds"], [1, 2])

    def test_bootstrap(self):
        draws = dashboard.bootstrap(5)
        self.assertEqual(draws, dashboard.bootstrap(5))
        self.assertEqual(dashboard.estimate([7] * 5, draws, False)["ci95"], [7, 7])
        self.assertEqual(dashboard.estimate([-1, 0, 0, 0, 2], draws, False)["rates"],
                         dict(improved=.2, tied=.6, worsened=.2))


class PublishedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = dashboard.literature()
        cls.files = dashboard.prepare("formal", dashboard.load_phase("formal"), cls.reference["xor"])

    def test_pilot_and_literature(self):
        self.assertEqual(len(self.reference["group_c"]), 32)
        self.assertEqual(set(self.reference["pairs"]), {3, 4})
        files = dashboard.prepare("pilot", dashboard.load_phase("pilot"), self.reference["xor"])
        self.assertEqual(sum(x["successes"] for x in files["summary"]["configs"].values()), 29)
        self.assertEqual(files["summary"]["timeout_seconds"], 60)

    def test_formal(self):
        # Task 2a §5.6, independently transcribed from the published report and CSV.
        expected = {
            "000": (92, 8, {48: 90, 52: 1, 57: 1}, 133.355, 77.027, 911831, 20825953.5, 233968700),
            "001": (0, 100, {}, 600, None, 3561308.5, 43956465, 742308553),
            "010": (100, 0, {157: 95, 158: 5}, 3.644, 3.205, 40592, 649567, 8687748),
            "011": (100, 0, {160: 99, 161: 1}, 2.092, 2.135, 18822.5, 419744, 5718050.5),
            "100": (100, 0, {158: 72, 162: 28}, 93.053, 85.295, 1388492, 11909356, 171443842),
            "101": (100, 0, {162: 100}, 83.498, 76.859, 1135906.5, 10038664, 162283769),
            "110": (100, 0, {162: 100}, 4.813, 4.605, 66020, 874636, 11986014),
            "111": (100, 0, {162: 100}, 2.287, 2.167, 23159.5, 435856.5, 5755641.5),
        }
        for mask, (sat, timeout, hist, cost, med, *stats) in expected.items():
            with self.subTest(mask=mask):
                data = self.files["summary"]["configs"][mask]
                self.assertEqual(data["statuses"]["SAT"], sat)
                self.assertEqual(data["statuses"]["TIMEOUT"], timeout)
                self.assertEqual(data["table1_matches"], hist.get(162, 0))
                self.assertEqual(self.files[mask + "/aggregate"]["table1_counts"], hist)
                self.assertEqual(data["output_equal_rate"], 1 if sat else None)
                self.assertEqual(round(data["par2_seconds"], 3), cost)
                self.assertEqual(round(data["median_seconds"], 3) if sat else data["median_seconds"], med)
                for field, value in zip(("conflicts", "decisions", "propagations"), stats):
                    self.assertEqual(data["solver_all"][field], dict(n=100, median=value))
                    self.assertEqual(data["solver_by_status"]["TIMEOUT"][field]["n"], timeout)
                for row in self.files[mask + "/runs"]:
                    self.assertEqual(row["censored"], row["status"] == "TIMEOUT")

    def test_factorial_and_pairs(self):
        data = self.files["comparisons"]
        expected = {"A": (27, -138.860), "B": (27, -224.267), "C": (-23, 113.253),
                    "A × B": (-54, 279.084), "A × C": (46, -238.587),
                    "B × C": (46, -230.585), "A × B × C": (-92, 475.226)}
        for name, (success, cost) in expected.items():
            effect = data["factorial"][name]
            self.assertEqual(effect["success_pp"]["mean"], success)
            self.assertEqual(round(effect["par2_seconds"]["mean"], 3), cost)
        pairs = data["pairs"]
        self.assertEqual(len(pairs), 28)
        self.assertEqual(sum(bool(p["simple_factor"]) for p in pairs.values()), 12)
        for key, count in [("000-010", 99), ("100-110", 100), ("001-011", 100),
                           ("101-111", 100), ("000-100", 50)]:
            self.assertEqual(pairs[key]["par2_seconds"]["counts"],
                             dict(improved=count, worsened=100-count, tied=0))
        index = data["seeds"].index(101)
        self.assertGreater(pairs["000-010"]["par2_seconds"]["differences"][index], 0)
        for mask, seconds in [("000", 3.419), ("010", 3.576)]:
            self.assertEqual(round(self.files[mask + "/runs"][index]["solver_seconds"], 3), seconds)
