"""Verify unfixed-input experiment orchestration, witness decoding, C checks, and sharding."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

from scripts.run_experiment import (
    BASE_CLAUSES,
    decode_witness,
    main as run_experiment_main,
    parse_kissat_stats,
    prepare_cnf_batch,
    resolve_memory_limit,
    verify_cnf_batch,
    verify_collision_pair,
    wait_for_solver,
)
from scripts.summarize_experiment import read_manifest, read_runs, report


DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")
KISSAT = os.environ.get("CNF_TEST_KISSAT")


def witness_from_pair(mapping, left_block, right_block):
    assignments = {abs(mapping["true_literal"]): mapping["true_literal"] > 0}
    for name, block in zip(("M1", "M2"), (left_block, right_block)):
        for word_index, bits in enumerate(mapping["messages"][name]["W"][:16]):
            word = int.from_bytes(block[4 * word_index:4 * word_index + 4], "big")
            for bit_index, literal in enumerate(bits):
                bit_val = bool((word >> bit_index) & 1)
                assignments[abs(literal)] = bit_val if literal > 0 else not bit_val
    signed = [var if val else -var for var, val in sorted(assignments.items())]
    midpoint = len(signed) // 2
    return (
        "s SATISFIABLE\n"
        + "v " + " ".join(map(str, signed[:midpoint])) + "\n"
        + "v " + " ".join(map(str, signed[midpoint:])) + " 0\n"
    )


class RunExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.cnf_dir = cls.root / "cnf"
        (
            cls.mapping,
            cls.mapping_sha,
            cls.cnf_paths,
            cls.cnf_hashes,
            cls.nclauses,
            cls.cnf_seconds,
        ) = prepare_cnf_batch(cls.cnf_dir, [f"{i:03b}" for i in range(8)])
        raw_pairs = subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        cls.table3 = (bytes.fromhex(raw_pairs[0]), bytes.fromhex(raw_pairs[1]))
        cls.table4 = (bytes.fromhex(raw_pairs[2]), bytes.fromhex(raw_pairs[3]))

    def test_cnf_batch_verification_detects_tampering(self):
        self.assertIsNotNone(self.cnf_seconds)
        self.assertEqual(self.mapping["nvars"], 23033)
        self.assertEqual(self.nclauses["000"], 149402)
        self.assertEqual(self.nclauses["111"], 149402 + 1152 + 2304 + 114)

        with TemporaryDirectory() as tmp:
            copy_dir = Path(tmp) / "cnf"
            prepare_cnf_batch(copy_dir, ["000", "111"])
            target = copy_dir / "abc-111.cnf"
            original = target.read_bytes()
            target.write_bytes(original.replace(b"c abc 111\n", b"c abc 110\n", 1))
            with self.assertRaisesRegex(ValueError, "header or clause count mismatch"):
                verify_cnf_batch(copy_dir, ["000", "111"])

        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "batch"
            copy_dir = out_dir / "cnf"
            prepare_cnf_batch(copy_dir, ["000", "111"])
            target = copy_dir / "abc-111.cnf"
            lines = target.read_bytes().splitlines(keepends=True)
            extra_index = 3 + BASE_CLAUSES
            tokens = lines[extra_index].decode("ascii").split()
            tokens[0] = str(-int(tokens[0]))
            lines[extra_index] = (" ".join(tokens) + "\n").encode("ascii")
            tampered = b"".join(lines)
            self.assertEqual(len(lines) - 3, self.nclauses["111"])
            target.write_bytes(tampered)

            with self.assertRaisesRegex(ValueError, "additional constraint clauses do not match"):
                verify_cnf_batch(copy_dir, ["000", "111"])

            fake_kissat = Path(tmp) / "fake-kissat"
            fake_kissat.write_text("#!/bin/sh\necho 4.0.4\n", encoding="utf-8")
            fake_kissat.chmod(fake_kissat.stat().st_mode | stat.S_IEXEC)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as rejected:
                run_experiment_main([
                    str(out_dir),
                    "--phase", "pilot",
                    "--configs", "111",
                    "--seeds", "1",
                    "--kissat", str(fake_kissat),
                    "--trace-driver", DRIVER,
                ])
            self.assertNotEqual(rejected.exception.code, 0)
            self.assertFalse((out_dir / "manifest.json").exists())
            self.assertEqual(target.read_bytes(), tampered)

    def test_decode_witness_roundtrips_and_rejects_malformed_models(self):
        log = witness_from_pair(self.mapping, *self.table3)
        self.assertEqual(decode_witness(log, self.mapping), self.table3)

        first_var = abs(self.mapping["messages"]["M1"]["W"][0][0])
        bad_cases = [
            ("s SATISFIABLE\n", "missing or unterminated"),
            ("v 1 2\n", "missing or unterminated"),
            ("v 1 0 2\n", "after witness terminator 0"),
            (f"v {self.mapping['nvars'] + 1} 0\n", "exceeds nvars"),
            (f"v {first_var} -{first_var} 0\n", "conflicting witness"),
            ("v -1 0\n", "falsifies constant true_literal"),
            ("v 1 0\n", "incomplete witness assignment"),
        ]
        for bad_log, pattern in bad_cases:
            with self.subTest(pattern=pattern):
                with self.assertRaisesRegex(ValueError, pattern):
                    decode_witness(bad_log, self.mapping)

    def test_c_verification_accepts_known_pairs_and_enforces_enabled_groups(self):
        for pair in (self.table3, self.table4):
            for i in range(8):
                mask = f"{i:03b}"
                verdict = verify_collision_pair(DRIVER, mask, *pair)
                self.assertTrue(verdict["distinct"])
                self.assertTrue(verdict["working_equal"])
                self.assertTrue(verdict["output_equal"])
                self.assertEqual(verdict["table1_words"], 162)
                self.assertEqual(verdict["group_c_satisfied"], 64)

        with self.assertRaisesRegex(ValueError, "identical"):
            verify_collision_pair(DRIVER, "000", self.table3[0], self.table3[0])
        with self.assertRaisesRegex(ValueError, "working states differ"):
            verify_collision_pair(DRIVER, "000", bytes(64), self.table3[0])

        off_path_collision = json.dumps({
            "distinct": True,
            "working_equal": True,
            "output_equal": True,
            "group_a_match": False,
            "group_b_match": False,
            "table1_words": 90,
            "table1_match": False,
            "group_c_m1_satisfied": 20,
            "group_c_m2_satisfied": 21,
            "group_c_satisfied": 41,
            "group_c_match": False,
            "m1_working": "00" * 4,
            "m1_output": "11" * 4,
        }).encode("utf-8")
        with patch("scripts.run_experiment.subprocess.check_output", return_value=off_path_collision):
            verdict = verify_collision_pair(DRIVER, "000", *self.table3)
            self.assertFalse(verdict["table1_match"])
            for mask, group_name in (("100", "Group A"), ("010", "Group B"), ("001", "Group C")):
                with self.assertRaisesRegex(ValueError, f"enabled {group_name}"):
                    verify_collision_pair(DRIVER, mask, *self.table3)

    def test_stats_parser_and_timeout_race_handling(self):
        sample = (
            "c conflicts:                            33474             17940.00 per second\n"
            "c decisions:                           711606                21.26 per conflict\n"
            "c propagations:                      10097086           5411420    per second\n"
            "c maximum-resident-set-size:         73326592 bytes         70 MB\n"
        )
        self.assertEqual(parse_kissat_stats(sample), {
            "conflicts": 33474,
            "decisions": 711606,
            "propagations": 10097086,
            "max_rss_bytes": 73326592,
        })
        self.assertEqual(parse_kissat_stats("s UNKNOWN\n"), {
            "conflicts": "",
            "decisions": "",
            "propagations": "",
            "max_rss_bytes": "",
        })

        with patch("scripts.run_experiment.monotonic", return_value=11):
            exited = Mock()
            exited.poll.return_value = 10
            self.assertFalse(wait_for_solver(exited, 10, Event()))
            exited.terminate.assert_not_called()

            racing = Mock()
            racing.poll.return_value = None
            racing.wait.return_value = 10
            self.assertFalse(wait_for_solver(racing, 10, Event()))
            racing.terminate.assert_called_once()

            termed = Mock()
            termed.poll.return_value = None
            termed.wait.return_value = -signal.SIGTERM
            self.assertTrue(wait_for_solver(termed, 10, Event()))

            killed = Mock()
            killed.poll.return_value = None
            killed.wait.side_effect = [subprocess.TimeoutExpired("kissat", 2.0), -signal.SIGKILL]
            self.assertTrue(wait_for_solver(killed, 10, Event()))
            killed.kill.assert_called_once()

    def test_sharded_formal_batch_resumes_and_feeds_summary_report(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_kissat = base / "fake-kissat"
            witness_file = base / "witness.txt"
            witness_file.write_text(
                witness_from_pair(self.mapping, *self.table3)
                + "c conflicts:                               12\n"
                + "c decisions:                               34\n"
                + "c propagations:                           560\n"
                + "c maximum-resident-set-size:          4194304 bytes          4 MB\n",
                encoding="utf-8",
            )
            fake_kissat.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys\n"
                "if '--version' in sys.argv:\n"
                "    print('4.0.4')\n"
                "    raise SystemExit(0)\n"
                "seed = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('--seed='))\n"
                "cnf = sys.argv[-1]\n"
                "if cnf.endswith('abc-111.cnf') and seed == '101':\n"
                f"    sys.stdout.write(pathlib.Path({str(witness_file)!r}).read_text(encoding='utf-8'))\n"
                "    raise SystemExit(10)\n"
                "print('s UNKNOWN')\n"
                "print('c conflicts:                                5')\n"
                "print('c decisions:                               10')\n"
                "print('c propagations:                           100')\n"
                "print('c maximum-resident-set-size:          2097152 bytes          2 MB')\n"
                "raise SystemExit(0)\n",
                encoding="utf-8",
            )
            fake_kissat.chmod(fake_kissat.stat().st_mode | stat.S_IEXEC)

            shard1 = base / "shard1"
            shard2 = base / "shard2"
            common = [
                "--phase", "formal",
                "--configs", "000", "010", "110", "111",
                "--seeds", "101", "102",
                "--timeout", "5",
                "--workers", "2",
                "--schedule-seed", "9",
                "--git-revision", "deadbeef",
                "--kissat", str(fake_kissat),
                "--trace-driver", DRIVER,
            ]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_experiment_main([str(shard1), *common, "--shard-seeds", "101"]), 0)
                self.assertEqual(run_experiment_main([str(shard2), *common, "--shard-seeds", "102"]), 0)

            first_csv = (shard1 / "runs.csv").read_bytes()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run_experiment_main([str(shard1), *common, "--shard-seeds", "101"]), 0)
            self.assertEqual((shard1 / "runs.csv").read_bytes(), first_csv)

            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as mismatch:
                run_experiment_main([str(shard1), *common, "--shard-seeds", "101", "--workers", "1"])
            self.assertNotEqual(mismatch.exception.code, 0)

            m1 = read_manifest(shard1 / "manifest.json")
            m2 = read_manifest(shard2 / "manifest.json")
            runs = read_runs(shard1 / "runs.csv", m1, [(m2, shard2 / "runs.csv")])
            self.assertEqual(len(runs), 8)

            rendered = io.StringIO()
            with redirect_stdout(rendered):
                report(m1, runs)
            text = rendered.getvalue()
            self.assertIn("| 111 | 1 | 0 | 1 | 0 | 0 | 50.0% |", text)
            self.assertIn("| 111 | 1 | 1/1 (100.0%) | 1/1 (100.0%) | 1/1 (100.0%) | 64.0 / 64 |", text)
            self.assertIn("| 000 | 0 | — | — | — | — |", text)
            self.assertIn("| 111 | 8.5 (n=2) | 22 (n=2) | 330 (n=2) | 4.00 (n=2) |", text)

    def test_pilot_subsets_end_to_end_and_formal_restriction(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_kissat = base / "fake-kissat"
            witness_file = base / "witness.txt"
            witness_file.write_text(
                witness_from_pair(self.mapping, *self.table3)
                + "c conflicts:                               12\n"
                + "c decisions:                               34\n"
                + "c propagations:                           560\n"
                + "c maximum-resident-set-size:          4194304 bytes          4 MB\n",
                encoding="utf-8",
            )
            fake_kissat.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys\n"
                "if '--version' in sys.argv:\n"
                "    print('4.0.4')\n"
                "    raise SystemExit(0)\n"
                "if sys.argv[-1].endswith('abc-111.cnf'):\n"
                f"    sys.stdout.write(pathlib.Path({str(witness_file)!r}).read_text(encoding='utf-8'))\n"
                "    raise SystemExit(10)\n"
                "print('s UNKNOWN')\n"
                "print('c conflicts:                                5')\n"
                "raise SystemExit(0)\n",
                encoding="utf-8",
            )
            fake_kissat.chmod(fake_kissat.stat().st_mode | stat.S_IEXEC)

            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as bad_formal:
                run_experiment_main([
                    str(base / "bad-formal"),
                    "--phase", "formal",
                    "--configs", "000", "111",
                    "--seeds", "101",
                    "--kissat", str(fake_kissat),
                    "--trace-driver", DRIVER,
                ])
            self.assertNotEqual(bad_formal.exception.code, 0)

            for name, configs in (("single-pilot", ["111"]), ("multi-pilot", ["111", "000"])):
                with self.subTest(name=name):
                    out = base / name
                    with redirect_stdout(io.StringIO()):
                        rc = run_experiment_main([
                            str(out),
                            "--phase", "pilot",
                            "--configs", *configs,
                            "--seeds", "1", "2",
                            "--timeout", "5",
                            "--kissat", str(fake_kissat),
                            "--trace-driver", DRIVER,
                        ])
                    self.assertEqual(rc, 0)
                    manifest = read_manifest(out / "manifest.json")
                    runs = read_runs(out / "runs.csv", manifest)
                    rendered = io.StringIO()
                    with redirect_stdout(rendered):
                        report(manifest, runs)
                    text = rendered.getvalue()
                    self.assertIn(f"{len(configs)} configurations, 2 shared seeds", text)
                    self.assertIn("| 111 | 2 | 0 | 0 | 0 | 0 | 100.0% |", text)
                    self.assertIn("| 111 | 12 (n=2) | 34 (n=2) | 560 (n=2) | 4.00 (n=2) |", text)
                    self.assertNotIn("Paired factorial effect", text)
                    self.assertNotIn("Exploratory sequential contrast", text)

    def test_memory_limit_enforced_before_solver_exec_without_preexec_fn(self):
        runner_source = Path("scripts/run_experiment.py").read_text(encoding="utf-8")
        self.assertNotIn("preexec_fn", runner_source)

        with patch("scripts.run_experiment.resource.getrlimit", return_value=(1000, 1000)):
            mem_bytes, enforced, prefix = resolve_memory_limit(None)
            self.assertEqual((mem_bytes, enforced, prefix), (1000, True, []))

        with patch("scripts.run_experiment.platform.system", return_value="Darwin"):
            with self.assertRaisesRegex(ValueError, "Linux RLIMIT_AS"):
                resolve_memory_limit(64 * 1024 * 1024)

        with patch("scripts.run_experiment.platform.system", return_value="Linux"), \
                patch("scripts.run_experiment.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "prlimit executable"):
                resolve_memory_limit(64 * 1024 * 1024)

        with patch("scripts.run_experiment.platform.system", return_value="Linux"), \
                patch("scripts.run_experiment.shutil.which", return_value="/usr/bin/prlimit"), \
                patch("scripts.run_experiment.resource.getrlimit", return_value=(1024, 1024)):
            with self.assertRaisesRegex(ValueError, "exceeds system hard"):
                resolve_memory_limit(2048)

        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            limit = 128 * 1024 * 1024
            fake_prlimit = base / "prlimit"
            fake_prlimit.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                "assert len(sys.argv) >= 4 and sys.argv[2] == '--', sys.argv\n"
                "assert sys.argv[1].startswith('--as='), sys.argv\n"
                "os.environ['TEST_PRLIMIT_AS'] = sys.argv[1].split('=', 1)[1]\n"
                "os.execv(sys.argv[3], sys.argv[3:])\n",
                encoding="utf-8",
            )
            fake_prlimit.chmod(fake_prlimit.stat().st_mode | stat.S_IEXEC)

            fake_kissat = base / "fake-kissat"
            fake_kissat.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                f"assert os.environ.get('TEST_PRLIMIT_AS') == {str(limit)!r}, os.environ.get('TEST_PRLIMIT_AS')\n"
                "if '--version' in sys.argv:\n"
                "    print('4.0.4')\n"
                "    raise SystemExit(0)\n"
                "print('s UNKNOWN')\n"
                "raise SystemExit(0)\n",
                encoding="utf-8",
            )
            fake_kissat.chmod(fake_kissat.stat().st_mode | stat.S_IEXEC)

            real_which = shutil.which

            def fake_which(name):
                return str(fake_prlimit) if name == "prlimit" else real_which(name)

            out = base / "limited"
            with patch("scripts.run_experiment.platform.system", return_value="Linux"), \
                    patch("scripts.run_experiment.shutil.which", side_effect=fake_which), \
                    patch("scripts.run_experiment.resource.getrlimit",
                          return_value=(resource.RLIM_INFINITY, resource.RLIM_INFINITY)):
                with redirect_stdout(io.StringIO()):
                    rc = run_experiment_main([
                        str(out),
                        "--phase", "pilot",
                        "--configs", "000",
                        "--seeds", "1",
                        "--memory-limit-bytes", str(limit),
                        "--kissat", str(fake_kissat),
                        "--trace-driver", DRIVER,
                    ])
            self.assertEqual(rc, 0)
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["environment"]["memory_limit_bytes"], limit)
            self.assertTrue(manifest["environment"]["memory_limit_enforced"])

    @unittest.skipUnless(
        platform.system() == "Linux" and shutil.which("prlimit"),
        "requires Linux util-linux prlimit",
    )
    def test_real_linux_prlimit_enforces_rlimit_before_solver_starts(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            limit = 256 * 1024 * 1024
            fake_kissat = base / "fake-kissat"
            fake_kissat.write_text(
                "#!/usr/bin/env python3\n"
                "import resource, sys\n"
                "soft, hard = resource.getrlimit(resource.RLIMIT_AS)\n"
                f"assert soft == {limit} and hard == {limit}, (soft, hard)\n"
                "if '--version' in sys.argv:\n"
                "    print('4.0.4')\n"
                "    raise SystemExit(0)\n"
                "print('s UNKNOWN')\n"
                "raise SystemExit(0)\n",
                encoding="utf-8",
            )
            fake_kissat.chmod(fake_kissat.stat().st_mode | stat.S_IEXEC)

            out = base / "linux-limited"
            with redirect_stdout(io.StringIO()):
                rc = run_experiment_main([
                    str(out),
                    "--phase", "pilot",
                    "--configs", "000",
                    "--seeds", "1",
                    "--memory-limit-bytes", str(limit),
                    "--kissat", str(fake_kissat),
                    "--trace-driver", DRIVER,
                ])
            self.assertEqual(rc, 0)
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["environment"]["memory_limit_bytes"], limit)
            self.assertTrue(manifest["environment"]["memory_limit_enforced"])

    @unittest.skipUnless(KISSAT, "run make test-cnf-kissat to exercise real Kissat search")
    def test_real_kissat_unfixed_input_collision_on_111(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "pilot-111"
            with redirect_stdout(io.StringIO()):
                rc = run_experiment_main([
                    str(out),
                    "--phase", "pilot",
                    "--configs", "111",
                    "--seeds", "1",
                    "--timeout", "30",
                    "--kissat", KISSAT,
                    "--trace-driver", DRIVER,
                ])
            self.assertEqual(rc, 0)
            result = json.loads((out / "111" / "1" / "result.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "SAT")
            self.assertEqual(result["verified"], "yes")
            self.assertEqual(result["working_equal"], "yes")
            self.assertEqual(result["output_equal"], "yes")
            self.assertEqual(result["table1_match"], "yes")
            self.assertEqual(result["group_c_match"], "yes")
            self.assertNotEqual(result["m1_hex"], result["m2_hex"])
            self.assertGreater(result["propagations"], 0)
            self.assertGreater(result["max_rss_bytes"], 0)

            manifest = read_manifest(out / "manifest.json")
            runs = read_runs(out / "runs.csv", manifest)
            rendered = io.StringIO()
            with redirect_stdout(rendered):
                report(manifest, runs)
            text = rendered.getvalue()
            self.assertIn("1 configurations, 1 shared seeds", text)
            self.assertIn("| 111 | 1 | 0 | 0 | 0 | 0 | 100.0% |", text)
            self.assertIn("| 111 | 1 | 1/1 (100.0%) | 1/1 (100.0%) | 1/1 (100.0%) | 64.0 / 64 |", text)
            self.assertIn("(n=1)", text)
            self.assertNotIn("Paired factorial effect", text)
            self.assertNotIn("Exploratory sequential contrast", text)


if __name__ == "__main__":
    unittest.main()
