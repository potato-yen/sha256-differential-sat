import csv
import json
from pathlib import Path
import shutil
from statistics import mean
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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


class FollowupData(unittest.TestCase):
    archive = dashboard.ROOT / "docs/experiments/followups"

    def test_archived_batches(self):
        files = dashboard.prepare_followups(self.archive)
        index = files["followups/index"]
        self.assertEqual(index["totals"], dict(
            runs=7100, successes=6038, statuses=dict(SAT=6038, UNSAT=0, UNKNOWN=0, TIMEOUT=1062),
            contrasts=64))
        self.assertEqual(index["common"]["seeds"], list(range(201, 301)))
        self.assertEqual(index["bootstrap"], dict(
            seed=256, resamples=5000, multiple_comparison_corrected=False))
        # Table 2 steps behind the 32 approved conditions, in C-driver flag order.
        self.assertEqual(index["group_c_steps"],
                         [4] * 8 + [5] * 14 + [6] + [7] * 4 + [8] * 3 + [9, 10])
        plans = ["w5-holdout", "b-decomposition", "c-context", "c-random"]
        self.assertEqual([item["plan"] for item in index["plans"]], plans)
        self.assertEqual([item["successes"] for item in index["plans"]], [100, 995, 2749, 2194])
        self.assertEqual([item["timeouts"] for item in index["plans"]], [0, 5, 451, 606])
        self.assertEqual(set(files), {f"followups/{name}" for name in ["index", *plans]})

        def check_public_fields(value):
            if isinstance(value, dict):
                self.assertTrue({"phase", "m1_hex", "m2_hex", "messages"}.isdisjoint(value))
                for item in value.values():
                    check_public_fields(item)
            elif isinstance(value, list):
                for item in value:
                    check_public_fields(item)

        check_public_fields(files)
        for name in plans:
            batch = files[f"followups/{name}"]
            self.assertEqual(batch["plan"], name)
            self.assertEqual(batch["scope"], "followup")
            for variant in batch["variants"].values():
                self.assertEqual(variant["n"], 100)
                self.assertEqual(len(variant["status_by_seed"]), 100)
                self.assertEqual(len(variant["par2_by_seed"]), 100)
                self.assertEqual(len(variant["success_by_seed"]), 100)
                self.assertEqual(len(variant["conflicts_by_seed"]), 100)
                self.assertEqual(sum(x is not None for x in variant["conflicts_by_seed"]),
                                 variant["conflicts_n"])
                self.assertEqual(sum(variant["path_classes"].values()), variant["successes"])
                satisfied = variant["group_c_satisfied"]
                self.assertEqual(len(satisfied["conditions"]), 32)
                self.assertEqual(sorted(satisfied["steps"]),
                                 sorted(f"Cs{step}" for step in (4, 5, 6, 7, 8, 9, 10)))
                for count in [*satisfied["conditions"], *satisfied["steps"].values()]:
                    self.assertLessEqual(count, variant["successes"])
                # A step counts only when every condition it lists holds in both messages.
                self.assertLessEqual(satisfied["steps"]["Cs8"], min(satisfied["conditions"][27:30]))
            for contrast in batch["contrasts"]:
                variants = batch["variants"]
                before = variants[contrast["before"]]["par2_by_seed"]
                after = variants[contrast["after"]]["par2_by_seed"]
                self.assertEqual(mean(a - b for a, b in zip(after, before)),
                                 contrast["par2_delta_mean"])

        holdout = files["followups/w5-holdout"]["w5_rules"]["A"]
        self.assertEqual(holdout["classes"], [
            dict(label="full", n=34, pass8=34, pass9=18),
            dict(label="e4_only", n=66, pass8=0, pass9=0),
            dict(label="other", n=0, pass8=0, pass9=0),
        ])
        for field in ("pass_but_deviate", "fail_but_conform", "unclassified"):
            self.assertEqual(holdout[field], 0)

        context = files["followups/c-context"]
        contrast = next(row for row in context["contrasts"] if row["after"] == "B+Cs9+Cs10")
        self.assertEqual(contrast["before"], "B")
        self.assertEqual(round(contrast["par2_delta_mean"], 3), -2.238)
        self.assertEqual([round(x, 3) for x in contrast["par2_ci95"]], [-2.632, -1.876])
        self.assertEqual(contrast["counts"], dict(lower=94, higher=6, tied=0))
        cs4 = context["variants"]["A+Cs4"]
        self.assertEqual((cs4["full_table1"], cs4["successes"]), (22, 99))
        # Report §3(d): without any C clauses, the A+B collisions already satisfy 27 of the
        # 32 conditions in every sample, while all three Cs8 conditions hold together in 10.
        satisfied = context["variants"]["A+B"]["group_c_satisfied"]
        self.assertEqual(sum(count == 100 for count in satisfied["conditions"]), 27)
        self.assertEqual([satisfied["conditions"][k] for k in (9, 21, 27, 28, 29)],
                         [40, 40, 48, 46, 47])
        self.assertEqual(satisfied["steps"],
                         dict(Cs4=100, Cs5=40, Cs6=100, Cs7=100, Cs8=10, Cs9=100, Cs10=100))

        random_controls = files["followups/c-random"]
        group = random_controls["control_groups"][0]
        self.assertEqual(group, dict(background="none", baseline="none", c="C",
                                     controls=["R0", "R1", "R2", "R3", "R4"],
                                     c_rank=None, tied_count=6, all_timeout=True))
        for name in [group["c"], *group["controls"]]:
            variant = random_controls["variants"][name]
            self.assertEqual((variant["par2_seconds"], variant["successes"]), (600, 0))
            self.assertIsNone(variant["median_seconds"])
            self.assertEqual(variant["deviations"], {})
        for name, status in zip(plans[1:], ["SAT", "TIMEOUT", "TIMEOUT"]):
            batch = files[f"followups/{name}"]
            offset = batch["meta"]["seeds"].index(300)
            baseline = batch["variants"]["none"]
            self.assertEqual(baseline["status_by_seed"][offset], status)
            self.assertEqual(baseline["success_by_seed"][offset], status == "SAT")

    def test_followup_invalid_input(self):
        for field, value, error in [
            ("report", "changed", "report"),
            ("verified", "no", "verification"),
            ("working_equal", "no", "verification"),
            ("seed", "301", "manifest"),
            ("solver_seconds", "nan", "solver_seconds"),
            ("group_c_m1_flags", "1", "group_c_m1_flags"),
        ]:
            with self.subTest(field=field), TemporaryDirectory() as tmp:
                root = Path(tmp)
                batch = root / "w5-holdout"
                shutil.copytree(self.archive / batch.name, batch)
                if field == "report":
                    with (batch / "report.md").open("a", encoding="utf-8") as stream:
                        stream.write(value)
                else:
                    path = batch / "runs.csv"
                    with path.open(newline="", encoding="utf-8") as stream:
                        reader = csv.DictReader(stream)
                        rows = list(reader)
                        columns = reader.fieldnames
                    rows[0][field] = value
                    with path.open("w", newline="", encoding="utf-8") as stream:
                        writer = csv.DictWriter(stream, fieldnames=columns)
                        writer.writeheader()
                        writer.writerows(rows)
                with self.assertRaisesRegex(ValueError, error):
                    dashboard.prepare_followups(root)

    def test_invalid_common_environment_prevents_all_writes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / self.archive.relative_to(dashboard.ROOT)
            shutil.copytree(self.archive, archive)
            for path in archive.glob("*/manifest.json"):
                manifest = json.loads(path.read_text(encoding="utf-8"))
                manifest["environment"]["memory_limit_bytes"] = float("inf")
                path.write_text(json.dumps(manifest), encoding="utf-8")
            with patch.object(dashboard, "ROOT", root), \
                    patch.object(dashboard, "load_phase", return_value=({}, {}, {}, {})), \
                    patch.object(dashboard, "literature", return_value={"xor": []}), \
                    patch.object(dashboard, "prepare", return_value={"summary": {}}), \
                    patch.object(dashboard, "atomic_write") as write:
                with self.assertRaisesRegex(ValueError, "environment.*memory_limit_bytes"):
                    dashboard.main()
                write.assert_not_called()

    def test_failed_followup_prevents_all_writes(self):
        with patch.object(dashboard, "load_phase", return_value=({}, {}, {}, {})), \
                patch.object(dashboard, "literature", return_value={"xor": []}), \
                patch.object(dashboard, "prepare", return_value={"summary": {}}), \
                patch.object(dashboard, "prepare_followups", side_effect=ValueError("invalid archive")), \
                patch.object(dashboard, "atomic_write") as write:
            with self.assertRaisesRegex(ValueError, "invalid archive"):
                dashboard.main()
            write.assert_not_called()
