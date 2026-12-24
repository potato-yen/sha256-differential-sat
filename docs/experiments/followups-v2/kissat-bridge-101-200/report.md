# Round 2 batch `kissat-bridge`

Source: docs/followups/round2/FOLLOWUP_P1_CADICAL.md. Seeds 101–200 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git fa4e686be8a685e5e8375531c999277214b11193, Python 3.14.4 (batch) / 3.14.4 (report). Do not pool these runs with the formal or Round 1 batches, and do not compare them with another batch.

Reading rules: a Holm p ≥ 0.05 does not show that an effect is absent or that two variants are equivalent. Labels: − / + significant with a relative change of at least 10 %; 0a significant, point estimate and 95 % relative CI within ±10 %; 0a* significant, small estimate but CI crossing ±10 %; 0b not significant, CI within ±10 %; 0c not significant, CI crossing ±10 % (inconclusive).

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `B` | 36 | 100 / 0 / 0 / 0 | 100/100 | 3.622 | 3.218 | 40592.0 (100) | 0/100 | 100 |
| `B+Cs9+Cs10` | 38 | 100 / 0 / 0 / 0 | 100/100 | 1.683 | 1.476 | 14003.0 (100) | 0/100 | 100 |

## Pre-specified primary comparisons

Family `kissat-bridge-primary`, PAR2 scale (primary): unsuccessful runs count 600 s.

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| m5 | `B` → `B+Cs9+Cs10` | -1.939 | [-2.310, -1.579] | -53.5% | [-58.0%, -48.3%] | 1.0e-04 | 1.0e-04 | 1.0e-05 | 1.0e-05 | 11 / 89 / 0 (2.5e-16) | -0.97 | 0 / 0 | − | robust |

Family `kissat-bridge-primary`, Capped time scale, equal to RMST(300 s) under censoring at the timeout only (sensitivity).

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| m5 | `B` → `B+Cs9+Cs10` | -1.939 | [-2.312, -1.582] | -53.5% | [-58.2%, -48.2%] | 1.0e-04 | 1.0e-04 | 1.0e-05 | 1.0e-05 | 11 / 89 / 0 (2.5e-16) | -0.97 | 0 / 0 | − | robust |

Primary test: paired studentized bootstrap-t (10,000 resamples); sensitivity: paired sign-flip (100,000 draws, assumes symmetric differences). Holm correction is applied separately to each test within this family (m = 1). Intervals are uncorrected 95 % percentile intervals; the relative change uses this comparison's own before arm, resampling seed pairs jointly. ⚑ marks the descriptive asymmetry flag (|skewness| > 1 or censoring rates more than 10 pp apart).

## Table 1 deviations among successes (descriptive)

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `B` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 95, ΔW8: 100 |
| `B+Cs9+Cs10` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 95, ΔW8: 100 |
