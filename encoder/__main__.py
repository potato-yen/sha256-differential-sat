"""Generate the shared mapping and the eight DIMACS instances."""

import argparse
from contextlib import suppress
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .collision import encode_collision
from .compression import STEPS


def clause_body(clauses):
    return "".join(" ".join(map(str, clause)) + " 0\n" for clause in clauses).encode("ascii")


def build_mapping(cnf, messages, base_body):
    """Serialize the variable mapping shared by every configuration and variant."""
    mapping = {
        "schema_version": 1,
        "encoding_version": 1,
        "steps": STEPS,
        "iv": "sha256-standard",
        "word_bit_order": "lsb0",
        "block_byte_order": "big-endian",
        "nvars": cnf.nvars,
        "true_literal": cnf.true,
        "base_body_sha256": sha256(base_body).hexdigest(),
        "messages": messages,
    }
    return (json.dumps(mapping, indent=2, sort_keys=True) + "\n").encode("ascii")


def write_batch(output):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output path already exists: {output}")

    cnf, messages, groups = encode_collision()
    base_body = clause_body(cnf.clauses)
    mapping_bytes = build_mapping(cnf, messages, base_body)
    mapping_hash = sha256(mapping_bytes).hexdigest()
    group_bodies = [clause_body(group) for group in groups]

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".cnf-", dir=output.parent) as scratch:
        batch = Path(scratch) / "batch"
        batch.mkdir()
        (batch / "mapping.json").write_bytes(mapping_bytes)
        for index in range(8):
            mask = f"{index:03b}"
            selected = [i for i, flag in enumerate(mask) if flag == "1"]
            count = len(cnf.clauses) + sum(len(groups[i]) for i in selected)
            with (batch / f"abc-{mask}.cnf").open("wb") as stream:
                stream.write(f"c abc {mask}\nc mapping_sha256 {mapping_hash}\np cnf {cnf.nvars} {count}\n".encode("ascii"))
                stream.write(base_body)
                for i in selected:
                    stream.write(group_bodies[i])
        # Claim the destination exclusively before publishing the completed batch.
        output.mkdir()
        try:
            batch.rename(output)
        except OSError:
            with suppress(OSError):
                output.rmdir()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the generated batch")
    args = parser.parse_args()
    try:
        write_batch(args.output)
    except OSError as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
