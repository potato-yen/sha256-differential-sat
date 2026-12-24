# CaDiCaL formal batch

Source: docs/followups/round2/FOLLOWUP_P1_CADICAL.md. CaDiCaL 2.2.1 (commit 4198d817d0dc, g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `-Wall -Wextra -O3 -DNDEBUG`), options `default`. Seeds 101–200 (100), timeout 300 s, 12 workers, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git fa4e686be8a685e5e8375531c999277214b11193, Python 3.14.4 (batch) / 3.14.4 (report). Report apart from every Kissat batch.

## Outcomes

| Variant (ABC) | SAT / UNKNOWN / TIMEOUT | Late SAT | Success | Mean PAR2 (s) | Verified times min / median / max (s) | Median conflicts (n) | Peak RSS (MB, monitor) | Full Table 1 / success | ΔW patterns |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A` (100) | 100 / 0 / 0 | 0 | 100/100 | 43.297 | 23.628 / 37.380 / 89.414 | 561942.5 (100) | 66.4 | 30/100 | 1 |
| `A+B` (110) | 100 / 0 / 0 | 0 | 100/100 | 8.511 | 3.706 / 8.159 / 16.284 | 81059.0 (100) | 66.4 | 100/100 | 1 |
| `A+B+C` (111) | 100 / 0 / 0 | 0 | 100/100 | 2.931 | 2.205 / 2.723 / 4.374 | 17189.0 (100) | 66.4 | 100/100 | 1 |
| `A+C` (101) | 100 / 0 / 0 | 0 | 100/100 | 57.865 | 22.630 / 56.759 / 127.893 | 789308.5 (100) | 66.4 | 100/100 | 1 |
| `B` (010) | 100 / 0 / 0 | 0 | 100/100 | 7.479 | 3.320 / 5.779 / 16.987 | 43628.0 (100) | 66.4 | 0/100 | 100 |
| `B+C` (011) | 100 / 0 / 0 | 0 | 100/100 | 0.674 | 0.601 / 0.666 / 0.870 | 1011.0 (100) | 66.4 | 0/100 | 1 |
| `B+Cs9+Cs10` | 100 / 0 / 0 | 0 | 100/100 | 1.651 | 1.502 / 1.665 / 1.802 | 7175.0 (100) | 66.4 | 0/100 | 1 |
| `C` (001) | 0 / 0 / 100 | 0 | 0/100 | 600.000 | — | 2728496.0 (100) | 103.5 | — | — |
| `none` (000) | 83 / 0 / 17 | 0 | 83/100 | 206.236 | 12.023 / 110.489 / 298.578 | 1093832.0 (100) | 99.3 | 0/83 | 83 |

PAR2 counts unsuccessful runs as twice the timeout; Late SAT counts as unsuccessful. Conflict medians use every run that reported statistics, so timed-out runs are truncated by the timeout. Peak RSS is CaDiCaL's own figure (on macOS 1024 times too large; resource monitor only).

## Seed sensitivity of each variant (decision D5)

CaDiCaL runs with its default options (locked before this batch). Its seed first reaches the search at the first random walk, so `B+C`, `B+Cs9+Cs10` ran **one identical search for all 100 seeds**: for these the seeds are one measurement repeated, not independent searches, and inference about them generalizes to that search alone.

- Contrasts whose **both** arms are deterministic (b2): their spread is wall-clock timing only. Read the point estimate, not the interval, as evidence about search.
- Contrasts with one deterministic arm (a2, a6, b1, x4): the varying arm still carries real search variation.
- Low randomization is a property of the solver's design. Differing conflict counts would not have shown that seeds are statistically independent either.

## Family P1-A: conditional simple effects (M1, M2, M3)

Family `P1-A` (m = 8), PAR2 (primary).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| a1 | `none` → `B` | -198.757 | [-237.338, -161.984] | -96.4% | [-97.1%, -95.4%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.28 ⚑ | 17 / 0 | − | robust |
| a2 | `C` → `B+C` | -599.326 | [-599.332, -599.318] | -99.9% | [-99.9%, -99.9%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | +1.82 ⚑ | 100 / 0 | − | robust |
| a3 | `A` → `A+B` | -34.787 | [-38.472, -31.252] | -80.3% | [-82.4%, -78.1%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.03 ⚑ | 0 / 0 | − | robust |
| a4 | `A+C` → `A+B+C` | -54.934 | [-59.228, -50.741] | -94.9% | [-95.3%, -94.5%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.70 | 0 / 0 | − | robust |
| a5 | `none` → `C` | +393.764 | [+355.586, +429.763] | +190.9% | [+144.8%, +255.0%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 83 / 0 / 17 (2.1e-25) | -1.28 ⚑ | 17 / 100 | + | robust |
| a6 | `B` → `B+C` | -6.805 | [-7.559, -6.086] | -91.0% | [-91.8%, -90.0%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.07 ⚑ | 0 / 0 | − | robust |
| a7 | `A+B` → `A+B+C` | -5.580 | [-6.101, -5.075] | -65.6% | [-68.0%, -62.8%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.64 | 0 / 0 | − | robust |
| a8 | `B` → `A+B` | +1.031 | [+0.181, +1.896] | +13.8% | [+1.8%, +27.1%] | 0.0236 | 0.0236 | 0.0220 | 0.0220 | 65 / 35 / 0 (0.0035) | -0.53 | 0 / 0 | + | robust |

Family `P1-A` (m = 8), capped time = RMST(300 s) (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| a1 | `none` → `B` | -147.757 | [-167.742, -128.820] | -95.2% | [-95.9%, -94.3%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.40 ⚑ | 17 / 0 | − | robust |
| a2 | `C` → `B+C` | -299.326 | [-299.332, -299.318] | -99.8% | [-99.8%, -99.8%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | +1.82 ⚑ | 100 / 0 | − | robust |
| a3 | `A` → `A+B` | -34.787 | [-38.419, -31.310] | -80.3% | [-82.4%, -78.2%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.03 ⚑ | 0 / 0 | − | robust |
| a4 | `A+C` → `A+B+C` | -54.934 | [-59.228, -50.764] | -94.9% | [-95.3%, -94.5%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.70 | 0 / 0 | − | robust |
| a5 | `none` → `C` | +144.764 | [+125.395, +163.624] | +93.3% | [+71.6%, +120.7%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 83 / 0 / 17 (2.1e-25) | -0.40 ⚑ | 17 / 100 | + | robust |
| a6 | `B` → `B+C` | -6.805 | [-7.569, -6.078] | -91.0% | [-91.8%, -90.0%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.07 ⚑ | 0 / 0 | − | robust |
| a7 | `A+B` → `A+B+C` | -5.580 | [-6.103, -5.068] | -65.6% | [-68.0%, -63.0%] | 1.0e-04 | 0.0008 | 1.0e-05 | 8.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.64 | 0 / 0 | − | robust |
| a8 | `B` → `A+B` | +1.031 | [+0.178, +1.896] | +13.8% | [+2.0%, +27.6%] | 0.0214 | 0.0214 | 0.0223 | 0.0223 | 65 / 35 / 0 (0.0035) | -0.53 | 0 / 0 | + | robust |

## Family P1-B: redundant unit clauses (M5)

Family `P1-B` (m = 2), PAR2 (primary).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| b1 | `B` → `B+Cs9+Cs10` | -5.828 | [-6.590, -5.102] | -77.9% | [-80.0%, -75.6%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.07 ⚑ | 0 / 0 | − | robust |
| b2 | `B+Cs9+Cs10` → `B+C` | -0.977 | [-0.987, -0.967] | -59.2% | [-59.5%, -58.8%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 0 / 100 / 0 (1.6e-30) | +0.21 | 0 / 0 | − | robust |

Family `P1-B` (m = 2), capped time = RMST(300 s) (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| b1 | `B` → `B+Cs9+Cs10` | -5.828 | [-6.589, -5.120] | -77.9% | [-80.0%, -75.6%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.07 ⚑ | 0 / 0 | − | robust |
| b2 | `B+Cs9+Cs10` → `B+C` | -0.977 | [-0.988, -0.967] | -59.2% | [-59.5%, -58.8%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 0 / 100 / 0 (1.6e-30) | +0.21 | 0 / 0 | − | robust |

## Family P1-A′: factorial effects and M2 reversals (one-sample, m = 9)

PAR2 (primary).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| A | A | -175.446 | [-185.152, -166.429] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.23 ⚑ | — | n/a | robust |
| B | B | -221.951 | [-231.887, -212.378] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | -1.28 ⚑ | — | n/a | robust |
| C | C | +98.987 | [+89.382, +107.943] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 88 / 12 / 0 (1.9e-15) | -1.28 ⚑ | — | n/a | robust |
| A × B | A × B | +354.181 | [+336.185, +373.472] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 100 / 0 / 0 (1.6e-30) | +1.22 ⚑ | — | n/a | robust |
| A × C | A × C | -188.985 | [-206.834, -169.888] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 9 / 91 / 0 (3.3e-18) | +1.20 ⚑ | — | n/a | robust |
| B × C | B × C | -210.358 | [-229.021, -190.170] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 5 / 95 / 0 (1.3e-22) | +1.29 ⚑ | — | n/a | robust |
| A × B × C | A × B × C | +380.421 | [+340.939, +417.212] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 91 / 9 / 0 (3.3e-18) | -1.18 ⚑ | — | n/a | robust |
| rev-B | (B→B+C) − (none→C) | -400.569 | [-436.857, -361.651] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | +1.28 ⚑ | — | n/a | robust |
| rev-AB | (A+B→A+B+C) − (none→C) | -399.343 | [-436.021, -360.685] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | +1.28 ⚑ | — | n/a | robust |

capped time (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| A | A | -87.696 | [-92.564, -82.924] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.27 | — | n/a | robust |
| B | B | -134.201 | [-139.318, -129.131] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | -0.50 | — | n/a | robust |
| C | C | +36.737 | [+31.824, +41.716] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 86 / 14 / 0 (8.3e-14) | -0.39 | — | n/a | robust |
| A × B | A × B | +178.681 | [+168.774, +188.929] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 100 / 0 / 0 (1.6e-30) | +0.27 | — | n/a | robust |
| A × C | A × C | -64.485 | [-74.457, -54.482] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 17 / 83 / 0 (1.3e-11) | +0.33 | — | n/a | robust |
| B × C | B × C | -85.858 | [-95.741, -75.934] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 6 / 94 / 0 (2.0e-21) | +0.42 | — | n/a | robust |
| A × B × C | A × B × C | +131.421 | [+111.152, +152.062] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 83 / 17 / 0 (1.3e-11) | -0.32 | — | n/a | robust |
| rev-B | (B→B+C) − (none→C) | -151.569 | [-170.786, -131.946] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | +0.40 | — | n/a | robust |
| rev-AB | (A+B→A+B+C) − (none→C) | -150.343 | [-169.154, -131.185] | — | — | 1.0e-04 | 0.0009 | 1.0e-05 | 9.0e-05 | 0 / 100 / 0 (1.6e-30) | +0.40 | — | n/a | robust |

Per-seed contrasts weighted as summarize_experiment.factorial_effects (divisors 4 / 2 / 1). The 10 % relative threshold does not apply, so the label is n/a; read the sign, CI and Holm p.

## Family P1-C: path structure (M4, m = 2)

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| p1 | `B` → `B+C` (w457_zero) | 0 → 100 | +100.0 | 0 / 100 | 1.6e-30 | 3.2e-30 | yes | 0/100 → 100/100 | 2.2e-59 |
| p2 | `A` → `A+C` (no_e4_slash) | 30 → 100 | +70.0 | 0 / 70 | 1.7e-21 | 1.7e-21 | yes | 30/100 → 100/100 | 5.8e-30 |

Exact McNemar over all seeds; the success-subset proportions and Fisher test separate structure from success rate but condition on success.

## Frozen W5 rule on `A` (pre-specified descriptive replication)

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 30 | 30 | 14 |
| only Δe4 and copies deviate | 70 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

Only successful runs can be classified; timeouts may bias the counts.

## Exploratory edges (not confirmatory)

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| x1 | `none` → `A` | -162.939 | [-202.385, -127.154] | -79.0% | [-82.5%, -74.2%] | 1.0e-04 | 0.0004 | 1.0e-05 | 4.0e-05 | 11 / 89 / 0 (2.5e-16) | -1.23 ⚑ | 17 / 0 | − | robust |
| x2 | `C` → `A+C` | -542.135 | [-546.339, -537.876] | -90.4% | [-91.1%, -89.6%] | 1.0e-04 | 0.0004 | 1.0e-05 | 4.0e-05 | 0 / 100 / 0 (1.6e-30) | +0.71 ⚑ | 100 / 0 | − | robust |
| x3 | `A` → `A+C` | +14.568 | [+9.196, +20.113] | +33.6% | [+19.8%, +48.7%] | 1.0e-04 | 0.0004 | 1.0e-05 | 4.0e-05 | 69 / 31 / 0 (0.0002) | +0.22 | 0 / 0 | + | robust |
| x4 | `B+C` → `A+B+C` | +2.257 | [+2.142, +2.377] | +334.6% | [+316.6%, +352.7%] | 1.0e-04 | 0.0004 | 1.0e-05 | 4.0e-05 | 100 / 0 / 0 (1.6e-30) | +0.76 | 0 / 0 | + | robust |

Holm within these four edges only; label every result exploratory.

## Table 1 deviations among successes (descriptive)

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A` | 100 | Δe4: 70, Δf5: 70, Δg6: 70, Δh7: 70 |
| `A+B` | 100 | none |
| `A+B+C` | 100 | none |
| `A+C` | 100 | none |
| `B` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 94, ΔW8: 99 |
| `B+C` | 100 | ΔW6: 100, ΔW8: 100 |
| `B+Cs9+Cs10` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 100, ΔW8: 100 |
| `C` | 0 | none |
| `none` | 83 | ΔW0: 83, Δa0: 83, Δe0: 83, ΔW1: 83, Δa1: 83, Δb1: 83, Δe1: 83, Δf1: 83, ΔW2: 83, Δa2: 83, Δb2: 83, Δc2: 83, Δe2: 83, Δf2: 83, Δg2: 83, ΔW3: 83, Δa3: 83, Δb3: 83, Δc3: 83, Δd3: 83, Δe3: 83, Δf3: 83, Δg3: 83, Δh3: 83, ΔW4: 83, Δa4: 83, Δb4: 83, Δc4: 83, Δd4: 83, Δe4: 83, Δf4: 83, Δg4: 83, Δh4: 83, ΔW5: 83, Δa5: 83, Δb5: 83, Δc5: 83, Δd5: 83, Δe5: 83, Δf5: 83, Δg5: 83, Δh5: 83, ΔW6: 83, Δa6: 83, Δb6: 83, Δc6: 83, Δd6: 83, Δe6: 83, Δf6: 83, Δg6: 83, Δh6: 83, ΔW7: 83, Δa7: 83, Δb7: 83, Δc7: 83, Δd7: 83, Δe7: 83, Δf7: 83, Δg7: 83, Δh7: 83, ΔW8: 83, Δa8: 83, Δb8: 83, Δc8: 83, Δd8: 83, Δe8: 83, Δf8: 83, Δg8: 83, Δh8: 83, ΔW9: 83, Δa9: 83, Δb9: 83, Δc9: 83, Δd9: 83, Δe9: 83, Δf9: 83, Δg9: 83, Δh9: 83, ΔW10: 83, Δb10: 83, Δc10: 83, Δd10: 83, Δe10: 83, Δf10: 83, Δg10: 83, Δh10: 83, ΔW11: 83, Δc11: 83, Δd11: 83, Δe11: 83, Δf11: 83, Δg11: 83, Δh11: 83, ΔW12: 83, Δd12: 83, Δe12: 83, Δf12: 83, Δg12: 83, Δh12: 83, ΔW13: 83, Δe13: 83, Δf13: 83, Δg13: 83, Δh13: 83, ΔW14: 83, Δf14: 83, Δg14: 83, Δh14: 83, ΔW15: 83, Δg15: 83, Δh15: 83, ΔW16: 83, Δh16: 83, ΔW17: 83 |
