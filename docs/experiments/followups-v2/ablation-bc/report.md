# Round 2 batch `ablation-bc`

Source: docs/followups/round2/FOLLOWUP_P2_ABLATION.md. Seeds 301–400 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git fa4e686be8a685e5e8375531c999277214b11193, Python 3.14.4 (batch) / 3.14.4 (report). Do not pool these runs with the formal or Round 1 batches, and do not compare them with another batch.

Reading rules: a Holm p ≥ 0.05 does not show that an effect is absent or that two variants are equivalent. Labels: − / + significant with a relative change of at least 10 %; 0a significant, point estimate and 95 % relative CI within ±10 %; 0a* significant, small estimate but CI crossing ±10 %; 0b not significant, CI within ±10 %; 0c not significant, CI crossing ±10 % (inconclusive).

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `B` | 36 | 100 / 0 / 0 / 0 | 100/100 | 4.296 | 3.954 | 47238.5 (100) | 0/100 | 100 |
| `B+C` | 68 | 100 / 0 / 0 / 0 | 100/100 | 2.060 | 2.013 | 17380.0 (100) | 0/100 | 100 |
| `B+Cs10` | 37 | 100 / 0 / 0 / 0 | 100/100 | 2.494 | 2.170 | 22104.0 (100) | 0/100 | 100 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 66 | 100 / 0 / 0 / 0 | 100/100 | 4.255 | 4.223 | 55753.5 (100) | 0/100 | 100 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs10` | 67 | 100 / 0 / 0 / 0 | 100/100 | 2.849 | 2.394 | 25720.5 (100) | 0/100 | 100 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs9` | 67 | 100 / 0 / 0 / 0 | 100/100 | 3.064 | 2.278 | 22159.0 (100) | 0/100 | 100 |
| `B+Cs9` | 37 | 100 / 0 / 0 / 0 | 100/100 | 2.764 | 2.212 | 21359.0 (100) | 0/100 | 100 |
| `B+Cs9+Cs10` | 38 | 100 / 0 / 0 / 0 | 100/100 | 1.661 | 1.407 | 13759.5 (100) | 0/100 | 100 |

## Replication of the Round 1 baseline effects

Family `ablation-bc-rep`, PAR2 scale (primary): unsuccessful runs count 600 s.

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| r1 | `B` → `B+C` | -2.236 | [-2.688, -1.796] | -52.1% | [-57.2%, -46.2%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 17 / 83 / 0 (1.3e-11) | -0.79 | 0 / 0 | − | robust |
| r2 | `B` → `B+Cs9+Cs10` | -2.635 | [-3.076, -2.205] | -61.3% | [-65.4%, -56.6%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 10 / 90 / 0 (3.1e-17) | -0.64 | 0 / 0 | − | robust |

Family `ablation-bc-rep`, Capped time scale, equal to RMST(300 s) under censoring at the timeout only (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| r1 | `B` → `B+C` | -2.236 | [-2.692, -1.800] | -52.1% | [-57.3%, -46.1%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 17 / 83 / 0 (1.3e-11) | -0.79 | 0 / 0 | − | robust |
| r2 | `B` → `B+Cs9+Cs10` | -2.635 | [-3.078, -2.207] | -61.3% | [-65.4%, -56.5%] | 1.0e-04 | 0.0002 | 1.0e-05 | 2.0e-05 | 10 / 90 / 0 (3.1e-17) | -0.64 | 0 / 0 | − | robust |

Primary test: paired studentized bootstrap-t (10,000 resamples); sensitivity: paired sign-flip (100,000 draws, assumes symmetric differences). Holm correction is applied separately to each test within this family (m = 2). Intervals are uncorrected 95 % percentile intervals; the relative change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive asymmetry flag (|skewness| > 1 or censoring rates more than 10 pp apart).

Replication gate: **passed**, every replication change is a significant decrease.

## Pre-specified primary comparisons

Family `ablation-bc-primary`, PAR2 scale (primary): unsuccessful runs count 600 s.

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| c1 | `B` → `B+C\Cs9+Cs10` | -0.041 | [-0.636, +0.554] | -1.0% | [-13.5%, +13.5%] | 0.8878 | 0.8878 | 0.8941 | 0.8941 | 52 / 48 / 0 (0.7644) | -0.46 | 0 / 0 | 0c | consistent_null |
| c2 | `B+C\Cs9+Cs10` → `B+C` | -2.195 | [-2.608, -1.793] | -51.6% | [-56.8%, -45.5%] | 1.0e-04 | 0.0003 | 1.0e-05 | 3.0e-05 | 17 / 83 / 0 (1.3e-11) | -0.53 | 0 / 0 | − | robust |
| c3 | `B+Cs9+Cs10` → `B+C` | +0.399 | [+0.242, +0.559] | +24.0% | [+14.1%, +35.2%] | 1.0e-04 | 0.0003 | 1.0e-05 | 3.0e-05 | 70 / 30 / 0 (7.9e-05) | +0.18 | 0 / 0 | + | robust |

Family `ablation-bc-primary`, Capped time scale, equal to RMST(300 s) under censoring at the timeout only (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| c1 | `B` → `B+C\Cs9+Cs10` | -0.041 | [-0.645, +0.545] | -1.0% | [-13.5%, +13.9%] | 0.8849 | 0.8849 | 0.8915 | 0.8915 | 52 / 48 / 0 (0.7644) | -0.46 | 0 / 0 | 0c | consistent_null |
| c2 | `B+C\Cs9+Cs10` → `B+C` | -2.195 | [-2.623, -1.791] | -51.6% | [-56.8%, -45.8%] | 1.0e-04 | 0.0003 | 1.0e-05 | 3.0e-05 | 17 / 83 / 0 (1.3e-11) | -0.53 | 0 / 0 | − | robust |
| c3 | `B+Cs9+Cs10` → `B+C` | +0.399 | [+0.243, +0.558] | +24.0% | [+14.1%, +34.9%] | 1.0e-04 | 0.0003 | 2.0e-05 | 4.0e-05 | 70 / 30 / 0 (7.9e-05) | +0.18 | 0 / 0 | + | robust |

Primary test: paired studentized bootstrap-t (10,000 resamples); sensitivity: paired sign-flip (100,000 draws, assumes symmetric differences). Holm correction is applied separately to each test within this family (m = 3). Intervals are uncorrected 95 % percentile intervals; the relative change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive asymmetry flag (|skewness| > 1 or censoring rates more than 10 pp apart).

## Path structure

Family `ablation-bc-path` (m = 1), event: verified on-time success with no ΔW4, ΔW5 or ΔW7 deviation.

| ID | Change | Event before → after (of 100) | Δ (pp) | b / c | p McNemar | Holm p | Holm p < 0.05 and \|Δ\| ≥ 10 pp | Among successes before → after | p Fisher |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| p1 | `B` → `B+C\Cs9+Cs10` | 0 → 100 | +100.0 | 0 / 100 | 1.6e-30 | 1.6e-30 | yes | 0/100 → 100/100 | 2.2e-59 |

Exact McNemar test on the discordant seeds (b: event before only, c: after only), Holm within each family. The success-subset proportions and Fisher test separate path structure from success rate, but condition on success and are open to selection bias.

## Secondary and exploratory comparisons

Family `ablation-bc-sub`, PAR2 scale (primary): unsuccessful runs count 600 s.

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| s1 | `B` → `B+Cs9` | -1.532 | [-2.063, -1.013] | -35.7% | [-44.3%, -25.4%] | 1.0e-04 | 0.0005 | 1.0e-05 | 5.0e-05 | 28 / 72 / 0 (1.3e-05) | -0.25 | 0 / 0 | − | robust |
| s2 | `B` → `B+Cs10` | -1.802 | [-2.291, -1.302] | -41.9% | [-49.3%, -33.3%] | 1.0e-04 | 0.0005 | 1.0e-05 | 5.0e-05 | 24 / 76 / 0 (1.8e-07) | -0.33 | 0 / 0 | − | robust |
| s3 | `B+C\Cs9` → `B+C` | -0.789 | [-1.083, -0.502] | -27.7% | [-35.3%, -19.1%] | 1.0e-04 | 0.0005 | 1.0e-05 | 5.0e-05 | 33 / 67 / 0 (0.0009) | -0.68 | 0 / 0 | − | robust |
| s4 | `B+C\Cs10` → `B+C` | -1.005 | [-1.307, -0.719] | -32.8% | [-39.0%, -25.6%] | 1.0e-04 | 0.0005 | 1.0e-05 | 5.0e-05 | 25 / 75 / 0 (5.6e-07) | -1.06 ⚑ | 0 / 0 | − | robust |
| c2−r2 | (`B+C\Cs9+Cs10` → `B+C`) − (`B` → `B+Cs9+Cs10`) | +0.440 | [-0.162, +1.068] | — | — | 0.1682 | 0.1682 | 0.1713 | 0.1713 | 51 / 49 / 0 (0.9204) | +0.30 | — | n/a | consistent_null |

Primary test: paired studentized bootstrap-t (10,000 resamples); sensitivity: paired sign-flip (100,000 draws, assumes symmetric differences). Holm correction is applied separately to each test within this family (m = 5). Intervals are uncorrected 95 % percentile intervals; the relative change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive asymmetry flag (|skewness| > 1 or censoring rates more than 10 pp apart).

Secondary family: report it as exploratory; it does not dilute or support the primary family.

## Table 1 deviations among successes (descriptive)

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `B` | 100 | ΔW4: 99, ΔW5: 100, ΔW6: 100, ΔW7: 94, ΔW8: 100 |
| `B+C` | 100 | ΔW6: 100, ΔW8: 99 |
| `B+Cs10` | 100 | ΔW4: 99, ΔW5: 100, ΔW6: 100, ΔW7: 93, ΔW8: 98 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 100 | ΔW6: 100, ΔW8: 99 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs10` | 100 | ΔW6: 100, ΔW8: 100 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8+Cs9` | 100 | ΔW6: 100, ΔW8: 99 |
| `B+Cs9` | 100 | ΔW4: 100, ΔW5: 99, ΔW6: 100, ΔW7: 96, ΔW8: 100 |
| `B+Cs9+Cs10` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 95, ΔW8: 100 |
