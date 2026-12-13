"""Exercise the offline report with synthetic, hand-checkable measurements."""

from contextlib import redirect_stdout
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.summarize_experiment import CONFIGS, factorial_effects, read_manifest, read_runs, report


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
        self.manifest.update(workers=2, solver_options=[],
                             environment={"cpu": "Test CPU", "os": "Test OS", "memory_limit_bytes": 1024})
        for row in self.rows:
            row["workers"] = 2
        shard = self.csv_path.with_name("shard.csv")
        self.write_csv(self.csv_path, [row for row in self.rows if row["seed"] <= 2])
        self.write_csv(shard, [row for row in self.rows if row["seed"] > 2])
        self.assertEqual(len(read_runs(self.csv_path, self.manifest, [(self.manifest, shard)])), 40)
        with self.assertRaisesRegex(ValueError, "differs in environment"):
            read_runs(self.csv_path, self.manifest, [({**self.manifest, "environment": {}}, shard)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_runs(self.csv_path, self.manifest, [(self.manifest, self.csv_path)])

    def test_fixed_input_is_excluded(self):
        for row in self.rows:
            row["mode"] = "fixed_input"
        with self.assertRaisesRegex(ValueError, "fixed-input validation"):
            self.read()
