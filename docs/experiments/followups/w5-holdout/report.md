# Follow-up batch `w5-holdout` (exploratory)

Source: docs/FOLLOWUP_DESIGN.md. Seeds 201–300 (100), timeout 300 s, 12 workers, Kissat 4.0.4 options none, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git a5e41a581469afb11ac0556561c346a3de3b063e. Do not pool these runs with the formal batch.

## Outcomes

| Variant | Atoms | SAT / UNSAT / UNKNOWN / TIMEOUT | Success | Mean PAR2 (s) | Median success (s) | Median conflicts (n) | Full Table 1 / success | ΔW patterns |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `A` | 18 | 100 / 0 / 0 / 0 | 100/100 | 88.876 | 82.659 | 1351038.5 (100) | 34/100 | 1 |

PAR2 counts unsuccessful runs as twice the timeout. Conflict medians use every run that reported statistics, so timed-out runs contribute counts truncated by the timeout.

## Table 1 deviations among successes

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A` | 100 | Δe4: 66, Δf5: 66, Δg6: 66, Δh7: 66 |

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
