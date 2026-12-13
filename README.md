# SHA-256 Differential SAT

An experimental research framework for studying how differential constraints
influence SAT-based collision search in reduced-round SHA-256.

The C11 SHA-256 reference library supports
1–64 steps, custom IVs, and intermediate-state traces. Compression accepts raw
512-bit blocks; the full hash function handles padding and block chaining.
The Python encoder generates the eight 18-step collision CNFs and a shared
variable mapping. See the [CNF specification](docs/cnf_encoding_spec.md).

## Project structure

```text
.
├── include/sha256.h        Public API of the SHA-256 reference library
├── src/sha256.c            Compression function, message schedule, traces, full hash
├── encoder/               SHA-256 collision CNF generation
├── scripts/               Experiment runners and offline summary reports
├── sha256-example.c        Usage example (full hash and 18-step compression)
├── tests/
│   ├── test_sha256.c                 C unit tests and standard test vectors
│   ├── test_literature_collisions.c  18-step collisions and differential path checks
│   ├── hash_driver.c                 CLI driver used by the hashlib cross-check
│   ├── test_hashlib.py               Cross-validation against Python hashlib
│   └── test_cnf.py                   CNF verification
├── docs/
│   ├── STATUS.md           Current research progress and open decisions
│   ├── cnf_encoding_spec.md  Encoder and mapping contract
│   ├── proposal/           Research proposal
│   └── references/         Reference papers
├── Makefile
└── build/                  Build outputs (generated, not tracked)
```

## Requirements

- Linux or macOS
- A C11 compiler (GCC or Clang), Make, and `ar`
- Python 3.9+ for CNF generation and tests (standard library only)
- Kissat 4.0.4 for solver verification and experiments
- `util-linux` (`prlimit`) on Linux when enforcing `--memory-limit-bytes`

## Kissat setup on Ubuntu

From the project root, build the pinned release and run the solver tests.
The build uses the C toolchain above and requires Git.

```sh
mkdir -p build
git clone --depth 1 --branch rel-4.0.4 https://github.com/arminbiere/kissat.git build/kissat-4.0.4
(cd build/kissat-4.0.4 && ./configure && make -j"$(nproc)")
```

On macOS, use `make` in place of `make -j"$(nproc)"` in the build command.

## Build and test

```sh
make          # Build library, example, and test binaries
make example  # Build and run sha256-example.c (full hash and 18-step compression)
make test     # Run C, hashlib, and solver-independent CNF tests
make test-c   # Run C tests only
python3 -m encoder build/cnf-18           # Generate CNFs and mapping in a new directory
make test-cnf-kissat KISSAT=build/kissat-4.0.4/build/kissat
python3 -m scripts.run_experiment build/pilot-18 --phase pilot --kissat build/kissat-4.0.4/build/kissat
python3 scripts/summarize_experiment.py build/pilot-18/manifest.json build/pilot-18/runs.csv
make clean    # Remove build/
make help     # List available targets
```

To select a compiler, use `make -B test CC=gcc` or `make -B test CC=clang`.
Rebuild with `-B` when switching compilers or build flags.
