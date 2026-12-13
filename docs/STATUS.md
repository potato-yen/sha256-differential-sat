# Project Status

Last updated: 2026-12-13

## Current Phase

Kissat pipeline integration.

The [CNF encoding specification](cnf_encoding_spec.md) defines the implemented direct DIMACS encoder and shared mapping. Fixed-input correctness verification is complete. The project uses Kissat 4.0.4 for solver integration and experiments. See the [README](../README.md#kissat-setup-on-ubuntu) for the pinned build commands. The next objective is a solver workflow for unfixed inputs.

The [experiment design](EXPERIMENT_DESIGN.md) specifies validation gates, paired-seed runs, and the results to record for the eight configurations. Fixed-input Kissat tests passed locally. The fixed-input batch tool supports parallel runs, independent C verification, per-run logs, and resume. The offline report computes success rates, PAR2, and paired factorial effects from completed measurement batches. Pilot and formal measurements remain pending.

## Progress

### Phase 1 — SHA-256 Reference Implementation

- [x] Configurable 1–64 step SHA-256 implementation in C
- [x] Standard and custom IV support
- [x] Independent compression function and full hash function
- [x] Message schedule and internal state tracing
- [x] Cross-platform compilation (macOS and Ubuntu)
- [x] Standard SHA-256 correctness tests
- [x] Cross-validation against Python hashlib (206 test cases)

### Phase 2 — Literature Verification

- [x] Reproduce both 18-step collision pairs from Sanadhya & Sarkar (2008), Tables 3 and 4
- [x] Verify distinct input message blocks
- [x] Verify working-state and compression-output collisions under the standard IV
- [x] Verify the complete Table 1 XOR differential path (324 checks across two collision pairs)
- [x] Integrate literature verification into `make test`

### Phase 3 — CNF Encoding and SAT Integration

- [x] Evaluate existing CNF encoding tools and direct CNF generation through literature and source review
- [x] Determine the CNF variable mapping strategy
- [x] Implement SHA-256 CNF encoding
- [x] Validate encoding correctness against the reference implementation
- [x] Implement the collision model
- [ ] Integrate Kissat
- [ ] Decode and independently verify SAT solutions

### Phase 4 — Differential Constraints

- [x] Audit Table 2 and §6.1 auxiliary conditions on both known collision pairs, separating original conditions, literal probes, alternatives, and carry observations
- [x] Formalize Group A — Message differences
- [x] Formalize Group B — Internal state differences
- [x] Record the approved Group C scope as 32 original bit conditions per message, with source and bit indices
- [x] Document excluded or ambiguous literature conditions
- [x] Implement independently configurable constraint groups
- [x] Verify constraint correctness and compatibility

### Phase 5 — Experiments and Analysis

- [ ] Conduct preliminary feasibility experiments
- [ ] Finalize experimental parameters
- [ ] Evaluate all eight constraint configurations
- [ ] Collect and analyze experimental results
- [ ] Interpret results with reference to the underlying cryptographic and SAT-solving principles
- [ ] Prepare the final research report

## Established Findings

- Both literature collision pairs have been reproduced under the standard IV at 18 steps.
- Both pairs conform to the complete Table 1 XOR differential path.
- The combined Group A and Group B constraints have known feasible collision solutions under the primary research model.
- Both known collision pairs satisfy the selected 32 Group C conditions on each message, in addition to A and B. Kissat 4.0.4 returned SAT for both input-fixed pairs in all eight configurations. Decoded witnesses and internal traces matched the C reference.
- Group C uses the unambiguous Table 2 bit conditions shared by all four known messages. The [Table 2 and §6.1 audit](validation/table2_auxiliary_conditions.md) records failed original conditions, unresolved ambiguities, and alternative interpretations, including the six §6.1 W4 free-bit heuristics that remain diagnostic only.
- Independently verified the published 38-step semi-free-start collision from Alamgir et al. (2024). The [validation report](validation/alamgir2024.md) documents a word-boundary issue in the printed chaining value and summarizes the published success counts.

## Open Decisions

- Experimental host and memory limit. The formal timeout follows the recorded pilot outcome under the experiment design.

## Blockers

Kissat search feasibility with unfixed inputs remains unverified.

## Maintenance

This document is a shared snapshot of the current research status, not a chronological development log.

- Update this document when a milestone is completed, a major decision is made, or a blocker is identified or resolved.
- Keep completed milestones concise.
- Remove resolved decisions and blockers from their respective sections.
- Use GitHub Issues and Pull Requests for individual tasks and technical discussions.
- Use Git history for historical changes.
- Do not mark unverified work as completed.
