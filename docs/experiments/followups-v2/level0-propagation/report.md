# Level-0 propagation check (P3)

Source: docs/followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md. Mapping 860f52d67bae…, 23033 variables. Every target state below is an observation; tool correctness rests on tests/test_level0.py and the gates.

## Tool gates

- Original Kissat unchanged: yes (commit 8af8e56, binary a90e184824e6…).
- Stage 1 Python BCP = probe `--preprocess=0 --lucky=0 --decisions=0` on every variant: yes.
- Same-host zero drift, probe vs original, 20 runs: yes.
- DRAT units ⊆ probe level-0 events (`B`, seeds 201, 202, 203): yes (proof units / probe events / surplus: 925 / 926 / 0; 924 / 925 / 0; 924 / 925 / 0).
- All 4 gates that ran passed.

## Stage 2: initial preprocessing, no decision

Options `--lucky=0 --decisions=0 --preprocess=1 --probe=1 --preprocessprobe=1` (all four preprocessing sub-switches at their defaults).

| Variant | No search | units | substituted | congruent | sweep_units | M1.e8[31] | M2.e8[31] | M1.e9[31] | M2.e9[31] |
|---|---|---:|---:|---:|---:|---|---|---|---|
| `none` | yes | 863 | 690 | 690 | 0 | unfixed | unfixed | unfixed | unfixed |
| `B+Cs9+Cs10` | yes | 933 | 3819 | 3788 | 0 | fixed_true | fixed_true | fixed_true | fixed_true |
| `B` | yes | 925 | 3833 | 3789 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+Cs9` | yes | 927 | 3834 | 3790 | 0 | fixed_true | fixed_true | unfixed | repr 6709 → unfixed |
| `B+Cs10` | yes | 927 | 3834 | 3790 | 0 | unfixed | repr 6140 → unfixed | fixed_true | fixed_true |
| `B+W9+W10` | yes | 985 | 3928 | 3849 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | yes | 1375 | 4678 | 4435 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | yes | 950 | 4026 | 3854 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+C` | yes | 958 | 3999 | 3853 | 0 | fixed_true | fixed_true | fixed_true | fixed_true |

### Sub-switch and effort sensitivity

| Variant | Configuration | units | substituted | congruent | sweep_units | M1.e8[31] | M2.e8[31] | M1.e9[31] | M2.e9[31] |
|---|---|---:|---:|---:|---:|---|---|---|---|
| `B` | substitute-only | 833 | 1361 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B` | congruence-only | 925 | 3789 | 3789 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B` | backbone-only | 863 | 1361 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B` | sweep-only | 833 | 1361 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B` | default | 925 | 3833 | 3789 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B` | sweepcomplete | 1254 | 9855 | 3789 | 327 | fixed_true | repr 6140 → fixed_true | fixed_true | repr 6709 → fixed_true |
| `B+W9+W10` | substitute-only | 833 | 1425 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+W9+W10` | congruence-only | 985 | 3849 | 3849 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+W9+W10` | backbone-only | 863 | 1425 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+W9+W10` | sweep-only | 833 | 1425 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+W9+W10` | default | 985 | 3928 | 3849 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `B+W9+W10` | sweepcomplete | 1254 | 9855 | 3849 | 266 | fixed_true | repr 6140 → fixed_true | fixed_true | repr 6709 → fixed_true |
| `A+B` | substitute-only | 833 | 1935 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | congruence-only | 1375 | 4435 | 4435 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | backbone-only | 863 | 1935 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | sweep-only | 833 | 1935 | 0 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | default | 1375 | 4678 | 4435 | 0 | unfixed | repr 6140 → unfixed | unfixed | repr 6709 → unfixed |
| `A+B` | sweepcomplete | 1384 | 10102 | 4435 | 7 | fixed_true | repr 6140 → fixed_true | fixed_true | repr 6709 → fixed_true |

## Stage 3: default search

First level-0 fixing of each core target (or its representative) per seed. Probe counters are diagnostics only.

| Variant | Seeds | Status | Target | Fixed at level 0 | Phase of first fixing | Conflicts at first fixing (min / median / max) | Final state (counts) |
|---|---:|---|---|---:|---|---:|---|
| `B` | 20 | {'SAT': 20} | M1.e8[31] | 1/20 | {'probing': 1} | 133018 / 133018 / 133018 | {'unfixed': 19, 'fixed_true': 1} |
| `B` | 20 | {'SAT': 20} | M2.e8[31] | 1/20 | {'probing': 1} | 133018 / 133018 / 133018 | {'repr 6140 → unfixed': 19, 'repr 6140 → fixed_true': 1} |
| `B` | 20 | {'SAT': 20} | M1.e9[31] | 0/20 | — | — | {'unfixed': 20} |
| `B` | 20 | {'SAT': 20} | M2.e9[31] | 0/20 | — | — | {'repr 6709 → unfixed': 20} |
| `B+W9+W10` | 20 | {'SAT': 20} | M1.e8[31] | 0/20 | — | — | {'unfixed': 20} |
| `B+W9+W10` | 20 | {'SAT': 20} | M2.e8[31] | 0/20 | — | — | {'repr 6140 → unfixed': 20} |
| `B+W9+W10` | 20 | {'SAT': 20} | M1.e9[31] | 0/20 | — | — | {'unfixed': 20} |
| `B+W9+W10` | 20 | {'SAT': 20} | M2.e9[31] | 0/20 | — | — | {'repr 6709 → unfixed': 20} |
| `A+B` | 20 | {'SAT': 20} | M1.e8[31] | 6/20 | {'probing': 6} | 26917 / 50054.5 / 79922 | {'unfixed': 14, 'fixed_true': 6} |
| `A+B` | 20 | {'SAT': 20} | M2.e8[31] | 6/20 | {'probing': 6} | 26917 / 50054.5 / 79922 | {'repr 6140 → unfixed': 14, 'repr 6140 → fixed_true': 6} |
| `A+B` | 20 | {'SAT': 20} | M1.e9[31] | 5/20 | {'probing': 4, 'stable': 1} | 41244 / 45540 / 58869 | {'unfixed': 15, 'fixed_true': 5} |
| `A+B` | 20 | {'SAT': 20} | M2.e9[31] | 5/20 | {'probing': 4, 'stable': 1} | 41244 / 45540 / 58869 | {'repr 6709 → unfixed': 15, 'repr 6709 → fixed_true': 5} |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 20 | {'SAT': 20} | M1.e8[31] | 4/20 | {'probing': 4} | 58924 / 80048 / 104705 | {'unfixed': 16, 'fixed_true': 4} |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 20 | {'SAT': 20} | M2.e8[31] | 4/20 | {'probing': 4} | 58924 / 80048 / 104705 | {'repr 6140 → unfixed': 16, 'repr 6140 → fixed_true': 4} |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 20 | {'SAT': 20} | M1.e9[31] | 3/20 | {'probing': 3} | 80058 / 104705 / 104729 | {'unfixed': 17, 'fixed_true': 3} |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 20 | {'SAT': 20} | M2.e9[31] | 3/20 | {'probing': 3} | 80058 / 104705 / 104729 | {'repr 6709 → unfixed': 17, 'repr 6709 → fixed_true': 3} |

## Stage 1: pure BCP

Python BCP fixpoint over each variant CNF.

### Core targets

| Variant | Clauses | Input units | Fixed variables | Conflict | M1.e8[31] | M2.e8[31] | M1.e9[31] | M2.e9[31] |
|---|---:|---:|---:|---|---|---|---|---|
| `none` | 149402 | 1 | 833 | no | unfixed | unfixed | unfixed | unfixed |
| `B+Cs9+Cs10` | 151710 | 5 | 839 | no | fixed_true | fixed_true | fixed_true | fixed_true |
| `B` | 151706 | 1 | 833 | no | unfixed | unfixed | unfixed | unfixed |
| `B+Cs9` | 151708 | 3 | 835 | no | fixed_true | fixed_true | unfixed | unfixed |
| `B+Cs10` | 151708 | 3 | 835 | no | unfixed | unfixed | fixed_true | fixed_true |
| `B+W9+W10` | 151834 | 1 | 833 | no | unfixed | unfixed | unfixed | unfixed |
| `A+B` | 152858 | 1 | 833 | no | unfixed | unfixed | unfixed | unfixed |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 151816 | 11 | 843 | no | unfixed | unfixed | unfixed | unfixed |
| `B+C` | 151820 | 15 | 849 | no | fixed_true | fixed_true | fixed_true | fixed_true |

### Other Group C unit-condition literals

| Variant | M1.e4[31] | M2.e4[31] | M1.e6[9] | M2.e6[9] | M1.e6[18] | M2.e6[18] | M1.e6[29] | M2.e6[29] | M1.e6[31] | M2.e6[31] |
|---|---|---|---|---|---|---|---|---|---|---|
| `none` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B+Cs9+Cs10` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B+Cs9` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B+Cs10` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B+W9+W10` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `A+B` | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed | unfixed |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true |
| `B+C` | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true | fixed_true |

### Proposition 2 chain words (bits fixed M1 / M2 / both equal, of 32)

| Variant | W0 | W1 | W2 | W9 | W10 | W12 | W13 | W14 | W15 | W16 | W17 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `none` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+Cs9+Cs10` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+Cs9` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+Cs10` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+W9+W10` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `A+B` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+Cs4+Cs5+Cs6+Cs7+Cs8` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `B+C` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Target states over all variants: {'fixed_true': 32, 'unfixed': 94}. Stage 1 cannot see equivalences, so no literal is reported as eliminated here.
