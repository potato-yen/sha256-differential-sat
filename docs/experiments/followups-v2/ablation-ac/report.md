# Round 2 batch `ablation-ac`

Source: docs/followups/round2/FOLLOWUP_P2_ABLATION.md. Seeds 301–400 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git fa4e686be8a685e5e8375531c999277214b11193, Python 3.14.4 (batch) / 3.14.4 (report). Do not pool these runs with the formal or Round 1 batches, and do not compare them with another batch.

Reading rules: a Holm p ≥ 0.05 does not show that an effect is absent or that two variants are equivalent. Labels: − / + significant with a relative change of at least 10 %; 0a significant, point estimate and 95 % relative CI within ±10 %; 0a* significant, small estimate but CI crossing ±10 %; 0b not significant, CI within ±10 %; 0c not significant, CI crossing ±10 % (inconclusive).

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `A` | 18 | 100 / 0 / 0 / 0 | 100/100 | 81.561 | 78.268 | 1259932.5 (100) | 24/100 | 1 |
| `A+C` | 50 | 100 / 0 / 0 / 0 | 100/100 | 80.671 | 73.257 | 1094450.0 (100) | 100/100 | 1 |
| `A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10` | 36 | 100 / 0 / 0 / 0 | 100/100 | 78.745 | 78.862 | 1177540.5 (100) | 25/100 | 1 |
| `A+Cs5` | 32 | 100 / 0 / 0 / 0 | 100/100 | 95.961 | 88.831 | 1462748.5 (100) | 100/100 | 1 |

## Replication of the Round 1 path effects

Family `ablation-ac-rep:table1_full` (m = 2), event: verified on-time success with full Table 1 conformity.

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| r1 | `A` → `A+C` | 24 → 100 | +76.0 | 0 / 76 | 2.6e-23 | 5.3e-23 | yes | 24/100 → 100/100 | 5.7e-34 |
| r2 | `A` → `A+Cs5` | 24 → 100 | +76.0 | 0 / 76 | 2.6e-23 | 5.3e-23 | yes | 24/100 → 100/100 | 5.7e-34 |

Family `ablation-ac-rep:no_e4_slash` (m = 2), event: verified on-time success with no Δe4 diagonal deviation (Δe4, Δf5, Δg6, Δh7).

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| r1 | `A` → `A+C` | 24 → 100 | +76.0 | 0 / 76 | 2.6e-23 | 5.3e-23 | yes | 24/100 → 100/100 | 5.7e-34 |
| r2 | `A` → `A+Cs5` | 24 → 100 | +76.0 | 0 / 76 | 2.6e-23 | 5.3e-23 | yes | 24/100 → 100/100 | 5.7e-34 |

Exact McNemar test on the discordant seeds (b: event before only, c: after only), Holm within each family. The success-subset proportions and Fisher test separate path structure from success rate, but condition on success and are open to selection bias.

## Pre-specified primary comparisons

Family `ablation-ac-eff`, PAR2 scale (primary): unsuccessful runs count 600 s.

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| a1 | `A` → `A+C\Cs5` | -2.815 | [-10.924, +4.884] | -3.5% | [-12.7%, +6.3%] | 0.4857 | 0.9713 | 0.4908 | 0.9817 | 49 / 51 / 0 (0.9204) | -0.40 | 0 / 0 | 0c | consistent_null |
| a2 | `A+C\Cs5` → `A+C` | +1.925 | [-6.592, +10.483] | +2.4% | [-8.0%, +14.2%] | 0.6710 | 0.9713 | 0.6657 | 0.9817 | 56 / 44 / 0 (0.2713) | -0.02 | 0 / 0 | 0c | consistent_null |
| a3 | `A+Cs5` → `A+C` | -15.290 | [-25.849, -4.851] | -15.9% | [-25.4%, -5.6%] | 0.0060 | 0.0180 | 0.0050 | 0.0151 | 37 / 63 / 0 (0.0120) | -0.31 | 0 / 0 | − | robust |

Family `ablation-ac-eff`, Capped time scale, equal to RMST(300 s) under censoring at the timeout only (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| a1 | `A` → `A+C\Cs5` | -2.815 | [-10.855, +5.220] | -3.5% | [-12.3%, +6.5%] | 0.4973 | 0.9945 | 0.4923 | 0.9847 | 49 / 51 / 0 (0.9204) | -0.40 | 0 / 0 | 0c | consistent_null |
| a2 | `A+C\Cs5` → `A+C` | +1.925 | [-6.683, +10.703] | +2.4% | [-8.3%, +14.1%] | 0.6697 | 0.9945 | 0.6661 | 0.9847 | 56 / 44 / 0 (0.2713) | -0.02 | 0 / 0 | 0c | consistent_null |
| a3 | `A+Cs5` → `A+C` | -15.290 | [-25.614, -4.933] | -15.9% | [-25.3%, -5.4%] | 0.0064 | 0.0192 | 0.0046 | 0.0138 | 37 / 63 / 0 (0.0120) | -0.31 | 0 / 0 | − | robust |

Primary test: paired studentized bootstrap-t (10,000 resamples); sensitivity: paired sign-flip (100,000 draws, assumes symmetric differences). Holm correction is applied separately to each test within this family (m = 3). Intervals are uncorrected 95 % percentile intervals; the relative change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive asymmetry flag (|skewness| > 1 or censoring rates more than 10 pp apart).

## Path structure

Family `ablation-ac-path:table1_full` (m = 3), event: verified on-time success with full Table 1 conformity.

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| a1 | `A` → `A+C\Cs5` | 24 → 25 | +1.0 | 20 / 21 | 1.0000 | 1.0000 | no | 24/100 → 25/100 | 1.0000 |
| a2 | `A+C\Cs5` → `A+C` | 25 → 100 | +75.0 | 0 / 75 | 5.3e-23 | 1.6e-22 | yes | 25/100 → 100/100 | 2.9e-33 |
| a3 | `A+Cs5` → `A+C` | 100 → 100 | +0.0 | 0 / 0 | 1.0000 (b + c = 0) | 1.0000 | no | 100/100 → 100/100 | 1.0000 |

Family `ablation-ac-path:no_e4_slash` (m = 3), event: verified on-time success with no Δe4 diagonal deviation (Δe4, Δf5, Δg6, Δh7).

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| a1 | `A` → `A+C\Cs5` | 24 → 25 | +1.0 | 20 / 21 | 1.0000 | 1.0000 | no | 24/100 → 25/100 | 1.0000 |
| a2 | `A+C\Cs5` → `A+C` | 25 → 100 | +75.0 | 0 / 75 | 5.3e-23 | 1.6e-22 | yes | 25/100 → 100/100 | 2.9e-33 |
| a3 | `A+Cs5` → `A+C` | 100 → 100 | +0.0 | 0 / 0 | 1.0000 (b + c = 0) | 1.0000 | no | 100/100 → 100/100 | 1.0000 |

Exact McNemar test on the discordant seeds (b: event before only, c: after only), Holm within each family. The success-subset proportions and Fisher test separate path structure from success rate, but condition on success and are open to selection bias.

## Table 1 deviations among successes (descriptive)

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A` | 100 | Δe4: 76, Δf5: 76, Δg6: 76, Δh7: 76 |
| `A+C` | 100 | none |
| `A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10` | 100 | Δe4: 75, Δf5: 75, Δg6: 75, Δh7: 75 |
| `A+Cs5` | 100 | none |

## Frozen W5 rule (descriptive)

### `A`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 24 | 24 | 12 |
| only Δe4 and copies deviate | 76 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+Cs4+Cs6+Cs7+Cs8+Cs9+Cs10`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 25 | 25 | 9 |
| only Δe4 and copies deviate | 75 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.
