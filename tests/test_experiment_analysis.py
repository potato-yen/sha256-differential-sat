"""Exercise the offline report with synthetic, hand-checkable measurements."""

from contextlib import redirect_stdout
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.summarize_experiment import (
    CONFIGS, REDUCED_CONFIGS, factorial_effects, read_manifest, read_runs, report, sequential_contrasts,
)


class ExperimentAnalysisTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.manifest_path = Path(directory.name) / "manifest.json"
        self.csv_path = Path(directory.name) / "runs.csv"
        self.manifest = {
            "phase": "pilot",
            "seeds": list(range(1, 6)),
            "timeout_seconds": 60,
            "solver_version": "4.0.4",
            "solver_sha256": "a" * 64,
            "mapping_sha256": "b" * 64,
            "cnf_sha256": {mask: format(i, "064x") for i, mask in enumerate(CONFIGS)},
        }
        self.rows = [{
            "config": mask,
            "seed": seed,
            "status": "TIMEOUT",
            "solver_seconds": 61,
            "verified": "",
            "cnf_sha256": self.manifest["cnf_sha256"][mask],
            "mapping_sha256": self.manifest["mapping_sha256"],
        } for mask in CONFIGS for seed in range(1, 6)]

    def read(self):
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.write_csv(self.csv_path, self.rows)
        return read_runs(self.csv_path, read_manifest(self.manifest_path))

    @staticmethod
    def write_csv(path, rows):
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    def test_all_timeout(self):
        runs = self.read()
        output = io.StringIO()
        with redirect_stdout(output):
            report(self.manifest, runs)
        self.assertIn("| 000 | 0 | 0 | 0 | 5 | 0 | 0.0% | 120.000 | — |", output.getvalue())
        self.assertTrue(all(success == par2 == 0 for _, success, par2
                            in factorial_effects(runs, range(1, 6), 60)))

    def test_mixed_results_and_factorial_effects(self):
        for row in self.rows:
            if row["config"] == "111" and row["seed"] in (1, 2):
                row.update(status="SAT", solver_seconds=10 * row["seed"], verified="yes")
            if row["config"] == "111" and row["seed"] == 3:
                row.update(status="UNKNOWN", solver_seconds=1)
            if row["config"] == "111" and row["seed"] == 4:
                row.update(status="UNSAT", solver_seconds=1)
        runs = self.read()
        output = io.StringIO()
        with redirect_stdout(output):
            report(self.manifest, runs)
        self.assertIn("| 111 | 2 | 1 | 1 | 1 | 0 | 40.0% | 78.000 | 10.000 / 15.000 / 20.000 |", output.getvalue())
        effects = {label: (success, par2) for label, success, par2
                   in factorial_effects(runs, range(1, 6), 60)}
        self.assertEqual(effects["A"], (10, -10.5))
        self.assertEqual(effects["A × B"], (20, -21))
        self.assertEqual(effects["A × B × C"], (40, -42))

    def test_missing_and_duplicate(self):
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "missing 1"):
            self.read()
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.read()

    def test_invalid_record(self):
        cases = [
            ({"status": "SAT", "solver_seconds": 10}, "verified must be yes"),
            ({"status": "ERROR"}, "unresolved or unsupported"),
            ({"solver_seconds": "NaN"}, "finite and nonnegative"),
            ({"solver_seconds": 5}, "disagrees with status"),
            ({"cnf_sha256": "a" * 64}, "CNF digest mismatch"),
            ({"mapping_sha256": "a" * 64}, "mapping digest mismatch"),
        ]
        original = self.rows[0].copy()
        for changes, diagnostic in cases:
            with self.subTest(changes=changes):
                self.rows[0] = {**original, **changes}
                with self.assertRaisesRegex(ValueError, diagnostic):
                    self.read()

    def test_manifest_controls_seeds_and_timeout(self):
        self.manifest.update(seeds=[7], timeout_seconds=60.0)
        self.rows = [{**row, "seed": 7} for row in self.rows if row["seed"] == 1]
        self.assertEqual(len(self.read()), 8)
        for timeout in (True, "60", 0, float("inf")):
            with self.subTest(timeout=timeout):
                self.manifest["timeout_seconds"] = timeout
                with self.assertRaisesRegex(ValueError, "timeout_seconds"):
                    self.read()

    def test_late_sat_is_preserved_and_penalized(self):
        self.rows[0].update(status="SAT", verified="yes", solver_seconds=60.1)
        self.rows[1].update(status="SAT", verified="yes", solver_seconds=60)
        runs = self.read()
        out = io.StringIO()
        with redirect_stdout(out):
            report(self.manifest, runs)
        self.assertIn("| 000 | 2 | 0 | 0 | 3 | 1 | 20.0% | 108.000 | 60.000 / 60.000 / 60.000 |", out.getvalue())

    def test_shards_require_the_same_execution_profile(self):
        self.manifest.update(workers=2, solver_options=[], git_revision="abc1234", schedule_seed=0,
                             environment={"cpu": "Test CPU", "os": "Test OS", "memory_limit_bytes": 1024})
        for row in self.rows:
            row["workers"] = 2
        shard = self.csv_path.with_name("shard.csv")
        self.write_csv(self.csv_path, [row for row in self.rows if row["seed"] <= 2])
        self.write_csv(shard, [row for row in self.rows if row["seed"] > 2])
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        manifest = read_manifest(self.manifest_path)
        self.assertEqual(len(read_runs(self.csv_path, manifest, [(manifest, shard)])), 40)
        for field, value in (
            ("environment", {}),
            ("workers", 4),
            ("solver_options", ["--quiet"]),
            ("configs", list(REDUCED_CONFIGS)),
        ):
            with self.subTest(field=field):
                other = {**manifest, field: value}
                with self.assertRaisesRegex(ValueError, f"differs in .*{field}"):
                    read_runs(self.csv_path, manifest, [(other, shard)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_runs(self.csv_path, manifest, [(manifest, self.csv_path)])

    def test_formal_manifest_requires_execution_environment_and_workers(self):
        formal = {
            **self.manifest,
            "phase": "formal",
            "seeds": [101, 102],
            "workers": 4,
            "environment": {"cpu": "Test CPU", "os": "Linux", "memory_limit_bytes": 4096},
            "solver_options": ["--time=60"],
            "git_revision": "4a3b135",
            "schedule_seed": 7,
            "c_driver_sha256": "c" * 64,
        }
        rows = [{**row, "seed": seed, "workers": 4}
                for row in self.rows if row["seed"] == 1 for seed in formal["seeds"]]
        self.write_csv(self.csv_path, rows)
        self.manifest_path.write_text(json.dumps(formal), encoding="utf-8")
        parsed = read_manifest(self.manifest_path)
        self.assertEqual(len(read_runs(self.csv_path, parsed)), 16)

        for field in ("workers", "environment", "solver_options", "git_revision", "schedule_seed", "c_driver_sha256"):
            with self.subTest(missing=field):
                incomplete = formal.copy()
                incomplete.pop(field)
                self.manifest_path.write_text(json.dumps(incomplete), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"formal manifest requires.*{field}"):
                    read_manifest(self.manifest_path)

        for bad_workers in ({"workers": "2"}, {}):
            with self.subTest(bad_workers=bad_workers):
                bad_rows = [{k: v for k, v in row.items() if k != "workers"} | bad_workers for row in rows]
                self.write_csv(self.csv_path, bad_rows)
                with self.assertRaisesRegex(ValueError, "row workers must match the manifest"):
                    read_runs(self.csv_path, parsed)

    def test_reduced_four_config_report_and_sequential_contrasts(self):
        self.manifest["configs"] = list(REDUCED_CONFIGS)
        self.manifest["cnf_sha256"] = {mask: self.manifest["cnf_sha256"][mask] for mask in REDUCED_CONFIGS}
        self.rows = [row for row in self.rows if row["config"] in REDUCED_CONFIGS]
        for row in self.rows:
            if row["config"] == "010" and row["seed"] == 1:
                row.update(status="SAT", solver_seconds=10, verified="yes")
            if row["config"] == "110" and row["seed"] in (1, 2):
                row.update(status="SAT", solver_seconds=20, verified="yes")
            if row["config"] == "111" and row["seed"] in (1, 2, 3):
                row.update(status="SAT", solver_seconds=30, verified="yes")

        runs = self.read()
        output = io.StringIO()
        with redirect_stdout(output):
            report(self.manifest, runs)
        text = output.getvalue()
        self.assertIn("4 configurations, 5 shared seeds", text)
        self.assertIn("| Exploratory sequential contrast |", text)
        self.assertIn("do not interpret them as independent main effects or interactions", text)
        self.assertNotIn("Paired factorial effect", text)
        contrasts = {name: (success, par2) for name, success, par2
                     in sequential_contrasts(runs, range(1, 6), 60)}
        self.assertEqual(contrasts, {
            "000 → 010": (20.0, -22.0),
            "010 → 110": (20.0, -18.0),
            "110 → 111": (20.0, -14.0),
        })
        self.assertIn("| 000 → 010 | 20.000 | -22.000 |", text)
        self.assertIn("| 010 → 110 | 20.000 | -18.000 |", text)
        self.assertIn("| 110 → 111 | 20.000 | -14.000 |", text)

    def test_reduced_four_config_validation_and_shard_errors(self):
        self.manifest["configs"] = list(REDUCED_CONFIGS)
        self.manifest["cnf_sha256"] = {mask: self.manifest["cnf_sha256"][mask] for mask in REDUCED_CONFIGS}
        self.rows = [row for row in self.rows if row["config"] in REDUCED_CONFIGS]

        with self.subTest("missing reduced row"):
            removed = self.rows.pop()
            with self.assertRaisesRegex(ValueError, "missing 1"):
                self.read()
            self.rows.append(removed)

        with self.subTest("duplicate reduced row"):
            self.rows.append(self.rows[0])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                self.read()
            self.rows.pop()

        with self.subTest("unexpected config in CSV"):
            original = self.rows[0].copy()
            self.rows[0] = {**original, "config": "100"}
            with self.assertRaisesRegex(ValueError, "unexpected configuration/seed 100"):
                self.read()
            self.rows[0] = original

        with self.subTest("unsupported formal config subset in manifest"):
            bad = {**self.manifest, "phase": "formal", "configs": ["000", "010", "110"]}
            self.manifest_path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "full 8-config set or the reduced 4-config set"):
                read_manifest(self.manifest_path)

        with self.subTest("reject combining 4-config and 8-config shards"):
            self.manifest.update(workers=2, solver_options=[], git_revision="abc1234", schedule_seed=0,
                                 environment={"cpu": "Test CPU", "os": "Test OS", "memory_limit_bytes": 1024})
            for row in self.rows:
                row["workers"] = 2
            self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
            reduced_manifest = read_manifest(self.manifest_path)
            shard = self.csv_path.with_name("shard.csv")
            self.write_csv(self.csv_path, [row for row in self.rows if row["seed"] <= 2])
            self.write_csv(shard, [row for row in self.rows if row["seed"] > 2])
            self.assertEqual(len(read_runs(self.csv_path, reduced_manifest, [(reduced_manifest, shard)])), 20)
            full_shard = {**reduced_manifest, "configs": list(CONFIGS)}
            with self.assertRaisesRegex(ValueError, "differs in configs"):
                read_runs(self.csv_path, reduced_manifest, [(full_shard, shard)])

    def test_fixed_input_is_excluded(self):
        for row in self.rows:
            row["mode"] = "fixed_input"
        with self.assertRaisesRegex(ValueError, "fixed-input validation"):
            self.read()

    def test_conformity_and_solver_statistics_tables_and_validation(self):
        for row in self.rows:
            row.update(
                working_equal="",
                output_equal="",
                table1_words="",
                table1_match="",
                group_c_satisfied="",
                group_c_match="",
                conflicts="100",
                decisions="200",
                propagations="3000",
                max_rss_bytes=str(8 * 1024 * 1024),
            )
            if row["config"] == "000" and row["seed"] == 1:
                row.update(
                    status="SAT",
                    solver_seconds=12,
                    verified="yes",
                    working_equal="yes",
                    output_equal="yes",
                    table1_words="90",
                    table1_match="no",
                    group_c_satisfied="40",
                    group_c_match="no",
                )
            if row["config"] == "000" and row["seed"] == 2:
                # Late SAT: excluded from in-time conformity denominator.
                row.update(
                    status="SAT",
                    solver_seconds=65,
                    verified="yes",
                    working_equal="yes",
                    output_equal="yes",
                    table1_words="162",
                    table1_match="yes",
                    group_c_satisfied="64",
                    group_c_match="yes",
                )
            if row["config"] == "111" and row["seed"] in (1, 2):
                row.update(
                    status="SAT",
                    solver_seconds=5 * row["seed"],
                    verified="yes",
                    working_equal="yes",
                    output_equal="yes",
                    table1_words="162",
                    table1_match="yes",
                    group_c_satisfied="64",
                    group_c_match="yes",
                    conflicts=str(1000 * row["seed"]),
                    max_rss_bytes=str(16 * 1024 * 1024),
                )

        runs = self.read()
        rendered = io.StringIO()
        with redirect_stdout(rendered):
            report(self.manifest, runs)
        text = rendered.getvalue()
        self.assertIn("| 000 | 1 | 1/1 (100.0%) | 0/1 (0.0%) | 0/1 (0.0%) | 40.0 / 64 |", text)
        self.assertIn("| 001 | 0 | — | — | — | — |", text)
        self.assertIn("| 111 | 2 | 2/2 (100.0%) | 2/2 (100.0%) | 2/2 (100.0%) | 64.0 / 64 |", text)
        self.assertIn("| 111 | 100 (n=5) | 200 (n=5) | 3000 (n=5) | 16.00 (n=5) |", text)

        sat_111 = next(i for i, r in enumerate(self.rows) if r["config"] == "111" and r["seed"] == 1)
        timeout_row = next(i for i, r in enumerate(self.rows) if r["status"] == "TIMEOUT")
        bad_cases = [
            (sat_111, {"table1_match": "no", "table1_words": "160"}, "table1_match must be yes"),
            (sat_111, {"group_c_match": "no", "group_c_satisfied": "60"}, "group_c_match must be yes"),
            (sat_111, {"group_c_satisfied": "63"}, "agree with group_c_match"),
            (sat_111, {"output_equal": "no"}, "output_equal must be yes"),
            (timeout_row, {"table1_match": "no"}, "must be empty for non-SAT"),
            (timeout_row, {"conflicts": "-5"}, "nonnegative integer"),
        ]
        for index, updates, pattern in bad_cases:
            with self.subTest(updates=updates):
                saved = self.rows[index].copy()
                self.rows[index].update(updates)
                try:
                    with self.assertRaisesRegex(ValueError, pattern):
                        self.read()
                finally:
                    self.rows[index] = saved

    def test_pilot_arbitrary_config_subsets_and_validation(self):
        for subset in (["111"], ["111", "000", "101"]):
            with self.subTest(subset=subset):
                expected_order = [mask for mask in CONFIGS if mask in subset]
                manifest = {
                    **self.manifest,
                    "configs": list(subset),
                    "cnf_sha256": {mask: self.manifest["cnf_sha256"][mask] for mask in subset},
                }
                rows = [
                    {
                        **row,
                        "working_equal": "yes" if row["seed"] == 1 and row["config"] == "111" else "",
                        "output_equal": "yes" if row["seed"] == 1 and row["config"] == "111" else "",
                        "table1_words": "162" if row["seed"] == 1 and row["config"] == "111" else "",
                        "table1_match": "yes" if row["seed"] == 1 and row["config"] == "111" else "",
                        "group_c_satisfied": "64" if row["seed"] == 1 and row["config"] == "111" else "",
                        "group_c_match": "yes" if row["seed"] == 1 and row["config"] == "111" else "",
                        "conflicts": "50",
                        "decisions": "100",
                        "propagations": "500",
                        "max_rss_bytes": str(4 * 1024 * 1024),
                        **(
                            {"status": "SAT", "solver_seconds": 12.5, "verified": "yes"}
                            if row["seed"] == 1 and row["config"] == "111"
                            else {}
                        ),
                    }
                    for row in self.rows if row["config"] in subset
                ]
                self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                self.write_csv(self.csv_path, rows)
                parsed = read_manifest(self.manifest_path)
                self.assertEqual(parsed["configs"], expected_order)
                runs = read_runs(self.csv_path, parsed)
                output = io.StringIO()
                with redirect_stdout(output):
                    report(parsed, runs)
                text = output.getvalue()
                self.assertIn(f"{len(subset)} configurations, 5 shared seeds", text)
                self.assertIn("| 111 | 1 | 0 | 0 | 4 | 0 | 20.0% |", text)
                self.assertIn("| 111 | 1 | 1/1 (100.0%) | 1/1 (100.0%) | 1/1 (100.0%) | 64.0 / 64 |", text)
                self.assertIn("| 111 | 50 (n=5) | 100 (n=5) | 500 (n=5) | 4.00 (n=5) |", text)
                self.assertNotIn("Paired factorial effect", text)
                self.assertNotIn("Exploratory sequential contrast", text)

        for bad_configs in ([], ["000", "000"], ["999"], [111]):
            with self.subTest(bad_configs=bad_configs):
                bad = {**self.manifest, "configs": bad_configs}
                self.manifest_path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "configs must"):
                    read_manifest(self.manifest_path)

    def test_c_driver_hash_validation_and_shard_consistency(self):
        for bad_digest in (None, "", "A" * 64, "c" * 63, 123):
            with self.subTest(bad_digest=bad_digest):
                bad = {**self.manifest, "c_driver_sha256": bad_digest}
                self.manifest_path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "c_driver_sha256 must be a lowercase SHA-256 digest"):
                    read_manifest(self.manifest_path)

        runner_pilot = {
            **self.manifest,
            "configs": ["111"],
            "cnf_sha256": {"111": self.manifest["cnf_sha256"]["111"]},
            "shard_seeds": list(range(1, 6)),
            "planned_jobs": [["111", s] for s in range(1, 6)],
            "nvars": 23033,
            "nclauses": {"111": 152972},
            "cnf_generation_seconds": 0.1,
        }
        self.manifest_path.write_text(json.dumps(runner_pilot), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "runner manifest requires c_driver_sha256"):
            read_manifest(self.manifest_path)

        base_shard = {
            **self.manifest,
            "workers": 2,
            "solver_options": [],
            "git_revision": "abc1234",
            "schedule_seed": 0,
            "environment": {"cpu": "Test CPU", "os": "Test OS", "memory_limit_bytes": 1024},
            "c_driver_sha256": "c" * 64,
        }
        for row in self.rows:
            row["workers"] = 2
        shard = self.csv_path.with_name("shard.csv")
        self.write_csv(self.csv_path, [row for row in self.rows if row["seed"] <= 2])
        self.write_csv(shard, [row for row in self.rows if row["seed"] > 2])
        self.manifest_path.write_text(json.dumps(base_shard), encoding="utf-8")
        m1 = read_manifest(self.manifest_path)

        different_driver = {**base_shard, "c_driver_sha256": "d" * 64}
        with self.assertRaisesRegex(ValueError, "differs in c_driver_sha256"):
            read_runs(self.csv_path, m1, [(different_driver, shard)])

        legacy_shard = {k: v for k, v in base_shard.items() if k != "c_driver_sha256"}
        with self.assertRaisesRegex(ValueError, "cannot mix legacy manifests without c_driver_sha256"):
            read_runs(self.csv_path, m1, [(legacy_shard, shard)])
        with self.assertRaisesRegex(ValueError, "cannot mix legacy manifests without c_driver_sha256"):
            read_runs(self.csv_path, legacy_shard, [(m1, shard)])

    def test_solver_stats_per_field_valid_counts_and_missingness(self):
        for row in self.rows:
            row.update(conflicts="", decisions="", propagations="", max_rss_bytes="")
            if row["config"] == "000":
                if row["seed"] in (1, 2, 3):
                    row["conflicts"] = str(10 * row["seed"])
                if row["seed"] in (1, 2):
                    row["propagations"] = str(100 * row["seed"])
                if row["seed"] in (1, 2, 3, 4):
                    row["max_rss_bytes"] = str(row["seed"] * 1024 * 1024)
            elif row["config"] == "111" and row["seed"] == 1:
                row["decisions"] = "42"

        runs = self.read()
        output = io.StringIO()
        with redirect_stdout(output):
            report(self.manifest, runs)
        text = output.getvalue()
        self.assertIn("| ABC | Median conflicts (n) | Median decisions (n) | Median propagations (n) | Max RSS (MiB, n) |", text)
        self.assertIn("| 000 | 20 (n=3) | — (n=0) | 150 (n=2) | 4.00 (n=4) |", text)
        self.assertIn("| 111 | — (n=0) | 42 (n=1) | — (n=0) | — (n=0) |", text)
