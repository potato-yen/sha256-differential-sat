# Follow-up batch `b-decomposition` (exploratory)

Source: docs/FOLLOWUP_DESIGN.md. Seeds 201–300 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git a5e41a581469afb11ac0556561c346a3de3b063e. Do not pool these runs with the formal batch.

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `A+B` | 54 | 100 / 0 / 0 / 0 | 100/100 | 4.783 | 4.640 | 69763.5 (100) | 100/100 | 1 |
| `B` | 36 | 100 / 0 / 0 / 0 | 100/100 | 3.900 | 3.607 | 41399.5 (100) | 0/100 | 100 |
| `B+W4` | 37 | 100 / 0 / 0 / 0 | 100/100 | 4.001 | 3.713 | 53820.0 (100) | 0/100 | 100 |
| `B+W5` | 37 | 100 / 0 / 0 / 0 | 100/100 | 3.977 | 3.972 | 54849.5 (100) | 0/100 | 100 |
| `B+W6` | 37 | 100 / 0 / 0 / 0 | 100/100 | 4.281 | 4.221 | 59622.0 (100) | 0/100 | 100 |
| `B+W7` | 37 | 100 / 0 / 0 / 0 | 100/100 | 4.532 | 4.507 | 60202.5 (100) | 0/100 | 100 |
| `B+W8` | 37 | 100 / 0 / 0 / 0 | 100/100 | 3.806 | 3.559 | 50845.5 (100) | 0/100 | 100 |
| `Ba` | 18 | 100 / 0 / 0 / 0 | 100/100 | 4.164 | 3.570 | 35196.5 (100) | 0/100 | 100 |
| `Be` | 18 | 100 / 0 / 0 / 0 | 100/100 | 12.706 | 13.466 | 235663.5 (100) | 0/100 | 100 |
| `none` | 0 | 95 / 0 / 0 / 5 | 95/100 | 113.459 | 74.852 | 888529.5 (100) | 0/95 | 95 |

PAR2 counts unsuccessful runs as twice the timeout. Conflict medians use every run that reported statistics, so timed-out runs contribute counts truncated by the timeout.

## Paired contrasts

| Change | Success Δ (pp) | Mean PAR2 Δ (s) | 95% paired interval (s) | lower / higher / tied |
|---|---:|---:|---:|---:|
| `none` → `Ba` | +5.0 | -109.295 | [-135.412, -86.031] | 100 / 0 / 0 |
| `none` → `Be` | +5.0 | -100.752 | [-126.555, -77.724] | 94 / 6 / 0 |
| `none` → `B` | +5.0 | -109.558 | [-135.509, -86.297] | 100 / 0 / 0 |
| `Ba` → `B` | +0.0 | -0.263 | [-0.875, +0.336] | 54 / 46 / 0 |
| `Be` → `B` | +0.0 | -8.806 | [-9.821, -7.811] | 94 / 6 / 0 |
| `B` → `B+W4` | +0.0 | +0.101 | [-0.390, +0.575] | 47 / 53 / 0 |
| `B` → `B+W5` | +0.0 | +0.077 | [-0.507, +0.674] | 47 / 53 / 0 |
| `B` → `B+W6` | +0.0 | +0.380 | [-0.120, +0.862] | 41 / 59 / 0 |
| `B` → `B+W7` | +0.0 | +0.632 | [+0.017, +1.232] | 41 / 59 / 0 |
| `B` → `B+W8` | +0.0 | -0.095 | [-0.600, +0.425] | 55 / 45 / 0 |
| `B` → `A+B` | +0.0 | +0.883 | [+0.438, +1.312] | 28 / 72 / 0 |
| `B+W6` → `A+B` | +0.0 | +0.502 | [+0.099, +0.891] | 38 / 62 / 0 |

Percentile bootstrap over seeds (seed 256, 5000 resamples), post hoc, no multiple-comparison correction: the intervals describe seed variation on one CNF instance and are not evidence of significance.

## Table 1 deviations among successes

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A+B` | 100 | none |
| `B` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 96, ΔW8: 100 |
| `B+W4` | 100 | ΔW5: 100, ΔW6: 100, ΔW7: 96, ΔW8: 98 |
| `B+W5` | 100 | ΔW4: 100, ΔW6: 99, ΔW7: 97, ΔW8: 99 |
| `B+W6` | 100 | ΔW4: 100, ΔW5: 100, ΔW7: 91, ΔW8: 99 |
| `B+W7` | 100 | ΔW4: 99, ΔW5: 100, ΔW6: 100, ΔW8: 99 |
| `B+W8` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 98 |
| `Ba` | 100 | ΔW4: 100, Δe4: 95, ΔW5: 100, Δe5: 30, Δf5: 95, ΔW6: 99, Δe6: 44, Δf6: 30, Δg6: 95, ΔW7: 98, Δf7: 44, Δg7: 30, Δh7: 95, ΔW8: 100, Δg8: 44, Δh8: 30, Δh9: 44 |
| `Be` | 100 | ΔW4: 100, ΔW5: 100, ΔW6: 100, ΔW7: 98, ΔW8: 100 |
| `none` | 95 | ΔW0: 95, Δa0: 95, Δe0: 95, ΔW1: 94, Δa1: 95, Δb1: 95, Δe1: 95, Δf1: 95, ΔW2: 95, Δa2: 95, Δb2: 95, Δc2: 95, Δe2: 95, Δf2: 95, Δg2: 95, ΔW3: 95, Δa3: 95, Δb3: 95, Δc3: 95, Δd3: 95, Δe3: 95, Δf3: 95, Δg3: 95, Δh3: 95, ΔW4: 95, Δa4: 95, Δb4: 95, Δc4: 95, Δd4: 95, Δe4: 95, Δf4: 95, Δg4: 95, Δh4: 95, ΔW5: 95, Δa5: 95, Δb5: 95, Δc5: 95, Δd5: 95, Δe5: 95, Δf5: 95, Δg5: 95, Δh5: 95, ΔW6: 95, Δa6: 95, Δb6: 95, Δc6: 95, Δd6: 95, Δe6: 95, Δf6: 95, Δg6: 95, Δh6: 95, ΔW7: 95, Δa7: 95, Δb7: 95, Δc7: 95, Δd7: 95, Δe7: 95, Δf7: 95, Δg7: 95, Δh7: 95, ΔW8: 95, Δa8: 94, Δb8: 95, Δc8: 95, Δd8: 95, Δe8: 95, Δf8: 95, Δg8: 95, Δh8: 95, ΔW9: 95, Δa9: 94, Δb9: 94, Δc9: 95, Δd9: 95, Δe9: 95, Δf9: 95, Δg9: 95, Δh9: 95, ΔW10: 95, Δb10: 94, Δc10: 94, Δd10: 95, Δe10: 95, Δf10: 95, Δg10: 95, Δh10: 95, ΔW11: 95, Δc11: 94, Δd11: 94, Δe11: 95, Δf11: 95, Δg11: 95, Δh11: 95, ΔW12: 95, Δd12: 94, Δe12: 95, Δf12: 95, Δg12: 95, Δh12: 95, ΔW13: 95, Δe13: 94, Δf13: 95, Δg13: 95, Δh13: 95, ΔW14: 95, Δf14: 94, Δg14: 95, Δh14: 95, ΔW15: 95, Δg15: 94, Δh15: 95, ΔW16: 95, Δh16: 94, ΔW17: 94 |

Cells are Δ<register><step> over 18 zero-based steps; ΔW pattern counts compare the full ΔW0..ΔW17 vector.

## Frozen W5 rule

### `A+B`

Frozen rule: both messages satisfy ~W5[i] = Sigma1(e4)[i] for i in [3, 4, 7, 12, 16, 18, 23, 25].

| Path class | n | pass 8 indices | pass all 9 indices |
|---|---:|---:|---:|
| full Table 1 | 100 | 100 | 40 |
| only Δe4 and copies deviate | 0 | 0 | 0 |
| other deviations | 0 | 0 | 0 |

- Pass but deviate from Table 1: 0
- Fail but conform to Table 1: 0
- Runs without a verified on-time collision (not classified): 0
- Zero counterexamples do not establish logical equivalence.
