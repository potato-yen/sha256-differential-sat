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

    def test_failed_round2_prevents_all_writes(self):
        with patch.object(dashboard, "load_phase", return_value=({}, {}, {}, {})), \
                patch.object(dashboard, "literature", return_value={"xor": []}), \
                patch.object(dashboard, "prepare", return_value={"summary": {}}), \
                patch.object(dashboard, "prepare_followups", return_value={"followups/index": {}}), \
                patch.object(dashboard, "prepare_round2", side_effect=ValueError("invalid round2")), \
                patch.object(dashboard, "atomic_write") as write:
            with self.assertRaisesRegex(ValueError, "invalid round2"):
                dashboard.main()
            write.assert_not_called()


class Round2Data(unittest.TestCase):
    v2_root = dashboard.ROOT / "docs/experiments/followups-v2"
    formal_dir = dashboard.ROOT / "docs/experiments/formal"
    pilot_dir = dashboard.ROOT / "docs/experiments/pilot"

    @classmethod
    def setUpClass(cls):
        cls.files = dashboard.prepare_round2(cls.v2_root, cls.formal_dir, cls.pilot_dir)

    def test_payload_keys_and_public_fields(self):
        self.assertEqual(
            set(self.files),
            {"round2/index", "round2/cross_solver", "round2/ablation", "round2/propagation"},
        )

        def check_public(value):
            if isinstance(value, dict):
                self.assertTrue({"m1_hex", "m2_hex", "messages"}.isdisjoint(value))
                for item in value.values():
                    check_public(item)
            elif isinstance(value, list):
                for item in value:
                    check_public(item)

        check_public(self.files)
        idx = self.files["round2/index"]
        self.assertEqual(idx["scope"], "round2")
        self.assertEqual(idx["cross_solver"]["cadical_formal_runs"], 900)
        self.assertEqual(idx["cross_solver"]["cadical_formal_successes"], 783)
        self.assertEqual(idx["cross_solver"]["cadical_pilot_runs"], 45)
        self.assertEqual(idx["cross_solver"]["kissat_bridge_runs"], 200)
        self.assertEqual(idx["cross_solver"]["kissat_formal_runs"], 800)
        self.assertEqual(idx["cross_solver"]["deterministic_variants"], ["B+C", "B+Cs9+Cs10"])
        self.assertEqual(idx["ablation"]["total_runs"], 1200)
        self.assertEqual(idx["ablation"]["total_successes"], 1200)
        self.assertTrue(idx["ablation"]["bc"]["replication_gate_passed"])
        self.assertEqual(idx["propagation"]["gates_passed"], 4)
        self.assertEqual(idx["propagation"]["gates_total"], 4)
        self.assertEqual(idx["propagation"]["stage3_runs"], 80)

    def test_cross_solver_numbers_and_d5(self):
        cs = self.files["round2/cross_solver"]
        formal = cs["formal"]
        expected_cadical = {
            "none": (83, 206.236, 0),
            "C": (0, 600.000, 0),
            "B": (100, 7.479, 0),
            "B+C": (100, 0.674, 0),
            "A": (100, 43.297, 30),
            "A+C": (100, 57.865, 100),
            "A+B": (100, 8.511, 100),
            "A+B+C": (100, 2.931, 100),
            "B+Cs9+Cs10": (100, 1.651, 0),
        }
        for name, (wins, par2, full_t1) in expected_cadical.items():
            v = formal["cadical"][name]
            self.assertEqual(v["n"], 100)
            self.assertEqual(v["successes"], wins)
            self.assertEqual(round(v["par2_seconds"], 3), par2)
            self.assertEqual(v["full_table1"], full_t1)

        # Decision D5 deterministic trajectories
        self.assertEqual(formal["deterministic_variants"], ["B+C", "B+Cs9+Cs10"])
        for det in ("B+C", "B+Cs9+Cs10"):
            ss = formal["cadical"][det]["seed_sensitivity"]
            self.assertTrue(ss["is_deterministic"])
            self.assertEqual(ss["distinct_trajectories"], 1)
            self.assertEqual(ss["distinct_witnesses"], 1)
            self.assertEqual(ss["runs"], 100)
        self.assertEqual(formal["deterministic_contrast_impact"]["both_arms"], ["b2"])

        # Family P1-D (cross_solver_comparison.md)
        p1_d = {item["key"]: item for item in formal["families"]["p1_d"]["par2"]}
        expected_diffs = {
            "A": -36.587, "B": 2.317, "C": -14.266,
            "A × B": 75.097, "A × C": 49.602, "B × C": 20.227,
            "A × B × C": -94.805, "Cs9+10": -3.889,
        }
        for key, diff in expected_diffs.items():
            self.assertEqual(round(p1_d[key]["diff"], 3), diff)
            self.assertIn("ratio_diff", p1_d[key])

        # Kissat bridge M5
        bridge_m5 = formal["families"]["p1_b_kissat_bridge"]["par2"][0]
        self.assertEqual(round(bridge_m5["mean"], 3), -1.939)
        self.assertEqual(bridge_m5["label"], "−")
        self.assertEqual(bridge_m5["robustness"], "robust")

        # CaDiCaL W5 rule replication
        self.assertEqual(formal["w5_rule_a"]["classes"], [
            dict(label="full", n=30, pass8=30, pass9=14),
            dict(label="e4_only", n=70, pass8=0, pass9=0),
            dict(label="other", n=0, pass8=0, pass9=0),
        ])

        # Pilot is kept strictly separated
        pilot = cs["pilot"]
        self.assertEqual(cs["meta"]["cadical_pilot"]["seeds"], [1, 2, 3, 4, 5])
        self.assertEqual(cs["meta"]["cadical_pilot"]["timeout_seconds"], 60)
        self.assertEqual(len(pilot["seed_diagnostics"]), 45)
        self.assertEqual(pilot["deterministic_variants"], ["B+C", "B+Cs9+Cs10"])

    def test_ablation_numbers(self):
        ab = self.files["round2/ablation"]
        bc = ab["ablation_bc"]
        self.assertEqual(len(bc["variant_order"]), 8)
        self.assertTrue(bc["replication_gate_passed"])
        bc_prim = {item["id"]: item for item in bc["families"]["primary"]["par2"]}
        self.assertEqual((round(bc_prim["c1"]["mean"], 3), bc_prim["c1"]["label"]), (-0.041, "0c"))
        self.assertEqual((round(bc_prim["c2"]["mean"], 3), bc_prim["c2"]["label"]), (-2.195, "−"))
        self.assertEqual((round(bc_prim["c3"]["mean"], 3), bc_prim["c3"]["label"]), (0.399, "+"))
        self.assertEqual(bc["families"]["path"]["w457_zero"][0]["delta_pp"], 100.0)
        self.assertEqual(bc["variants"]["B+Cs4+Cs5+Cs6+Cs7+Cs8"]["short_name"], "B+C\\Cs9+Cs10")
        bc_sub = {item["id"]: item for item in bc["families"]["secondary"]["par2"]}
        self.assertEqual(round(bc_sub["c2−r2"]["mean"], 3), 0.440)

        ac = ab["ablation_ac"]
        self.assertEqual(len(ac["variant_order"]), 4)
        ac_eff = {item["id"]: item for item in ac["families"]["primary_eff"]["par2"]}
        self.assertEqual((round(ac_eff["a1"]["mean"], 3), ac_eff["a1"]["label"]), (-2.815, "0c"))
        self.assertEqual((round(ac_eff["a2"]["mean"], 3), ac_eff["a2"]["label"]), (1.925, "0c"))
        self.assertEqual((round(ac_eff["a3"]["mean"], 3), ac_eff["a3"]["label"]), (-15.290, "−"))
        ac_path = {item["id"]: item for item in ac["families"]["path"]["table1_full"]}
        self.assertEqual(ac_path["a2"]["delta_pp"], 75.0)
        self.assertTrue(ac_path["a2"]["meets"])
        self.assertEqual(ac["w5_rules"]["A"]["classes"][0]["n"], 24)
        self.assertEqual(ac["w5_rules"]["A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10"]["classes"][0]["n"], 25)

    def test_propagation_numbers_and_states(self):
        prop = self.files["round2/propagation"]
        self.assertTrue(prop["gates"]["all_passed"])
        self.assertEqual(prop["gates"]["drift"]["runs_checked"], 20)
        self.assertEqual(len(prop["gates"]["drat"]["rows"]), 3)

        # Stage 1 pure BCP
        self.assertEqual(prop["stage1"]["B"]["fixed_variables"], 833)
        self.assertEqual(prop["stage1"]["B"]["core_targets"]["M1.e8[31]"], "unfixed")
        self.assertEqual(prop["stage1"]["B+Cs9+Cs10"]["core_targets"]["M1.e8[31]"], "fixed_true")
        self.assertTrue(all(v["chain_all_zero"] for v in prop["stage1"].values()))

        # Stage 2 default vs sweepcomplete (preserving direct + repr + resolved)
        b_def = prop["stage2"]["default"]["B"]
        self.assertEqual(b_def["core_states"]["M1.e8[31]"]["direct"], "unfixed")
        self.assertEqual(b_def["core_states"]["M2.e8[31]"]["direct"], "eliminated_via_repr")
        self.assertEqual(b_def["core_states"]["M2.e8[31]"]["repr"], 6140)
        self.assertEqual(b_def["core_states"]["M2.e8[31]"]["resolved"], "unfixed")

        b_sc = prop["stage2"]["configurations"]["B"]["sweepcomplete"]
        self.assertEqual(b_sc["counters"]["sweep_units"], 327)
        self.assertEqual(b_sc["core_states"]["M1.e8[31]"]["resolved"], "fixed_true")
        self.assertEqual(b_sc["core_states"]["M2.e8[31]"]["direct"], "eliminated_via_repr")
        self.assertEqual(b_sc["core_states"]["M2.e8[31]"]["resolved"], "fixed_true")

        # Stage 3 deduplicated pair events
        s3_b = prop["stage3"]["by_variant"]["B"]
        self.assertEqual(s3_b["distinct_pairs"]["e8[31]"]["fixed_seeds"], 1)
        self.assertEqual(s3_b["distinct_pairs"]["e8[31]"]["conflicts_median"], 133018)
        self.assertEqual(s3_b["distinct_pairs"]["e9[31]"]["fixed_seeds"], 0)
        s3_ab = prop["stage3"]["by_variant"]["A+B"]
        self.assertEqual(s3_ab["distinct_pairs"]["e8[31]"]["fixed_seeds"], 6)
        self.assertEqual(s3_ab["distinct_pairs"]["e9[31]"]["fixed_seeds"], 5)

    def test_round2_invalid_inputs_rejected(self):
        from scripts.prepare_followup_v2_data import _prepare_pilot_comparison, _prepare_propagation

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(self.v2_root / "level0-propagation", root / "level0-propagation")
            with (root / "level0-propagation/report.md").open("a", encoding="utf-8") as stream:
                stream.write("tampered")
            with self.assertRaisesRegex(ValueError, "report"):
                _prepare_propagation(root)

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(self.v2_root / "level0-propagation", root / "level0-propagation")
            res_path = root / "level0-propagation/results.json"
            res = json.loads(res_path.read_text(encoding="utf-8"))
            res["gates"]["original_after"]["clean"] = False
            res_path.write_text(json.dumps(res), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "gates failed"):
                _prepare_propagation(root)

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(self.v2_root / "cadical-pilot", root / "cadical-pilot")
            csv_path = root / "cadical-pilot/runs.csv"
            with csv_path.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                rows = list(reader)
                cols = reader.fieldnames
            for row in rows:
                if row["status"] == "SAT":
                    row["verified"] = "no"
                    break
            with csv_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=cols)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "verification"):
                _prepare_pilot_comparison(root, self.pilot_dir)
