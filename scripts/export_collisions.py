"""Reverify the attempts selected by a published experiment and export JSONL."""

import argparse
import csv
import json
from pathlib import Path
import re
import subprocess

from scripts.run_experiment import atomic_write, csv_row, verify_collision_pair
from scripts.summarize_experiment import read_manifest, read_runs


ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("phase", "config", "seed", "attempt", "m1_hex", "m2_hex",
          "working_state", "compression_output")


def verify_record(record):
    blocks = []
    for field in ("m1_hex", "m2_hex"):
        value = record[field]
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{128}", value):
            raise ValueError(f"invalid 512-bit block in {field}")
        blocks.append(bytes.fromhex(value))

    verdict = verify_collision_pair(ROOT / "build/cnf_trace_driver", record["config"], *blocks)
    expected = {
        "working_state": verdict["m1_working"],
        "compression_output": verdict["m1_output"],
    }
    for field in ("working_equal", "output_equal", "group_a_match", "group_b_match",
                  "group_c_match", "table1_match"):
        expected[field] = "yes" if verdict[field] else "no"
    for field in ("table1_words", "group_c_m1_satisfied", "group_c_m2_satisfied",
                  "group_c_satisfied"):
        expected[field] = verdict[field]
    for field, value in expected.items():
        if record[field] != value:
            raise ValueError(f"{field} recorded {record[field]!r}, C computed {value!r}")


def export(source, output=None):
    manifest = read_manifest(source / "manifest.json")
    phase = manifest["phase"]
    published = ROOT / "docs/experiments" / phase
    for name in ("manifest.json", "runs.csv"):
        if (source / name).read_bytes() != (published / name).read_bytes():
            raise ValueError(f"{source / name} differs from {published / name}")

    path = published / "runs.csv"
    runs = read_runs(path, manifest)
    records = []
    with path.open(encoding="utf-8", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            config, seed = row["config"], int(row["seed"])
            attempt = row["attempt"]
            if row["phase"] != phase or not re.fullmatch(r"attempt-[\w-]+", attempt):
                raise ValueError(f"{path}:{line} invalid phase or attempt")
            result = source / config / str(seed) / attempt / "result.json"
            try:
                record = json.loads(result.read_text(encoding="utf-8"))
                for field, value in csv_row(record).items():
                    if str(value) != row[field]:
                        raise ValueError(f"{field} differs from {path}:{line}")
                if type(record["seed"]) is not int or record["config"] != config:
                    raise ValueError("invalid seed or config type")
                if runs[config, seed].success(manifest["timeout_seconds"]):
                    if record.get("error") or not record.get("finished_at"):
                        raise ValueError("incomplete or erroneous SAT result")
                    verify_record(record)
                    records.append({field: record[field] for field in FIELDS})
            except (ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                raise ValueError(f"{result}: {error}") from error

    records.sort(key=lambda r: (r["config"], r["seed"]))
    directory = output or published
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "collisions.jsonl"
    atomic_write(target, lambda stream: stream.writelines(json.dumps(r) + "\n" for r in records))
    print(f"{phase} {len(records)}/{len(runs)} -> {target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory containing manifest.json and runs.csv")
    parser.add_argument("--output-dir", type=Path, help="defaults to docs/experiments/<phase>")
    args = parser.parse_args()
    try:
        export(args.source, args.output_dir)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
