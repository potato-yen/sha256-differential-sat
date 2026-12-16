# Follow-up batch `c-random` (exploratory)

Source: docs/FOLLOWUP_DESIGN.md. Seeds 201–300 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git a5e41a581469afb11ac0556561c346a3de3b063e. Do not pool these runs with the formal batch.

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `A` | 18 | 100 / 0 / 0 / 0 | 100/100 | 93.611 | 86.454 | 1351038.5 (100) | 34/100 | 1 |
| `A+B` | 54 | 100 / 0 / 0 / 0 | 100/100 | 4.802 | 4.589 | 69763.5 (100) | 100/100 | 1 |
| `A+B+C` | 86 | 100 / 0 / 0 / 0 | 100/100 | 2.272 | 2.167 | 23016.5 (100) | 100/100 | 1 |
| `A+B+R0` | 86 | 100 / 0 / 0 / 0 | 100/100 | 5.300 | 5.225 | 74380.5 (100) | 100/100 | 1 |
| `A+B+R1` | 86 | 100 / 0 / 0 / 0 | 100/100 | 5.164 | 4.940 | 71341.0 (100) | 100/100 | 1 |
| `A+B+R2` | 86 | 100 / 0 / 0 / 0 | 100/100 | 5.037 | 4.916 | 66417.0 (100) | 100/100 | 1 |
| `A+B+R3` | 86 | 100 / 0 / 0 / 0 | 100/100 | 5.199 | 4.907 | 65924.5 (100) | 100/100 | 1 |
| `A+B+R4` | 86 | 100 / 0 / 0 / 0 | 100/100 | 5.576 | 5.825 | 81349.5 (100) | 100/100 | 1 |
| `A+C` | 50 | 100 / 0 / 0 / 0 | 100/100 | 86.173 | 78.487 | 1122162.5 (100) | 100/100 | 1 |
| `A+R0` | 50 | 100 / 0 / 0 / 0 | 100/100 | 133.739 | 131.068 | 1832764.5 (100) | 75/100 | 1 |
| `A+R1` | 50 | 100 / 0 / 0 / 0 | 100/100 | 116.404 | 116.946 | 1702723.5 (100) | 66/100 | 1 |
| `A+R2` | 50 | 100 / 0 / 0 / 0 | 100/100 | 121.763 | 116.018 | 1601676.5 (100) | 78/100 | 1 |
| `A+R3` | 50 | 100 / 0 / 0 / 0 | 100/100 | 135.933 | 136.381 | 1977463.0 (100) | 40/100 | 1 |
| `A+R4` | 50 | 100 / 0 / 0 / 0 | 100/100 | 124.187 | 123.339 | 1714828.5 (100) | 61/100 | 1 |
| `B` | 36 | 100 / 0 / 0 / 0 | 100/100 | 3.928 | 3.607 | 41399.5 (100) | 0/100 | 100 |
| `B+C` | 68 | 100 / 0 / 0 / 0 | 100/100 | 2.124 | 2.103 | 18693.5 (100) | 0/100 | 100 |
| `B+R0` | 68 | 100 / 0 / 0 / 0 | 100/100 | 5.395 | 4.970 | 57948.0 (100) | 0/100 | 100 |
| `B+R1` | 68 | 100 / 0 / 0 / 0 | 100/100 | 5.223 | 4.955 | 59964.5 (100) | 0/100 | 100 |
| `B+R2` | 68 | 100 / 0 / 0 / 0 | 100/100 | 5.341 | 4.763 | 56583.0 (100) | 0/100 | 100 |
| `B+R3` | 68 | 100 / 0 / 0 / 0 | 100/100 | 5.294 | 5.224 | 63366.0 (100) | 0/100 | 100 |
| `B+R4` | 68 | 100 / 0 / 0 / 0 | 100/100 | 6.390 | 6.592 | 84797.0 (100) | 0/100 | 100 |
| `C` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3524349.0 (100) | — | — |
| `R0` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3515151.0 (100) | — | — |
| `R1` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3490747.5 (100) | — | — |
| `R2` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3470370.0 (100) | — | — |
| `R3` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3459315.0 (100) | — | — |
| `R4` | 32 | 0 / 0 / 0 / 100 | 0/100 | 600.000 | — | 3516401.5 (100) | — | — |
| `none` | 0 | 94 / 0 / 0 / 6 | 94/100 | 118.835 | 75.854 | 888529.5 (100) | 0/94 | 94 |

PAR2 counts unsuccessful runs as twice the timeout. Conflict medians use every run that reported statistics, so timed-out runs contribute counts truncated by the timeout.

## Paired contrasts

| Change | Success Δ (pp) | Mean PAR2 Δ (s) | 95% paired interval (s) | lower / higher / tied |
|---|---:|---:|---:|---:|
| `none` → `C` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `none` → `R0` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `none` → `R1` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `none` → `R2` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `none` → `R3` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `none` → `R4` | -94.0 | +481.165 | [+453.235, +505.758] | 0 / 94 / 6 |
| `A` → `A+C` | +0.0 | -7.439 | [-17.850, +2.791] | 58 / 42 / 0 |
| `A` → `A+R0` | +0.0 | +40.128 | [+29.511, +50.223] | 20 / 80 / 0 |
| `A` → `A+R1` | +0.0 | +22.793 | [+12.504, +32.875] | 35 / 65 / 0 |
| `A` → `A+R2` | +0.0 | +28.151 | [+17.278, +39.357] | 27 / 73 / 0 |
| `A` → `A+R3` | +0.0 | +42.322 | [+31.293, +53.574] | 24 / 76 / 0 |
| `A` → `A+R4` | +0.0 | +30.575 | [+20.414, +40.350] | 25 / 75 / 0 |
| `B` → `B+C` | +0.0 | -1.803 | [-2.217, -1.404] | 84 / 16 / 0 |
| `B` → `B+R0` | +0.0 | +1.467 | [+0.816, +2.094] | 34 / 66 / 0 |
| `B` → `B+R1` | +0.0 | +1.295 | [+0.630, +1.962] | 40 / 60 / 0 |
| `B` → `B+R2` | +0.0 | +1.414 | [+0.755, +2.051] | 39 / 61 / 0 |
| `B` → `B+R3` | +0.0 | +1.367 | [+0.688, +2.037] | 35 / 65 / 0 |
| `B` → `B+R4` | +0.0 | +2.463 | [+1.750, +3.186] | 28 / 72 / 0 |
| `A+B` → `A+B+C` | +0.0 | -2.530 | [-2.758, -2.289] | 99 / 1 / 0 |
| `A+B` → `A+B+R0` | +0.0 | +0.498 | [+0.177, +0.821] | 40 / 60 / 0 |
| `A+B` → `A+B+R1` | +0.0 | +0.362 | [+0.036, +0.701] | 40 / 60 / 0 |
| `A+B` → `A+B+R2` | +0.0 | +0.234 | [-0.077, +0.562] | 48 / 52 / 0 |
| `A+B` → `A+B+R3` | +0.0 | +0.397 | [+0.054, +0.748] | 40 / 60 / 0 |
| `A+B` → `A+B+R4` | +0.0 | +0.774 | [+0.405, +1.137] | 32 / 68 / 0 |

Percentile bootstrap over seeds (seed 256, 5000 resamples), post hoc, no multiple-comparison correction: the intervals describe seed variation on one CNF instance and are not evidence of significance.

## C versus matched random controls

| Background | C mean PAR2 (s) | Controls mean PAR2 (s): min / median / max | C rank (1 = fastest) | C success | Controls success: min / max |
|---|---:|---:|---:|---:|---:|
| `A` | 86.173 | 116.404 / 124.187 / 135.933 | 1 of 6 | 100/100 | 100/100 / 100/100 |
| `A+B` | 2.272 | 5.037 / 5.199 / 5.576 | 1 of 6 | 100/100 | 100/100 / 100/100 |
| `B` | 2.124 | 5.223 / 5.341 / 6.390 | 1 of 6 | 100/100 | 100/100 / 100/100 |
| `none` | 600.000 | 600.000 / 600.000 / 600.000 | 1 of 6 (6 tied) | 0/100 | 0/100 / 0/100 |

Each control set keeps the form and words of every C condition at another bit index where the four known messages agree (encoder/controls.py). With few control sets the rank is descriptive, not a test.

## Table 1 deviations among successes

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A` | 100 | Δe4: 66, Δf5: 66, Δg6: 66, Δh7: 66 |
| `A+B` | 100 | none |
| `A+B+C` | 100 | none |
| `A+B+R0` | 100 | none |
| `A+B+R1` | 100 | none |
| `A+B+R2` | 100 | none |
| `A+B+R3` | 100 | none |
| `A+B+R4` | 100 | none |
| `A+C` | 100 | none |
| `A+R0` | 100 | Δe4: 25, Δf5: 25, Δg6: 25, Δh7: 25 |
| `A+R1` | 100 | Δe4: 34, Δf5: 34, Δg6: 34, Δh7: 34 |
| `A+R2` | 100 | Δe4: 22, Δf5: 22, Δg6: 22, Δh7: 22 |
| `A+R3` | 100 | Δe4: 60, Δf5: 60, Δg6: 60, Δh7: 60 |
| `A+R4` | 100 | Δe4: 39, Δf5: 39, Δg6: 39, Δh7: 39 |
| `B` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 96, ΔW8: 100 |
| `B+C` | 100 | ΔW6: 100, ΔW8: 99 |
| `B+R0` | 100 | ΔW4: 98, ΔW5: 99, ΔW6: 100, ΔW7: 96, ΔW8: 99 |
| `B+R1` | 100 | ΔW4: 97, ΔW5: 97, ΔW6: 100, ΔW7: 98, ΔW8: 98 |
| `B+R2` | 100 | ΔW4: 98, ΔW5: 98, ΔW6: 100, ΔW7: 88, ΔW8: 100 |
| `B+R3` | 100 | ΔW4: 94, ΔW5: 100, ΔW6: 100, ΔW7: 94, ΔW8: 99 |
| `B+R4` | 100 | ΔW4: 97, ΔW5: 100, ΔW6: 100, ΔW7: 96, ΔW8: 100 |
| `C` | 0 | none |
| `R0` | 0 | none |
| `R1` | 0 | none |
| `R2` | 0 | none |
| `R3` | 0 | none |
| `R4` | 0 | none |
| `none` | 94 | ΔW0: 94, Δa0: 94, Δe0: 94, ΔW1: 93, Δa1: 94, Δb1: 94, Δe1: 94, Δf1: 94, ΔW2: 94, Δa2: 94, Δb2: 94, Δc2: 94, Δe2: 94, Δf2: 94, Δg2: 94, ΔW3: 94, Δa3: 94, Δb3: 94, Δc3: 94, Δd3: 94, Δe3: 94, Δf3: 94, Δg3: 94, Δh3: 94, ΔW4: 94, Δa4: 94, Δb4: 94, Δc4: 94, Δd4: 94, Δe4: 94, Δf4: 94, Δg4: 94, Δh4: 94, ΔW5: 94, Δa5: 94, Δb5: 94, Δc5: 94, Δd5: 94, Δe5: 94, Δf5: 94, Δg5: 94, Δh5: 94, ΔW6: 94, Δa6: 94, Δb6: 94, Δc6: 94, Δd6: 94, Δe6: 94, Δf6: 94, Δg6: 94, Δh6: 94, ΔW7: 94, Δa7: 94, Δb7: 94, Δc7: 94, Δd7: 94, Δe7: 94, Δf7: 94, Δg7: 94, Δh7: 94, ΔW8: 94, Δa8: 93, Δb8: 94, Δc8: 94, Δd8: 94, Δe8: 94, Δf8: 94, Δg8: 94, Δh8: 94, ΔW9: 94, Δa9: 93, Δb9: 93, Δc9: 94, Δd9: 94, Δe9: 94, Δf9: 94, Δg9: 94, Δh9: 94, ΔW10: 94, Δb10: 93, Δc10: 93, Δd10: 94, Δe10: 94, Δf10: 94, Δg10: 94, Δh10: 94, ΔW11: 94, Δc11: 93, Δd11: 93, Δe11: 94, Δf11: 94, Δg11: 94, Δh11: 94, ΔW12: 94, Δd12: 93, Δe12: 94, Δf12: 94, Δg12: 94, Δh12: 94, ΔW13: 94, Δe13: 93, Δf13: 94, Δg13: 94, Δh13: 94, ΔW14: 94, Δf14: 93, Δg14: 94, Δh14: 94, ΔW15: 94, Δg15: 93, Δh15: 94, ΔW16: 94, Δh16: 93, ΔW17: 93 |

Cells are Δ<register><step> over 18 zero-based steps; ΔW pattern counts compare the full ΔW0..ΔW17 vector.

## Frozen W5 rule

### `A`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 34 | 34 | 18 |
| only Δe4 and copies deviate | 66 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+R0`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 75 | 75 | 34 |
| only Δe4 and copies deviate | 25 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+R1`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 66 | 66 | 29 |
| only Δe4 and copies deviate | 34 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+R2`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 78 | 78 | 37 |
| only Δe4 and copies deviate | 22 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+R3`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 40 | 40 | 23 |
| only Δe4 and copies deviate | 60 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.

### `A+R4`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 61 | 61 | 25 |
| only Δe4 and copies deviate | 39 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.
