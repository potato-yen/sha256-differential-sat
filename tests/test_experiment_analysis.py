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
        with self.csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, self.rows[0].keys())
            writer.writeheader()
            writer.writerows(self.rows)
        return read_runs(self.csv_path, read_manifest(self.manifest_path))

    def test_all_timeout(self):
        runs = self.read()
        output = io.StringIO()
        with redirect_stdout(output):
            report(self.manifest, runs)
        self.assertIn("| 000 | 0 | 0 | 0 | 5 | 0.0% | 120.000 | — |", output.getvalue())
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
        self.assertIn("| 111 | 2 | 1 | 1 | 1 | 40.0% | 78.000 | 10.000 / 15.000 / 20.000 |", output.getvalue())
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
            ({"status": "SAT", "verified": "yes"}, "disagrees with status"),
            ({"cnf_sha256": "a" * 64}, "CNF digest mismatch"),
            ({"mapping_sha256": "a" * 64}, "mapping digest mismatch"),
        ]
        original = self.rows[0].copy()
        for changes, diagnostic in cases:
            with self.subTest(changes=changes):
                self.rows[0] = {**original, **changes}
                with self.assertRaisesRegex(ValueError, diagnostic):
                    self.read()

    def test_pilot_requires_60_seconds(self):
        self.manifest["timeout_seconds"] = 300
        with self.assertRaisesRegex(ValueError, "timeout_seconds for pilot"):
            self.read()

    def test_fixed_input_is_excluded(self):
        for row in self.rows:
            row["mode"] = "fixed_input"
        with self.assertRaisesRegex(ValueError, "fixed-input validation"):
            self.read()
