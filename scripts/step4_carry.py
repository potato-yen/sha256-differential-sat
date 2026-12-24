"""Reconstruct the step-4 modular addition of archived collisions and its carries.

Question from docs/followups/round1/FOLLOWUP_DESIGN.md (background, item 5): in formal configuration
100, 72 collisions differ from Table 1 only at Δe4 and its register copies, yet every
newly computed Δa and Δe from step 5 on matches. Why can Δe4 change?

All values are recomputed per message from the C reference trace (W and post-step
states); Python only evaluates Σ1, Ch and 32-bit additions, and checks that its
reconstruction of e4 equals the C value. Zero-based steps, bit 0 is the LSB.

Grouping. With K4 the step constant,

    e4 = d3 ⊞ h3 ⊞ Σ1(e3) ⊞ Ch(e3, f3, g3) ⊞ K4 ⊞ W4.

The modular difference δx = x' ⊟ x of e4 does not depend on the grouping. Carries
do, so the carry-in vector is reported for one explicit grouping, the final addition
e4 = R4 ⊞ W4 where R4 collects every non-W4 term (the R4 grouping of
docs/validation/table2_auxiliary_conditions.md): carry_in = e4 ⊕ R4 ⊕ W4.
"""

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess

from scripts.followup import W5_BITS, W5_RULE_BITS, pair_evidence, path_class, table1

MASK = 0xFFFFFFFF
K4 = 0x3956C25B
TABLE1_E4 = 0x20040200          # bits 9, 18, 29
TABLE1_W5 = 0x42851098          # nonzero exactly at the nine W5 condition bits
PATH_BITS = (9, 18, 29)
# δe4 = ±2^9 ± 2^18 ± 2^29, optionally + 2^31 (the sign of bit 31 is immaterial mod 2^32).
SIGNED_E4 = frozenset(
    (s9 * 2**9 + s18 * 2**18 + s29 * 2**29 + top * 2**31) & MASK
    for s9, s18, s29 in product((1, -1), repeat=3) for top in (0, 1)
)


def rotr(x, n):
    return ((x >> n) | (x << (32 - n))) & MASK


def sigma1(x):
    return rotr(x, 6) ^ rotr(x, 11) ^ rotr(x, 25)


def ch(e, f, g):
    return (e & f) ^ (~e & MASK & g)


def delta(pair):
    """Modular difference x' ⊟ x of an (M1, M2) value pair."""
    return (pair[1] - pair[0]) & MASK


def c_trace(driver, block):
    lines = subprocess.check_output([driver], input=block, timeout=10).decode().splitlines()
    schedule = [int(x, 16) for x in lines[0].split()]
    states = [[int(x, 16) for x in lines[t + 2].split()] for t in range(18)]
    return schedule, states


def step_values(schedule, states):
    """Step-4 and step-5 quantities for one message (register order a..h = 0..7)."""
    s3, s4 = states[3], states[4]
    r4 = (s3[3] + s3[7] + sigma1(s3[4]) + ch(s3[4], s3[5], s3[6]) + K4) & MASK
    e4 = (r4 + schedule[4]) & MASK
    if e4 != s4[4]:
        raise ValueError("reconstructed e4 differs from the C reference trace")
    sig = sigma1(s4[4])
    return dict(
        d3=s3[3], h3=s3[7], sigma1_e3=sigma1(s3[4]), ch4=ch(s3[4], s3[5], s3[6]),
        w4=schedule[4], r4=r4, e4=e4, carry4=e4 ^ r4 ^ schedule[4],
        sigma1_e4=sig, w5=schedule[5], ch5=ch(s4[4], s4[5], s4[6]),
        step5_sum=(sig + ch(s4[4], s4[5], s4[6]) + schedule[5]) & MASK,
    )


def runs(x):
    """Maximal runs of set bits as (low bit, length), low to high."""
    found, i = [], 0
    while i < 32:
        if (x >> i) & 1:
            j = i
            while j < 32 and (x >> j) & 1:
                j += 1
            found.append((i, j - i))
            i = j
        else:
            i += 1
    return found


def w5_bit_status(v1, v2, bit):
    """'pass', 'xor' (ΔΣ1(e4) differs from ΔW5 at this bit) or 'sign' (same Δ, same direction)."""
    holds = [((v["w5"] >> bit) & 1) != ((v["sigma1_e4"] >> bit) & 1) for v in (v1, v2)]
    if all(holds):
        return "pass"
    d_sig = ((v1["sigma1_e4"] ^ v2["sigma1_e4"]) >> bit) & 1
    d_w5 = ((v1["w5"] ^ v2["w5"]) >> bit) & 1
    return "xor" if d_sig != d_w5 else "sign"


def analyse(archive, configs, driver):
    reference = table1(driver)
    records = []
    for line in Path(archive).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["config"] not in configs:
            continue
        blocks = bytes.fromhex(row["m1_hex"]), bytes.fromhex(row["m2_hex"])
        evidence = pair_evidence(driver, *blocks, reference)
        v1, v2 = (step_values(*c_trace(driver, block)) for block in blocks)
        pair = lambda key: (v1[key], v2[key])  # noqa: E731
        xor_e4 = v1["e4"] ^ v2["e4"]
        records.append(dict(
            config=row["config"], seed=row["seed"], path=path_class(evidence["deviations"]),
            d_d3=delta(pair("d3")), d_h3=delta(pair("h3")),
            d_e4=delta(pair("e4")), xor_e4=xor_e4, runs=runs(xor_e4),
            xor_carry4=v1["carry4"] ^ v2["carry4"],
            xor_sigma1_e4=v1["sigma1_e4"] ^ v2["sigma1_e4"],
            d_step5=delta(pair("step5_sum")),
            w5=[w5_bit_status(v1, v2, bit) for bit in W5_BITS],
        ))
    return records


def rule_mechanism(record):
    status = dict(zip(W5_BITS, record["w5"]))
    rule = [status[b] for b in W5_RULE_BITS]
    if all(s == "pass" for s in rule):
        return "pass"
    return "xor" if "xor" in rule else "sign"


def summary(records):
    groups = Counter((r["config"], r["path"]) for r in records)
    out = {}
    for key in sorted(groups):
        rows = [r for r in records if (r["config"], r["path"]) == key]
        out[key] = dict(
            n=len(rows),
            zero_d3_h3=sum(r["d_d3"] == 0 and r["d_h3"] == 0 for r in rows),
            signed_e4=sum(r["d_e4"] in SIGNED_E4 for r in rows),
            table1_xor=sum(r["xor_e4"] == TABLE1_E4 for r in rows),
            xor_patterns=len({r["xor_e4"] for r in rows}),
            d_e4_values=len({r["d_e4"] for r in rows}),
            carry_free=sum(r["xor_carry4"] & ~(1 << 31) & MASK == 0 for r in rows),
            sigma_table1=sum(r["xor_sigma1_e4"] == sigma1(TABLE1_E4) for r in rows),
            step5_2_31=sum(r["d_step5"] == 1 << 31 for r in rows),
            mechanism=Counter(rule_mechanism(r) for r in rows),
            bit30=Counter(dict(zip(W5_BITS, r["w5"]))[30] for r in rows),
            run_lengths={bit: Counter(next((n for lo, n in r["runs"] if lo == bit), 0) for r in rows)
                         for bit in PATH_BITS},
        )
    return out


def format_report(stats):
    lines = [
        "| Config | Path | n | δd3 = δh3 = 0 | δe4 ∈ ±2⁹±2¹⁸±2²⁹(+2³¹) | Δe4 = 20040200 | Δe4 patterns "
        "| δe4 values | Δcarry(R4⊞W4) ⊆ {31} | ΔΣ1(e4) = Σ1(20040200) | δ(Σ1(e4)⊞Ch⊞W5) = 2³¹ |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for (config, path), s in stats.items():
        n = s["n"]
        lines.append(
            f"| {config} | {path} | {n} | {s['zero_d3_h3']}/{n} | {s['signed_e4']}/{n} | {s['table1_xor']}/{n} "
            f"| {s['xor_patterns']} | {s['d_e4_values']} | {s['carry_free']}/{n} | {s['sigma_table1']}/{n} "
            f"| {s['step5_2_31']}/{n} |")
    lines += ["", "Run of consecutive Δe4 bits starting at each Table 1 bit (length: count; 0 = bit absent).", "",
              "| Config | Path | bit 9 | bit 18 | bit 29 |", "|---|---|---|---|---|"]
    for (config, path), s in stats.items():
        cells = [", ".join(f"{k}: {v}" for k, v in sorted(s["run_lengths"][b].items())) for b in PATH_BITS]
        lines.append(f"| {config} | {path} | " + " | ".join(cells) + " |")
    lines += ["", "W5 rule outcome (eight indices): pass, fail with an XOR mismatch ΔΣ1(e4)[i] ≠ ΔW5[i] "
              "at some rule bit, or fail only because both bits flip in the same direction (sign). "
              "Bit 30 is listed separately.", "",
              "| Config | Path | rule pass | fail: xor | fail: sign only | bit 30 pass / xor / sign |",
              "|---|---|---:|---:|---:|---|"]
    for (config, path), s in stats.items():
        m, b = s["mechanism"], s["bit30"]
        lines.append(f"| {config} | {path} | {m['pass']} | {m['xor']} | {m['sign']} "
                     f"| {b['pass']} / {b['xor']} / {b['sign']} |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("archive", type=Path, help="collisions.jsonl exported by scripts.export_collisions")
    parser.add_argument("--configs", nargs="+", default=["100", "101", "110", "111"])
    parser.add_argument("--trace-driver", default="build/cnf_trace_driver")
    args = parser.parse_args(argv)
    print(format_report(summary(analyse(args.archive, set(args.configs), args.trace_driver))))


if __name__ == "__main__":
    main()
