# SHA-256 Differential SAT

An experimental research framework for studying how differential constraints
influence SAT-based collision search in reduced-round SHA-256.

The current implementation is a C11 SHA-256 reference library, supporting
1–64 steps, custom IVs, and intermediate-state traces. Compression accepts raw
512-bit blocks; the full hash function handles padding and block chaining.

## Requirements

- Linux or macOS
- A C11 compiler (GCC or Clang), Make, and `ar`
- Python 3 for the independent hash verification tests (standard library only)

## Build and test

```sh
make          # Build build/libsha256.a
make example  # Build and run sha256-example.c (full hash and 18-step compression)
make test     # Run C tests and compare against Python hashlib
make test-c   # Run C tests only
```

To select a compiler, use `make -B test CC=gcc` or `make -B test CC=clang`.
Rebuild with `-B` when switching compilers or build flags.

The public API and trace conventions are documented in
[include/sha256.h](include/sha256.h).
