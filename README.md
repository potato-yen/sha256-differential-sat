# SHA-256 Differential SAT

An experimental research framework for studying how differential constraints
influence SAT-based collision search in reduced-round SHA-256.

Under a fixed collision model (18-step compression function, standard IV, XOR
differences) and a fixed CNF encoding, the project compares eight
configurations that enable or disable three groups of differential
constraints from Sanadhya & Sarkar (2008), and measures their effect on
Kissat collision search. Follow-up experiments then decompose and control
those groups.

The repository contains:

- A C11 SHA-256 reference library supporting 1–64 steps, custom IVs and
  intermediate-state traces. Compression accepts raw 512-bit blocks; the full
  hash function handles padding and block chaining. It independently verifies
  every collision the solver returns.
- A Python encoder that generates the eight 18-step collision CNFs and a
  shared variable mapping. See the [CNF specification](docs/encoding/cnf_encoding_spec.md).
- Resumable experiment runners for the pilot, formal and follow-up batches,
  with offline report and analysis tools.
- A static research dashboard of the published results, deployed at
  <https://potato-yen.github.io/sha256-differential-sat/>.

## Project structure

```text
.
├── include/sha256.h        Public API of the SHA-256 reference library
├── src/sha256.c            Compression function, message schedule, traces, full hash
├── examples/               Usage example (sha256-example.c: full hash and 18-step compression)
├── encoder/                Collision CNF generation and Group C random controls
├── scripts/                Experiment runners, report generators and offline analyses
├── tests/                  C unit tests, literature checks, CNF and experiment tests
├── dashboard/              React + ECharts research dashboard (see dashboard/README.md)
├── docs/
│   ├── STATUS.md                   Current research progress and open decisions
│   ├── encoding/                   CNF encoding specification
│   ├── design/                     Pilot and formal experiment design
│   ├── followups/                  Follow-up designs, reports and Round 2 plans (round1/, round2/)
│   ├── experiments/                Published batches (pilot, formal, followups/*)
│   ├── validation/                 Literature and auxiliary-condition audits
│   ├── proposal/                   Research proposal
│   └── references/                 Reference papers
├── .github/workflows/      Tests and dashboard deployment
├── Makefile
└── build/                  Build outputs (generated, not tracked)
```

## Requirements

- Linux or macOS
- A C11 compiler (GCC or Clang), Make, and `ar`
- Python 3.9+ for CNF generation, experiments and tests (standard library only)
- Kissat 4.0.4 for solver verification and experiments
- `util-linux` (`prlimit`) on Linux when enforcing `--memory-limit-bytes`
- Node.js 24 and npm for the dashboard only

## Kissat setup

From the project root, build the pinned release. The build uses the C
toolchain above and requires Git.

```sh
mkdir -p build
git clone --depth 1 --branch rel-4.0.4 https://github.com/arminbiere/kissat.git build/kissat-4.0.4
(cd build/kissat-4.0.4 && ./configure && make -j"$(nproc)")
```

On macOS, use `make` in place of `make -j"$(nproc)"`. The commands below
assume `KISSAT=build/kissat-4.0.4/build/kissat`.

## Build and test

```sh
make          # Build library, example, and test binaries
make example  # Build and run examples/sha256-example.c (full hash and 18-step compression)
make test     # Run C, hashlib, CNF and experiment analysis tests (no solver)
make test-c   # Run C tests only
make test-cnf-kissat KISSAT=build/kissat-4.0.4/build/kissat  # Solver checks
python3 -m unittest discover -s tests -p test_export_collisions.py
make clean    # Remove build/
make help     # List available targets
```

To select a compiler, use `make -B test CC=gcc` or `make -B test CC=clang`.
Rebuild with `-B` when switching compilers or build flags.

## Running experiments

Every runner needs the C trace driver, which verifies each SAT result:

```sh
make build/cnf_trace_driver
KISSAT=build/kissat-4.0.4/build/kissat
```

All runners are resumable: rerun the same command on the same output
directory to continue an interrupted batch. Changing the timeout, workers,
configurations, seeds or code revision requires a new directory. Parameters
and rules are documented in [EXPERIMENT_DESIGN.md](docs/design/EXPERIMENT_DESIGN.md)
and [FOLLOWUP_DESIGN.md](docs/followups/round1/FOLLOWUP_DESIGN.md).
Round 2 extends this with a second solver, ablations and a level-0 propagation study
([Round 2 overview](docs/followups/round2/README.md)).

### CNF generation

```sh
python3 -m encoder build/cnf-18   # Eight DIMACS instances and mapping.json
```

The runners generate and check their own CNFs, so this step is only needed
to inspect the instances.

### Known-vector checks

Fix all message bits to a published collision (Table 3, or `--pair 4` for
Table 4) and confirm Kissat recovers it under each configuration.

```sh
python3 -m scripts.run_fixed_input_checks build/fixed-input-checks \
  --configs 000 111 --seeds 1 2 --timeout 60 --jobs 2 --kissat "$KISSAT"
```

### Pilot and formal experiments

```sh
# Pilot (default seeds 1–5)
python3 -m scripts.run_experiment build/pilot-18 \
  --phase pilot --seeds 1 2 3 4 5 --timeout 60 --workers 2 --kissat "$KISSAT"

# Formal, with the parameters of the published batch
python3 -m scripts.run_experiment build/formal-18 \
  --phase formal --seeds $(seq 101 200) --timeout 300 --workers 12 --kissat "$KISSAT"

# Report
python3 -m scripts.summarize_experiment build/formal-18/manifest.json build/formal-18/runs.csv
```

`scripts.export_collisions` re-verifies a published batch and rewrites its
`collisions.jsonl`; its raw directory must match the published `manifest.json`
and `runs.csv` byte for byte.

To split a batch across identical machines, pass the same full `--seeds` to
each and a subset with `--shard-seeds`, then merge the reports with
`summarize_experiment --shard MANIFEST RUNS`.

### Follow-up experiments

Four exploratory plans run variants of the A/B/C constraints on shared seeds
201–300 and are reported apart from the formal results:

| Plan | Purpose |
|---|---|
| `b-decomposition` | Decompose Group B and add Group A word by word |
| `c-context` | Whether the effect of Group C depends on A and B |
| `c-random` | Group C against matched random-bit controls |
| `w5-holdout` | Hold-out test of the frozen W5 rule on fresh seeds |

```sh
python3 -m scripts.run_followup build/followup-w5 --plan w5-holdout \
  --timeout 300 --workers 12 --kissat "$KISSAT"
python3 -m scripts.summarize_followup build/followup-w5/manifest.json build/followup-w5/runs.csv
```

Use `--variants` to override a plan's variant list and `--seeds` to use other
seeds. Compare batches only when they ran on the same host, worker count and
solver settings.

### Offline analyses

These read published data and need no solver:

```sh
python3 -m scripts.step4_carry docs/experiments/formal/collisions.jsonl        # Step-4 carries
python3 -m scripts.w5_rule docs/experiments/formal/collisions.jsonl --config 100 # W5 rule
python3 -m scripts.make_random_controls --check   # Reproduce encoder/random_controls.json
python3 -m scripts.summarize_alamgir2024          # Success rates from Alamgir et al. Table 3
```

## Dashboard

Generate the dashboard data from the published batches, then start the
development server:

```sh
python3 -m scripts.prepare_dashboard_data
cd dashboard
npm ci
npm run dev
```

See [dashboard/README.md](dashboard/README.md) for the data format, the
browser test suite and the preview build. Pushes to `main` rebuild and deploy
the dashboard through GitHub Actions.
