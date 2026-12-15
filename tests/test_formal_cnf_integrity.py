"""Regenerate the eight configuration CNFs and compare them with the published manifests.

The pilot and formal batches recorded the SHA-256 of mapping.json and of every
abc-<mask>.cnf they ran. Any change to the encoder that alters those bytes would
make new results incomparable with the published ones, so it must fail here.
"""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from encoder.__main__ import write_batch

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {
    phase: ROOT / "docs/experiments" / phase / "manifest.json" for phase in ("pilot", "formal")
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class FormalCNFIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.batch = Path(scratch.name) / "cnf"
        write_batch(cls.batch)

    def test_generated_batch_matches_published_manifests(self):
        for phase, path in MANIFESTS.items():
            manifest = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(phase=phase):
                self.assertEqual(digest(self.batch / "mapping.json"), manifest["mapping_sha256"])
                self.assertEqual(sorted(manifest["cnf_sha256"]), manifest["configs"])
                for mask, expected in manifest["cnf_sha256"].items():
                    self.assertEqual(digest(self.batch / f"abc-{mask}.cnf"), expected, mask)
                if "nclauses" in manifest:
                    for mask, count in manifest["nclauses"].items():
                        header = (self.batch / f"abc-{mask}.cnf").read_bytes().split(b"\n", 3)[2]
                        self.assertEqual(header, f"p cnf {manifest['nvars']} {count}".encode(), mask)

    def test_formal_manifest_covers_all_eight_configurations(self):
        manifest = json.loads(MANIFESTS["formal"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["configs"], [f"{i:03b}" for i in range(8)])


if __name__ == "__main__":
    unittest.main()
