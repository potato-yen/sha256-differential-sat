# Cross-solver comparison: CaDiCaL formal vs Kissat 4.0.4 (Family P1-D, M6)

CaDiCaL 2.2.1 seeds 101–200; Kissat formal seeds 101–200 (observed before this study); Kissat bridge seeds 101–200 (new). Each solver is an independent sample: runs are never paired across solvers by seed number. Primary test: Welch-t studentized permutation on per-seed contrasts (100,000 permutations), Holm over the 8 contrasts; 95 % CIs from independent resampling (10,000). A Holm p ≥ 0.05 means no cross-solver difference was detected, not that the solvers agree.

CaDiCaL ran with its default options, where the seed first reaches the search at the first random walk: `B+C`, `B+Cs9+Cs10` ran one identical search for every seed, so their contribution to a contrast varies only by wall-clock timing. Kissat 4.0.4 randomizes from the start, so the two samples differ in how much search variation they carry; this is a limitation of the comparison, not an effect of the constraints.

## PAR2 (primary, m = 8) with the ratio sensitivity

| Contrast | CaDiCaL mean (s) | Kissat mean (s) | Difference (s) | 95% CI (s) | p Welch permutation | Holm p | CaDiCaL ratio | Kissat ratio | Ratio difference [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Solver × A | -175.446 | -138.860 | -36.587 | [-49.225, -24.105] | 1.0e-05 | 8.0e-05 | -1.514 | -1.204 | -0.310 [-0.362, -0.257] |
| Solver × B | -221.951 | -224.267 | +2.317 | [-9.686, +14.113] | 0.7116 | 0.7116 | -1.915 | -1.944 | +0.029 [+0.023, +0.035] |
| Solver × C | +98.987 | +113.253 | -14.266 | [-26.645, -2.242] | 0.0234 | 0.0702 | 0.854 | 0.982 | -0.128 [-0.276, +0.022] |
| Solver × A × B | +354.181 | +279.084 | +75.097 | [+49.552, +100.640] | 1.0e-05 | 8.0e-05 | 3.057 | 2.420 | +0.637 [+0.531, +0.743] |
| Solver × A × C | -188.985 | -238.587 | +49.602 | [+24.973, +74.494] | 0.0002 | 0.0009 | -1.631 | -2.069 | +0.438 [+0.119, +0.737] |
| Solver × B × C | -210.358 | -230.585 | +20.227 | [-3.236, +44.913] | 0.1097 | 0.2193 | -1.815 | -1.999 | +0.184 [-0.122, +0.480] |
| Solver × A × B × C | +380.421 | +475.226 | -94.805 | [-144.702, -45.088] | 0.0003 | 0.0012 | 3.283 | 4.120 | -0.837 [-1.451, -0.206] |
| Solver × (B→B+Cs9+Cs10) | -5.828 | -1.939 | -3.889 | [-4.759, -3.080] | 1.0e-05 | 8.0e-05 | -0.779 | -0.535 | -0.244 [-0.299, -0.192] |

Ratio sensitivity: each factorial effect divided by that solver's mean PAR2 over its 8 configurations, and B → B+Cs9+Cs10 by its own B mean, resampling (contrast, denominator) seed pairs jointly within each solver. It separates an overall speed factor from a structural difference and is not part of the m = 8 family.

## Capped time = RMST(300 s) (sensitivity, own Holm m = 8)

| Contrast | CaDiCaL mean (s) | Kissat mean (s) | Difference (s) | 95% CI (s) | p Welch permutation | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Solver × A | -87.696 | -57.860 | -29.837 | [-36.883, -22.816] | 1.0e-05 | 8.0e-05 |
| Solver × B | -134.201 | -143.267 | +9.067 | [+2.537, +15.788] | 0.0093 | 0.0280 |
| Solver × C | +36.737 | +44.253 | -7.516 | [-14.094, -0.600] | 0.0322 | 0.0644 |
| Solver × A × B | +178.681 | +117.084 | +61.597 | [+47.338, +75.713] | 1.0e-05 | 8.0e-05 |
| Solver × A × C | -64.485 | -100.587 | +36.102 | [+22.147, +50.175] | 1.0e-05 | 8.0e-05 |
| Solver × B × C | -85.858 | -92.585 | +6.727 | [-6.826, +20.620] | 0.3387 | 0.3387 |
| Solver × A × B × C | +131.421 | +199.226 | -67.805 | [-96.050, -39.562] | 1.0e-05 | 8.0e-05 |
| Solver × (B→B+Cs9+Cs10) | -5.828 | -1.939 | -3.889 | [-4.731, -3.087] | 1.0e-05 | 8.0e-05 |

## Kissat bridge: B → B+Cs9+Cs10 (Family P1-B, M5, inside Kissat; new data, m = 1)

| ID | Change | Mean Δ (s) | 95% CI (s) | Relative Δ | 95% relative CI | p bootstrap-t | Holm p | p sign-flip | Holm p | Sign test + / − / tie (p) | Skewness | Not on time before / after | Label | Robustness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| m5 | `B` → `B+Cs9+Cs10` | -1.939 | [-2.307, -1.583] | -53.5% | [-58.1%, -48.1%] | 1.0e-04 | 1.0e-04 | 1.0e-05 | 1.0e-05 | 11 / 89 / 0 (2.5e-16) | -0.97 | 0 / 0 | − | robust |
