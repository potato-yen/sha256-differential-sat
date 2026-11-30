# AGENTS.md

## 1. Project Overview

This repository contains an experimental research framework for studying the impact of differential constraints on SAT-based collision search in reduced-round SHA-256.

The primary research question is:

> Under a fixed collision model, round count, and CNF encoding, how do different types and combinations of differential constraints affect the efficiency and stability of SAT-based collision search?

This is an academic research project. Its priorities are correctness, reproducibility, controlled experimentation, and theoretically grounded analysis.

The project does not aim to break full-round SHA-256, discover new differential paths, or exceed existing collision attack records.

## 2. Research Materials

The following documents are available locally and should be consulted when relevant.

| Path | Description |
|---|---|
| `docs/proposal/*.pdf` | Project research proposal |
| `docs/references/2008-142.pdf` | Sanadhya & Sarkar (2008), *Attacking Reduced Round SHA-256* |
| `docs/references/23590.pdf` | Davydov et al. (2025), *Analysis of the Cryptographic Strength of the SHA-256 Hash Function Using the SAT Approach* |
| `docs/references/paper5.pdf` | Alamgir et al. (2024), *SHA-256 Collision Attack with Programmatic SAT* |

### Research Proposal

The proposal defines the research scope, experimental methodology, constraint classification, evaluation metrics, and expected deliverables.

Treat it as the primary source of project-specific research requirements, subject to subsequent explicitly approved decisions.

### Sanadhya & Sarkar (2008)

The primary source of differential constraints and reference collision vectors.

Relevant sections and tables:

- Section 3: SHA-256 specification and notation.
- Section 4: Local collisions and differential paths.
- Section 5: Construction of the 18-step differential path.
- Section 6: Message modification techniques and auxiliary conditions.
- Table 1: 18-step differential path.
- Table 2: Conditions supporting the differential path.
- Tables 3 and 4: Known 18-step collision pairs under the standard IV.

### Davydov et al. (2025)

A reference for SAT-based cryptanalysis and the practical effects of differential constraints on collision search.

Relevant topics:

- CNF encoding approaches.
- Kissat-based collision search.
- Effects of individual differential constraints.
- Table 3: Known 19-round collision pair.

### Alamgir et al. (2024)

A technical reference for combining differential cryptanalysis with SAT solving.

Relevant topics:

- Section 2: SHA-256, differential cryptanalysis, and SAT background.
- Section 3: SAT encoding of SHA-256 and differential conditions.
- Section 6: Experimental methodology and results.

Programmatic SAT and computer algebra integration are reference techniques, not current implementation requirements.

## 3. Research Model

The primary experimental configuration is:

- Algorithm: SHA-256 compression function.
- Round count: 18 steps.
- Input: Two distinct 512-bit message blocks.
- Initialization: Standard SHA-256 IV shared by both instances.
- Output: Equal 256-bit states after the specified number of steps.
- Difference representation: Bitwise XOR.
- Padding: Excluded from the compression-function collision model.

The collision condition is:

```text
M != M'
H18(M) == H18(M')
```

Under the same fixed IV, equality of the final working states is equivalent to equality of the feed-forward outputs.

Use zero-based step indexing consistent with Sanadhya & Sarkar (2008). Bit 0 denotes the least significant bit, and bit 31 denotes the most significant bit.

Do not silently substitute a free-start or semi-free-start collision model for the standard-IV model.

## 4. Differential Constraint Groups

The research classifies constraints derived from the same 18-step differential path into three independently configurable groups.

### Group A — Message Differences

- Derived from the message difference column (ΔW) of Table 1 in Sanadhya & Sarkar (2008).
- Covers message schedule words W0 through W17.
- W16 and W17 must be derived through the actual SHA-256 message schedule rather than treated as independent message inputs.

### Group B — Internal State Differences

- Derived from the internal state differences in Table 1.
- Explicitly constrains Δa and Δe at each step.
- Differences in the remaining six working registers follow from the SHA-256 register update relationships and the fixed initial state.

### Group C — Auxiliary Conditions

- Derived from Table 2 of the same paper.
- Includes conditions concerning IF/Ch, MAJ, intermediate values, message bits, and modular addition behavior.
- Each condition must be traced back to its original source.
- Ambiguous or non-encodable conditions must be documented explicitly.
- Do not invent replacement conditions or silently reinterpret the original conditions.

Group C contains heuristic auxiliary conditions intended to increase the probability of following the differential path. These conditions are not guaranteed to be sufficient for a collision or necessary for all collisions.

Pay special attention to mathematical notation in the original PDF, especially negation symbols, bit indices, and modular addition. Extracted PDF text may not preserve these correctly.

### Experimental Combinations

The primary experiment uses a full factorial design:

| Configuration | A | B | C |
|---|---|---|---|
| 000 | Off | Off | Off |
| 001 | Off | Off | On |
| 010 | Off | On | Off |
| 011 | Off | On | On |
| 100 | On | Off | Off |
| 101 | On | Off | On |
| 110 | On | On | Off |
| 111 | On | On | On |

The classification does not assume logical independence between constraint groups.

## 5. Technical Direction

### SHA-256 Reference Implementation

Use C for the independent SHA-256 reference implementation.

The implementation should:

- Support configurable round counts from 1 to 64.
- Use explicit 32-bit unsigned integer operations.
- Separate the compression function from message padding and full hash processing.
- Support the standard IV and configurable IVs.
- Expose message schedule words and intermediate working states for differential analysis.
- Distinguish the final working state from the feed-forward output.
- Prioritize correctness, readability, and traceability to the mathematical specification.

The reference implementation serves as an independent verification mechanism for collision candidates produced by the SAT solver.

### SAT and CNF Encoding

- Use DIMACS CNF as the solver input format.
- Use Kissat as the primary SAT solver.
- Evaluate existing encoding tools and direct CNF generation before finalizing the encoding approach.
- Preserve the mapping between CNF variables and cryptographic state variables.
- Ensure that solver assignments can be decoded into concrete message blocks.

All experimental configurations must share the same base CNF and variable mapping, including auxiliary variables required by the optional constraint groups.

Only the additional constraint clauses should differ between configurations.

### Experiment Infrastructure

Python is the preferred language for experiment orchestration, result processing, and statistical analysis.

The exact implementation architecture, directory structure, dependencies, and interfaces should evolve according to actual requirements.

Avoid unnecessary abstractions and premature optimization.

## 6. Verification Requirements

Correctness must be established before performance experiments.

Verification should include:

1. Standard SHA-256 test vectors for the full 64-step implementation.
2. Comparison against an established SHA-256 implementation for complete hash computation.
3. Verification of known 18-step collision vectors from Sanadhya & Sarkar (2008), Tables 3 and 4.
4. Verification of the differential path followed by known collision vectors.
5. Evaluation of known collision vectors against the selected Group C conditions.
6. Independent verification of every collision candidate returned by the SAT solver.

A SAT result alone is not sufficient evidence of a valid cryptographic collision.

Do not modify cryptographic operations, collision definitions, constraints, or expected test results merely to make tests pass.

## 7. Experimental Methodology

The primary evaluation metrics are:

- Verified collision success rate within a fixed timeout.
- PAR2: actual solving time for successful runs and twice the timeout for unsuccessful runs.

Additional metrics may include:

- Runtime distribution.
- Timeout rate.
- Differential path conformity rate among verified collisions.
- Auxiliary condition conformity.
- CNF variable and clause counts.
- CNF generation time.
- Solver statistics, when available.

All configurations must use consistent experimental settings, including:

- Collision model and round count.
- Base CNF encoding.
- Solver version and options.
- Random seed set.
- Timeout and resource limits.
- Computational environment.

Record SAT, UNSAT, UNKNOWN, and timeout outcomes separately.

Do not assume that additional constraints necessarily improve solver performance. A smaller feasible solution space does not guarantee a shorter solving time.

Distinguish empirical observations from theoretical conclusions. Runtime measurements alone do not establish the internal causes of solver behavior.

## 8. Development Guidelines

When working in this repository:

- Consult the relevant research materials before implementing cryptographic or experimental logic.
- Keep cryptographic correctness and experimental reproducibility above implementation convenience.
- Prefer simple, explicit, and maintainable implementations.
- Keep changes focused on the requested task.
- Avoid implementing unrelated future research stages prematurely.
- Document non-obvious mathematical assumptions and implementation decisions.
- Add appropriate tests for new functionality.
- Use Conventional Commits for commit messages.

Do not silently modify the research methodology, experimental assumptions, or cryptographic constraints to simplify implementation or improve experimental results.

If an inconsistency, ambiguity, or feasibility issue is discovered, report it explicitly and explain its implications before introducing a methodological change.

Do not fabricate experimental results or present unverified assumptions as established facts.

## 9. Research Documentation

Keep `README.md` limited to a concise project introduction, prerequisites, and
basic build, run, and test commands. Do not add detailed implementation notes,
test coverage descriptions, research methodology, or literature analysis there;
put such details in relevant code comments or dedicated documentation instead.

The implementation should support explanations of both the research methodology and its theoretical basis.

In particular, preserve traceability between:

- SHA-256 mathematical definitions and their implementations.
- Differential constraints and their original literature sources.
- Cryptographic operations and their CNF encodings.
- Experimental configurations and recorded results.

The final research report should explain why the constraints were introduced, how they were derived, and what the experimental observations support.

Experimental results must not be presented without appropriate methodological and theoretical context.

## 10. Current Project Status

The research proposal has been approved to proceed.

The project is currently in its initial implementation stage. Experimental feasibility has not yet been established.

Development roadmap:

1. Implement and verify the SHA-256 reference implementation.
2. Reproduce known literature collision vectors.
3. Specify and validate differential constraint groups A, B, and C.
4. Establish the CNF encoding and SAT collision search pipeline.
5. Validate the end-to-end search and verification process.
6. Conduct preliminary experiments.
7. Finalize experimental parameters.
8. Conduct controlled experiments and analyze the results.

The current development priority is the SHA-256 reference implementation.

Follow the specific task provided by the user rather than attempting to complete the entire roadmap in a single session.
