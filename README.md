# SHA-256 Differential SAT

**English** · [繁體中文](README.zh-TW.md)

**Do more differential constraints always make SAT-based collision search faster?**

We ran a controlled 2×2×2 factorial experiment on 18-step SHA-256 collision search in Kissat, toggling three groups of differential constraints from the same published differential path on one shared CNF encoding. Adding internal-state differences cut solving time by more than 95%. Adding auxiliary bit conditions alone caused every run to time out — **0 of 100 runs finished in 5 minutes — yet adding the exact same conditions on top of state differences cut solving time nearly in half, and in Kissat, four logically redundant unit clauses did even better without removing a single valid collision.**

**[Open the interactive dashboard →](https://potato-yen.github.io/sha256-differential-sat/)** Explore all 10,365 archived runs across Kissat and CaDiCaL, paired effects, differential traces, and level-0 propagation probes. Nothing to install.

## How the experiment is built

The collision model is the 18-step SHA-256 compression function under the standard IV, using bitwise XOR differences (`M ≠ M'` and `H18(M) == H18(M')`, with padding excluded). All constraints come from the same 18-step differential path in [Sanadhya & Sarkar (2008)](docs/references/2008-142.pdf), partitioned into three independently switchable groups:

| Group | What it constrains | Added size |
|---|---|---|
| **A** · Message differences | XOR differences on message schedule words `ΔW0–ΔW17` (`W16–W17` derived through the actual SHA-256 schedule) | 18 words (1,152 clauses) |
| **B** · Internal state differences | XOR differences on working registers `Δa0–Δa17` and `Δe0–Δe17` | 36 words (2,304 clauses) |
| **C** · Auxiliary bit conditions | 32 unambiguous bit conditions per message from Table 2 (`Ch`, `Maj`, message bits), verified on both published collision pairs | 64 conditions (114 clauses) |

- **Shared CNF**: Direct two-operand ripple-carry encoding with 23,033 variables and 149,402 base clauses ([CNF specification](docs/encoding/cnf_encoding_spec.md)). Every configuration shares the exact same base clauses and variable mapping; only the constraint clauses differ.
- **Scale**: 100 paired seeds per configuration, 300 s solver timeout, Kissat 4.0.4 (10,365 archived runs total: 800 formal + 40 pilot, 7,100 Round 1, and 2,425 Round 2, including 945 runs on CaDiCaL 2.2.1 and 80 P3 mechanism-probe runs).
- **Verification**: Every collision-search SAT assignment is decoded into two 512-bit message blocks and independently verified by a C11 SHA-256 reference library ([sha256.h](include/sha256.h), [sha256.c](src/sha256.c)). All 8,974 collision-search SAT results passed verification with zero `UNSAT`, `UNKNOWN`, or verification errors (the 80 P3 probe runs also all returned `SAT` and are cross-checked against DRAT proofs).

## The 2×2×2 factorial experiment

The formal batch tests all eight `ABC` combinations (`000` through `111`) on 100 shared seeds (`101–200`) in Kissat 4.0.4. Solving cost is measured by **PAR2** (actual time for verified collisions, twice the 300 s timeout = 600 s for timeouts).

![Formal 2x2x2 experiment: mean PAR2 across all eight configurations and individual seed runtimes with Group B](docs/images/formal-par2.png)

| ABC | Constraints | Solved | Mean PAR2 (s) | Median time (s) | Median conflicts | Full Table 1 path |
|---|---|---:|---:|---:|---:|---:|
| `000` | none | 92/100 | 133.4 | 77.03 | 911,831 | 0/92 (0%) |
| `001` | `C` | **0/100** | **600.0** | — | 3,561,309 | — |
| `100` | `A` | 100/100 | 93.1 | 85.30 | 1,388,492 | 28/100 (28%) |
| `101` | `A+C` | 100/100 | 83.5 | 76.86 | 1,135,907 | 100/100 (100%) |
| `010` | `B` | 100/100 | 3.64 | 3.21 | 40,592 | 0/100 (0%) |
| `110` | `A+B` | 100/100 | **4.81** | 4.61 | 66,020 | 100/100 (100%) |
| `011` | `B+C` | 100/100 | **2.09** | 2.14 | 18,823 | 0/100 (0%) |
| `111` | `A+B+C` | 100/100 | **2.29** | 2.17 | 23,160 | 100/100 (100%) |

Three findings stood out right away:

- **Group B dominates — yet adding A on top of B slows the solver down.** Enabling `B` drops mean PAR2 from 133.4 s to 3.64 s. Adding `A` on top (`010 → 110`) raises PAR2 by 32% (to 4.81 s) and increases median conflicts from 40.6k to 66.0k.
- **Group C reverses sign depending on context.** Alone (`001`), it drives success from 92% to 0%. On top of `B` (`011`) or `A+B` (`111`), the exact same 64 conditions cut mean PAR2 by 43% and 52%.
- **Path conformity and solving speed are decoupled.** `010` and `011` never follow the full Table 1 path (0/100) yet solve 25×–40× faster than `100` (28/100) and `101` (100/100).

[Full formal report](docs/experiments/formal/report.md)

## Follow-up: why do these constraints behave this way?

Those surprises motivated two rounds of targeted follow-up experiments — Round 1 exploratory studies (7,100 runs on seeds `201–300`) and Round 2 pre-specified ablations, cross-solver replication, and mechanism probes (2,425 runs, including 45 CaDiCaL pilot runs and 80 P3 Stage 3 search probes). All follow-up batches are reported separately from the formal experiment.

### 1 · Four logically redundant unit clauses outperform the full Group C

Under Group `B`, zero state differences in steps 0–2 and 12–17 force `ΔW0 = ΔW1 = ΔW2 = 0` and `ΔW12 = … = ΔW17 = 0`. Passing those equalities backward through the SHA-256 message schedule and steps 9–10 algebraically implies two bit conditions on each message (`Cs9+Cs10`, four unit clauses total):

```math
\Delta W_{16} = \Delta W_{17} = 0 \implies \Delta W_9 = \Delta W_{10} = 0 \implies e_8[31] = 1,\; e_9[31] = 1
```

These four unit clauses prune **zero** valid collisions from `B`. Yet in a pre-specified ablation on fresh seeds (`ablation-bc`, seeds `301–400`), they account for the speedup of Group C on `B` — and outperform the full group.

![Pre-specified ablation on Group B showing four redundant unit clauses outperforming the full Group C](docs/images/ablation-redundant.png)

- Removing `Cs9+Cs10` leaves 30 of the 32 Group C conditions (`B + C \ {Cs9, Cs10}`). They still lock `ΔW4`, `ΔW5`, and `ΔW7` to Table 1 in 100/100 runs, yet produce virtually no speedup over `B` (4.30 s → 4.25 s, −1.0%, Holm *p* = 0.89).
- Adding only the 4 redundant units (`B + Cs9 + Cs10`) cuts mean PAR2 by **61.3%** (4.30 s → 1.66 s, Holm *p* = 0.0002) — about **19% lower** than full `B+C` (2.06 s) — without locking `ΔW4`, `ΔW5`, or `ΔW7`.
- **Why does Kissat need them?** A read-only level-0 propagation probe ([P3](docs/experiments/followups-v2/level0-propagation/report.md)) shows that neither pure unit propagation (BCP) nor Kissat's default preprocessing derives `e8[31]=1` or `e9[31]=1` at decision level 0 — not even when given `B+W9+W10` or `A+B`. Across 20 default search runs of `B`, Kissat fixed `e8[31]` at level 0 in only 1/20 runs (after 133k conflicts) and `e9[31]` in 0/20 runs. Only lifting the sweeping effort cap (`--sweepcomplete=1`) derives all four units at level 0 before search.

### 2 · Does any compatible set of 32 bit conditions help?

To test whether Group C's effect comes from arbitrary local pruning or from path-coupled structure, we generated five matched random control sets (`R0–R4`). Each preserves the exact condition forms and words of Group C at other bit indices where all four known literature collision messages agree — guaranteeing feasibility.

![True Group C versus five matched random controls across A, B, and A+B backgrounds](docs/images/random-controls.png)

With no differential skeleton (`none`), true `C` and all five controls timed out in 100/100 runs. Once `A`, `B`, or `A+B` is present, **all 15 random-control combinations slow solving down (+5% to +63%)**, while true Group C ranks 1st in every background. On `B` (−46%) and `A+B` (−53%), Group C produces clear speedups; on `A`, its −8% point estimate (−7.4 s) has a 95% CI crossing zero (`[−17.9 s, +2.8 s]`) and should not be treated as equivalent to the `B`/`A+B` speedups, even though it still separates cleanly from `R0–R4` (+24% to +45%). Even in `A+R0..R4`, where the controls accidentally raise full Table 1 conformity from 34% to 40%–78%, solving time still increases by 24%–45%.

### 3 · Does it hold on a second CDCL solver?

Running all eight formal configurations plus `B+Cs9+Cs10` on **CaDiCaL 2.2.1** (seeds `101–200`, same host and 300 s timeout, paired with a Kissat bridge batch on the same seeds) shows that the primary `B` and `C`-on-`B` patterns replicate, while **not every effect carries over identically across solvers**:

![Cross-solver comparison between Kissat 4.0.4 and CaDiCaL 2.2.1 across nine configurations](docs/images/cross-solver.png)

- **Replicates across both solvers**: `B` cuts PAR2 sharply in every background; `C` alone times out 100/100 while cutting PAR2 on `B` (−91%) and `A+B` (−66%); adding `A` to `B` still slows solving (+13.8%, Holm *p* = 0.024); and the four redundant units (`B+Cs9+Cs10`) cut PAR2 by **77.9%** on CaDiCaL (7.48 s → 1.65 s) and **53.5%** on Kissat (3.62 s → 1.68 s).
- **Diverges across solvers**: on `A → A+C`, CaDiCaL slows down significantly by **+33.6%** (43.3 s → 57.9 s), the opposite direction of Kissat's point estimate (93.1 s → 83.5 s); and on CaDiCaL, full `B+C` (0.67 s) outperforms `B+Cs9+Cs10` (1.65 s). Under CaDiCaL's default options, `B+C` and `B+Cs9+Cs10` solve before the first random walk, running one identical search across all 100 seeds ([seed diagnostic](docs/followups/round2/FOLLOWUP_P1_SEED_DIAGNOSTIC.md)).

### Other follow-up findings

| Study | Question | Key outcome |
|---|---|---|
| [B decomposition](docs/experiments/followups/b-decomposition/report.md) | Is `Δa` or `Δe` driving B's speedup? | On an empty background, `Δa` alone (`Ba`, 4.16 s) nearly matches full `B` (3.90 s), while `Δe` alone (`Be`, 12.71 s) takes 6.7× more median conflicts despite zero `Δa` deviations. |
| [Step-4 carry](docs/experiments/formal/step4_carry.md) · [W5 holdout](docs/experiments/followups/w5-holdout/report.md) | Why do 72% of `A`-only collisions deviate only along `Δe4 → Δh7`? | Carry extensions from bits 9, 18, 29 are absorbed modularly at step 5. A frozen 8-bit `W5` rule separated all 100 hold-out and 998 additional distinct `A`-background collisions with 0 counterexamples. |
| [C context](docs/experiments/followups/c-context/report.md) · [A+C ablation](docs/experiments/followups-v2/ablation-ac/report.md) | Which steps of C control which deviations? | On `B`, `Cs4`, `Cs5`, `Cs7` individually lock `ΔW4`, `ΔW5`, `ΔW7`. On `A`, removing `Cs5` drops full Table 1 conformity from 100% to 25% (Holm *p* = 1.6×10⁻²²). |
| [Level-0 probe (P3)](docs/experiments/followups-v2/level0-propagation/report.md) | Can Kissat derive `Cs9+Cs10` before search? | Not under BCP or default preprocessing; only `--sweepcomplete=1` fixes all 4 units at level 0. |

## Reproduce it

### Offline build, tests, and analyses (no solver required)

You need Linux or macOS, a C11 compiler (GCC or Clang), Make, and Python 3.9+ (standard library only).

```sh
git clone https://github.com/potato-yen/sha256-differential-sat.git
cd sha256-differential-sat

# Build the C11 SHA-256 reference library and run all offline tests
# (C unit tests, literature collisions, hashlib cross-check, CNF & analysis tests)
make
make test

# Re-run offline analyses on the published archives
python3 -m scripts.step4_carry docs/experiments/formal/collisions.jsonl
python3 -m scripts.make_random_controls --check
python3 -m scripts.prepare_dashboard_data
```

### Running SAT experiments with Kissat 4.0.4

Build the pinned Kissat release from the repository root (on macOS, use `make` instead of `make -j"$(nproc)"`):

```sh
mkdir -p build
git clone --depth 1 --branch rel-4.0.4 https://github.com/arminbiere/kissat.git build/kissat-4.0.4
(cd build/kissat-4.0.4 && ./configure && make -j"$(nproc)")

KISSAT=build/kissat-4.0.4/build/kissat
make test-cnf-kissat KISSAT="$KISSAT"
```

Every runner uses `build/cnf_trace_driver` to independently verify every SAT result and is resumable on the same output directory:

```sh
# Generate the 8 DIMACS instances and shared mapping.json (optional inspection)
python3 -m encoder build/cnf-18

# Pilot (seeds 1–5) and Formal (seeds 101–200)
python3 -m scripts.run_experiment build/pilot-18 \
  --phase pilot --seeds 1 2 3 4 5 --timeout 60 --workers 2 --kissat "$KISSAT"
python3 -m scripts.run_experiment build/formal-18 \
  --phase formal --seeds $(seq 101 200) --timeout 300 --workers 12 --kissat "$KISSAT"
python3 -m scripts.summarize_experiment build/formal-18/manifest.json build/formal-18/runs.csv

# Round 1 & Round 2 follow-up plans (e.g. w5-holdout, b-decomposition, c-context, c-random, ablation-bc, ablation-ac)
python3 -m scripts.run_followup build/followup-w5 --plan w5-holdout \
  --timeout 300 --workers 12 --kissat "$KISSAT"
python3 -m scripts.summarize_followup build/followup-w5/manifest.json build/followup-w5/runs.csv
```

### Local dashboard and README figures

The static dashboard requires Node.js 24 and npm. Regenerate its offline JSON payloads first:

```sh
python3 -m scripts.prepare_dashboard_data
cd dashboard
npm ci
npm run dev
```

| To reproduce | See |
|---|---|
| CaDiCaL 2.2.1 cross-solver batch, ablations, and P3 level-0 probe | [Round 2 overview](docs/followups/round2/README.md) · `make build-kissat-probe` · `make test-level0` |
| Dashboard data format, preview build, and Playwright tests | [dashboard/README.md](dashboard/README.md) |
| The four figures in this README | `python3 -m scripts.make_readme_figures` |

## Limits

- **Single instance and round count**: all experiments target one 18-step standard-IV SHA-256 differential path from Sanadhya & Sarkar (2008). This study evaluates constraint behavior in SAT solving, not new collision records.
- **Single base CNF encoding**: all runs use a direct two-operand ripple-carry encoding; multi-operand adders or SMT bit-vector encodings may exhibit different propagation behavior.
- **Solver-specific effects**: only Kissat 4.0.4 and CaDiCaL 2.2.1 were tested, and they diverge on `A → A+C` and `B+C vs. B+Cs9+Cs10`. Under CaDiCaL's default options, `B+C` and `B+Cs9+Cs10` are deterministic across seeds (`Decision D5`).
- **Right-censoring on `001`**: configuration `001` (`C` alone) timed out in 100/100 runs on both solvers, so aggregate PAR2 interaction magnitudes involving `001` depend on the 600 s penalty cap; quantitative claims rely on uncensored contrasts and RMST/capped-time sensitivity checks.
- **Exploratory vs. confirmatory split**: Round 1 batches (`seeds 201–300`) are exploratory with uncorrected bootstrap intervals; pre-specified Holm-corrected inference is isolated in Round 2 (`seeds 101–200` and `301–400`).

## Further reading

- [Experiment design](docs/design/EXPERIMENT_DESIGN.md) and [CNF encoding specification](docs/encoding/cnf_encoding_spec.md)
- [Table 2 auxiliary-condition audit](docs/validation/table2_auxiliary_conditions.md) and [Alamgir et al. (2024) validation](docs/validation/alamgir2024.md)
- [Round 1 observation report](docs/followups/round1/FOLLOWUP_OBSERVATION_REPORT.md) (Traditional Chinese) and [Round 1 design](docs/followups/round1/FOLLOWUP_DESIGN.md)
- [Round 2 overview and plans (P1–P3)](docs/followups/round2/README.md)
- [Published raw CSVs, manifests, reports, and verified collisions](docs/experiments/)
- [Project status](docs/STATUS.md) and [Original research proposal](docs/proposal/Inforrmation_Security_Final_Proposal.pdf)

## References

- Sanadhya & Sarkar (2008). *Attacking Reduced Round SHA-256* (ACNS 2008 / [IACR ePrint 2008/142](https://eprint.iacr.org/2008/142), final rev. 2008-05-15). Primary source of the 18-step path, Table 2 conditions, and reference collision pairs.
- Davydov, Pikhtovnikov, Kiryanova & Zaikin (2025). *Analysis of the Cryptographic Strength of the SHA-256 Hash Function Using the SAT Approach*. Reference for Kissat-based SHA-256 collision search.
- Alamgir, Nejati & Bright (2024). *SHA-256 Collision Attack with Programmatic SAT* (SC² 2024). Reference for combining differential constraints with SAT solving.
- Biere et al. (2024). *CaDiCaL 2.0* (CAV 2024) and [Kissat 4.0.4](https://github.com/arminbiere/kissat/tree/rel-4.0.4). SAT solvers used in this study.
- Feng & Gao (2026). *Conditional-Affine Redundant Clauses for SHA-256 Differential SAT* ([IACR ePrint 2026/1505](https://eprint.iacr.org/2026/1505)). Gate-level redundant clauses and solver divergence between Kissat and CaDiCaL.

## Generative AI Disclosure

We conducted this research in deep collaboration with generative AI.

### Our contributions

- Proposed the research question, the 2×2×2 differential-constraint factorial framing, and the experimental scope.
- Identified the core anomalies in the formal and Round 1 results (Group C's sign reversal, `B+Cs9+Cs10` redundant-clause speedup, `Ba`/`Be` asymmetry, and the `Δe4` carry diagonal) that drove Round 1 and Round 2.
- Made final decisions on constraint scope (Table 2 audit), experimental protocols, solver option locking (`Decision D5`), and public claims.
- Led the dashboard's information architecture, visualization design, and bilingual presentation.

### Generative AI contributions

- **Research & statistical design**: helped formalize the Round 1 follow-up protocols, the Round 2 pre-specified families (`stats_v2.py`), and matched random controls.
- **Literature exploration**: searched, organized, and cross-checked related work on reduced-round SHA-256 differential cryptanalysis and SAT solving.
- **Theoretical & algebraic analysis**: assisted in tracing the step-4 carry absorption, the `B ⊨ Cs9+Cs10` message-schedule derivation, and Kissat source-level inspection for the P3 probe.
- **Experimental implementation**: C11 SHA-256 reference library, DIMACS CNF encoder, experiment runners, Kissat level-0 probe patch, test suites, and offline data validation.
- **Presentation of results**: experiment reports, figures, README drafting, and dashboard implementation.

### Cross-verification and research responsibility

We used different generative AI systems for cross-review of experimental protocols, code, and reports, alongside deterministic C11 cryptographic verification and DRAT proof cross-checks. This process is not equivalent to external peer review.

Tools used: GPT (OpenAI), Claude (Anthropic), and Gemini (Google).

We retained final authority over research decisions and take responsibility for the research methods, the evidence accepted, the conclusions, and the final public content.
