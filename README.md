# SHA-256 Differential SAT

An experimental research framework for studying how differential constraints
influence SAT-based collision search in reduced-round SHA-256.

The current implementation is a C11 SHA-256 reference library, supporting
1–64 steps, custom IVs, and intermediate-state traces. Compression accepts raw
512-bit blocks; the full hash function handles padding and block chaining.

## Project structure

```text
.
├── include/sha256.h        Public API of the SHA-256 reference library
├── src/sha256.c            Compression function, message schedule, traces, full hash
├── sha256-example.c        Usage example (full hash and 18-step compression)
├── tests/
│   ├── test_sha256.c                 C unit tests and standard test vectors
│   ├── test_literature_collisions.c  18-step collisions and differential path checks
│   ├── hash_driver.c                 CLI driver used by the hashlib cross-check
│   └── test_hashlib.py               Cross-validation against Python hashlib
├── docs/
│   ├── STATUS.md           Current research progress and open decisions
│   ├── proposal/           Research proposal
│   └── references/         Reference papers
├── Makefile
└── build/                  Build outputs (generated, not tracked)
```

## Requirements

- Linux or macOS
- A C11 compiler (GCC or Clang), Make, and `ar`
- Python 3 for the independent hash verification tests (standard library only)

## Build and test

```sh
make          # Build library, example, and test binaries
make example  # Build and run sha256-example.c (full hash and 18-step compression)
make test     # Run C tests and compare against Python hashlib
make test-c   # Run C tests only
make clean    # Remove build/
make help     # List available targets
```

To select a compiler, use `make -B test CC=gcc` or `make -B test CC=clang`.
Rebuild with `-B` when switching compilers or build flags.
