# CaDiCaL pilot batch

Source: docs/followups/round2/FOLLOWUP_P1_CADICAL.md. CaDiCaL 2.2.1 (commit 4198d817d0dc, g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0, `-Wall -Wextra -O3 -DNDEBUG`), options `default`. Seeds 1–5 (5), timeout 60 s, 12 workers, AMD Ryzen 5 3600 6-Core Processor, Linux-7.0.0-48-generic-x86_64-with-glibc2.43, git fa4e686be8a685e5e8375531c999277214b11193, Python 3.14.4 (batch) / 3.14.4 (report). Report apart from every Kissat batch.

## Outcomes

| Variant (ABC) | SAT / UNKNOWN / TIMEOUT | Late SAT | Success | Mean PAR2 (s) | Verified times min / median / max (s) | Median conflicts (n) | Peak RSS (MB, monitor) | Full Table 1 / success | ΔW patterns |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A` (100) | 4 / 0 / 1 | 0 | 4/5 | 53.261 | 25.308 / 31.404 / 58.189 | 492389.0 (5) | 60.5 | 0/4 | 1 |
| `A+B` (110) | 5 / 0 / 0 | 0 | 5/5 | 9.757 | 6.070 / 11.034 / 12.782 | 111144.0 (5) | 60.5 | 5/5 | 1 |
| `A+B+C` (111) | 5 / 0 / 0 | 0 | 5/5 | 2.626 | 2.268 / 2.569 / 2.939 | 16169.0 (5) | 60.5 | 5/5 | 1 |
| `A+C` (101) | 2 / 0 / 3 | 0 | 2/5 | 91.265 | 37.041 / 48.162 / 59.282 | 833201.0 (5) | 60.5 | 2/2 | 1 |
| `B` (010) | 5 / 0 / 0 | 0 | 5/5 | 4.759 | 3.805 / 4.539 / 5.870 | 29441.0 (5) | 60.5 | 0/5 | 5 |
| `B+C` (011) | 5 / 0 / 0 | 0 | 5/5 | 0.699 | 0.664 / 0.702 / 0.764 | 1011.0 (5) | 60.5 | 0/5 | 1 |
| `B+Cs9+Cs10` | 5 / 0 / 0 | 0 | 5/5 | 1.695 | 1.602 / 1.703 / 1.802 | 7175.0 (5) | 60.5 | 0/5 | 1 |
| `C` (001) | 0 / 0 / 5 | 0 | 0/5 | 120.000 | — | 586464.0 (5) | 65.1 | — | — |
| `none` (000) | 1 / 0 / 4 | 0 | 1/5 | 98.116 | 10.580 / 10.580 / 10.580 | 519310.0 (5) | 61.5 | 0/1 | 1 |

PAR2 counts unsuccessful runs as twice the timeout; Late SAT counts as unsuccessful. Conflict medians use every run that reported statistics, so timed-out runs are truncated by the timeout. Peak RSS is CaDiCaL's own figure (on macOS 1024 times too large; resource monitor only).

## Seed diagnostics (decision D5)

| Variant | Runs | Distinct conflicts | Distinct decisions | Distinct propagations | Distinct witnesses / SAT |
|---|---:|---:|---:|---:|---:|
| `A` | 5 | 5 | 5 | 5 | 4 / 4 |
| `A+B` | 5 | 5 | 5 | 5 | 5 / 5 |
| `A+B+C` | 5 | 5 | 5 | 5 | 5 / 5 |
| `A+C` | 5 | 5 | 5 | 5 | 2 / 2 |
| `B` | 5 | 5 | 5 | 5 | 5 / 5 |
| `B+C` | 5 | 1 | 1 | 1 | 1 / 5 |
| `B+Cs9+Cs10` | 5 | 1 | 1 | 1 | 1 / 5 |
| `C` | 5 | 5 | 5 | 5 | 0 / 0 |
| `none` | 5 | 5 | 5 | 5 | 1 / 1 |

| Variant | Seed | Status | Solver seconds | Conflicts | Decisions | Propagations | Witness SHA-256 |
|---|---:|---|---:|---:|---:|---:|---|
| `A` | 1 | TIMEOUT | 60.015 | 866823 | 7625672 | 104491112 | — |
| `A` | 2 | SAT | 25.308 | 379766 | 3715832 | 44279898 | c87f08be8177 |
| `A` | 3 | SAT | 58.189 | 874466 | 9760709 | 120884873 | d12b30d8504a |
| `A` | 4 | SAT | 32.709 | 490202 | 4945295 | 62860530 | af2cc25563bb |
| `A` | 5 | SAT | 30.099 | 492389 | 5280266 | 65819698 | 6452ade70f81 |
| `A+B` | 1 | SAT | 12.782 | 129888 | 1187654 | 22012638 | b974fb926976 |
| `A+B` | 2 | SAT | 11.078 | 111144 | 1175032 | 18793868 | 5b8751148d34 |
| `A+B` | 3 | SAT | 6.070 | 54756 | 588055 | 8433991 | b6329b66ed0d |
| `A+B` | 4 | SAT | 7.819 | 75890 | 831792 | 11559040 | 937d3505c34b |
| `A+B` | 5 | SAT | 11.034 | 167405 | 1125854 | 20233599 | d1c512642fc0 |
| `A+B+C` | 1 | SAT | 2.535 | 15840 | 188258 | 1922553 | 7d583354e767 |
| `A+B+C` | 2 | SAT | 2.939 | 17750 | 182101 | 2145852 | 7644a3978be1 |
| `A+B+C` | 3 | SAT | 2.569 | 16169 | 184479 | 2224242 | ba7409df2884 |
| `A+B+C` | 4 | SAT | 2.268 | 14926 | 176395 | 1765466 | d7c7e1882a33 |
| `A+B+C` | 5 | SAT | 2.816 | 17410 | 195221 | 2373908 | dfdb0c699f70 |
| `A+C` | 1 | TIMEOUT | 60.007 | 842997 | 8491510 | 122702365 | — |
| `A+C` | 2 | SAT | 59.282 | 833201 | 9287771 | 117653317 | 8858f19d7ba9 |
| `A+C` | 3 | TIMEOUT | 60.007 | 733369 | 5763614 | 120202866 | — |
| `A+C` | 4 | TIMEOUT | 60.007 | 1057065 | 9793450 | 134065232 | — |
| `A+C` | 5 | SAT | 37.041 | 777440 | 8450792 | 106004504 | 9994cc883052 |
| `B` | 1 | SAT | 5.870 | 37297 | 588876 | 8189955 | d88bad64f4b3 |
| `B` | 2 | SAT | 4.539 | 29441 | 407233 | 5270803 | f89720fadcb4 |
| `B` | 3 | SAT | 5.170 | 42651 | 600321 | 7621286 | e35019df46ab |
| `B` | 4 | SAT | 3.805 | 24318 | 393762 | 4775622 | c3705d39f7fb |
| `B` | 5 | SAT | 4.413 | 28222 | 402643 | 5355447 | fdc4260effb9 |
| `B+C` | 1 | SAT | 0.764 | 1011 | 54385 | 279049 | 2325c26ba048 |
| `B+C` | 2 | SAT | 0.702 | 1011 | 54385 | 279049 | 2325c26ba048 |
| `B+C` | 3 | SAT | 0.665 | 1011 | 54385 | 279049 | 2325c26ba048 |
| `B+C` | 4 | SAT | 0.664 | 1011 | 54385 | 279049 | 2325c26ba048 |
| `B+C` | 5 | SAT | 0.702 | 1011 | 54385 | 279049 | 2325c26ba048 |
| `B+Cs9+Cs10` | 1 | SAT | 1.765 | 7175 | 134814 | 1174441 | afa9441d5661 |
| `B+Cs9+Cs10` | 2 | SAT | 1.802 | 7175 | 134814 | 1174441 | afa9441d5661 |
| `B+Cs9+Cs10` | 3 | SAT | 1.602 | 7175 | 134814 | 1174441 | afa9441d5661 |
| `B+Cs9+Cs10` | 4 | SAT | 1.603 | 7175 | 134814 | 1174441 | afa9441d5661 |
| `B+Cs9+Cs10` | 5 | SAT | 1.703 | 7175 | 134814 | 1174441 | afa9441d5661 |
| `C` | 1 | TIMEOUT | 60.015 | 586464 | 8334182 | 143902224 | — |
| `C` | 2 | TIMEOUT | 60.015 | 554700 | 8393615 | 144126280 | — |
| `C` | 3 | TIMEOUT | 60.007 | 553226 | 8063251 | 155282882 | — |
| `C` | 4 | TIMEOUT | 60.007 | 921006 | 12250429 | 198207048 | — |
| `C` | 5 | TIMEOUT | 60.007 | 903072 | 12324381 | 227226094 | — |
| `none` | 1 | TIMEOUT | 60.016 | 518809 | 11115133 | 153342916 | — |
| `none` | 2 | TIMEOUT | 60.007 | 519310 | 10720353 | 148880570 | — |
| `none` | 3 | SAT | 10.580 | 83620 | 1822296 | 20914611 | 92afb4037956 |
| `none` | 4 | TIMEOUT | 60.007 | 766661 | 16545559 | 233558927 | — |
| `none` | 5 | TIMEOUT | 60.007 | 736536 | 16649218 | 224382671 | — |

Distinct counts show only that --seed changes the run; they do not show that the searches are statistically independent, and low variation may be a property of the solver. Timed-out runs vary with the wall clock; use the diagnostic phase (fixed conflict budget) to judge them.

## Seed sensitivity of each variant (decision D5)

CaDiCaL runs with its default options (locked before this batch). Its seed first reaches the search at the first random walk, so `B+C`, `B+Cs9+Cs10` ran **one identical search for all 5 seeds**: for these the seeds are one measurement repeated, not independent searches, and inference about them generalizes to that search alone.

- Contrasts whose **both** arms are deterministic (b2): their spread is wall-clock timing only. Read the point estimate, not the interval, as evidence about search.
- Contrasts with one deterministic arm (a2, a6, b1, x4): the varying arm still carries real search variation.
- Low randomization is a property of the solver's design. Differing conflict counts would not have shown that seeds are statistically independent either.

## Table 1 deviations among successes (descriptive)

| Variant | Successes | Deviating cells (count of successes) |
|---|---:|---|
| `A` | 4 | Δe4: 4, Δf5: 4, Δg6: 4, Δh7: 4 |
| `A+B` | 5 | none |
| `A+B+C` | 5 | none |
| `A+C` | 2 | none |
| `B` | 5 | ΔW4: 5, ΔW5: 5, ΔW6: 5, ΔW7: 5, ΔW8: 5 |
| `B+C` | 5 | ΔW6: 5, ΔW8: 5 |
| `B+Cs9+Cs10` | 5 | ΔW4: 5, ΔW5: 5, ΔW6: 5, ΔW7: 5, ΔW8: 5 |
| `C` | 0 | none |
| `none` | 1 | ΔW0: 1, Δa0: 1, Δe0: 1, ΔW1: 1, Δa1: 1, Δb1: 1, Δe1: 1, Δf1: 1, ΔW2: 1, Δa2: 1, Δb2: 1, Δc2: 1, Δe2: 1, Δf2: 1, Δg2: 1, ΔW3: 1, Δa3: 1, Δb3: 1, Δc3: 1, Δd3: 1, Δe3: 1, Δf3: 1, Δg3: 1, Δh3: 1, ΔW4: 1, Δa4: 1, Δb4: 1, Δc4: 1, Δd4: 1, Δe4: 1, Δf4: 1, Δg4: 1, Δh4: 1, ΔW5: 1, Δa5: 1, Δb5: 1, Δc5: 1, Δd5: 1, Δe5: 1, Δf5: 1, Δg5: 1, Δh5: 1, ΔW6: 1, Δa6: 1, Δb6: 1, Δc6: 1, Δd6: 1, Δe6: 1, Δf6: 1, Δg6: 1, Δh6: 1, ΔW7: 1, Δa7: 1, Δb7: 1, Δc7: 1, Δd7: 1, Δe7: 1, Δf7: 1, Δg7: 1, Δh7: 1, ΔW8: 1, Δa8: 1, Δb8: 1, Δc8: 1, Δd8: 1, Δe8: 1, Δf8: 1, Δg8: 1, Δh8: 1, ΔW9: 1, Δa9: 1, Δb9: 1, Δc9: 1, Δd9: 1, Δe9: 1, Δf9: 1, Δg9: 1, Δh9: 1, ΔW10: 1, Δb10: 1, Δc10: 1, Δd10: 1, Δe10: 1, Δf10: 1, Δg10: 1, Δh10: 1, ΔW11: 1, Δc11: 1, Δd11: 1, Δe11: 1, Δf11: 1, Δg11: 1, Δh11: 1, ΔW12: 1, Δd12: 1, Δe12: 1, Δf12: 1, Δg12: 1, Δh12: 1, ΔW13: 1, Δe13: 1, Δf13: 1, Δg13: 1, Δh13: 1, ΔW14: 1, Δf14: 1, Δg14: 1, Δh14: 1, ΔW15: 1, Δg15: 1, Δh15: 1, ΔW16: 1, Δh16: 1, ΔW17: 1 |
