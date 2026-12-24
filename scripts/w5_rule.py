"""Evaluate the frozen W5 eight-index rule on archived collisions.

Every pair is recomputed by the C reference driver; the archive only supplies the
message blocks. Use this to reproduce the post hoc observation in
docs/followups/round1/FOLLOWUP_DESIGN.md (background, item 6) on formal configuration 100. A
hold-out test needs fresh seeds: see scripts/run_followup.py --plan w5-holdout.
"""

import argparse
import json
from pathlib import Path

from scripts.followup import format_w5_table, pair_evidence, table1, w5_table


def archive_records(path, config, driver):
    reference = table1(driver)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["config"] != config:
            continue
        evidence = pair_evidence(driver, bytes.fromhex(row["m1_hex"]), bytes.fromhex(row["m2_hex"]), reference)
        verdict = evidence["verdict"]
        if not (verdict["distinct"] and verdict["working_equal"] and verdict["output_equal"]):
            raise ValueError(f"{row['phase']} {config}/{row['seed']} is not a verified collision")
        yield evidence["deviations"], evidence["flags"], f"{row['phase']} {config} seed {row['seed']}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="collisions.jsonl exported by scripts.export_collisions")
    parser.add_argument("--config", default="100", help="ABC configuration to evaluate (default 100)")
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    args = parser.parse_args(argv)
    counts, counterexamples = w5_table(archive_records(args.archive, args.config, args.trace_driver))
    print(f"# W5 rule on {args.archive} (config {args.config}, post hoc)\n")
    print(format_w5_table(counts, counterexamples))


if __name__ == "__main__":
    main()
