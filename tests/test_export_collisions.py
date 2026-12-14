"""Check the published archive without requiring raw solver logs."""

import csv
import json
import unittest

from scripts.export_collisions import FIELDS, ROOT, verify_record
from scripts.summarize_experiment import read_manifest, read_runs


class CollisionArchiveTests(unittest.TestCase):
    def test_published_attempts(self):
        for phase in ("pilot", "formal"):
            directory = ROOT / "docs/experiments" / phase
            manifest = read_manifest(directory / "manifest.json")
            runs = read_runs(directory / "runs.csv", manifest)
            with (directory / "runs.csv").open(newline="") as stream:
                expected = sorted(
                    (phase, r["config"], int(r["seed"]), r["attempt"])
                    for r in csv.DictReader(stream)
                    if runs[r["config"], int(r["seed"])].success(manifest["timeout_seconds"])
                )
            actual = []
            with (directory / "collisions.jsonl").open() as stream:
                for line in stream:
                    record = json.loads(line)
                    self.assertEqual(set(record), set(FIELDS))
                    actual.append(tuple(record[k] for k in FIELDS[:4]))
            self.assertEqual(actual, expected)

    def test_reject_invalid_pair_and_changed_state(self):
        with (ROOT / "docs/experiments/pilot/collisions.jsonl").open() as stream:
            record = json.loads(next(stream))
        for changes, reason in [
            ({"m1_hex": "00"}, "512-bit"),
            ({"m2_hex": record["m1_hex"]}, "identical"),
            ({"working_state": ""}, "working_state"),
            ({"compression_output": ""}, "compression_output"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                verify_record({**record, **changes})
