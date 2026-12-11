# Project Status

Last updated: 2026-12-11

## Current Phase

CNF encoding approach evaluation.

The SHA-256 reference implementation and literature collision verification are complete. The next objective is to establish a suitable CNF encoding approach before implementing the SAT-based collision search pipeline.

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

- [ ] Evaluate existing CNF encoding tools and direct CNF generation
- [ ] Determine the CNF variable mapping strategy
- [ ] Implement SHA-256 CNF encoding
- [ ] Validate encoding correctness against the reference implementation
- [ ] Implement the collision model
- [ ] Integrate Kissat
- [ ] Decode and independently verify SAT solutions

### Phase 4 — Differential Constraints

- [x] Audit Table 2 and §6.1 auxiliary conditions on both known collision pairs, separating original conditions, literal probes, alternatives, and carry observations
- [ ] Formalize Group A — Message differences
- [ ] Formalize Group B — Internal state differences
- [ ] Formalize Group C — Auxiliary conditions
- [ ] Document excluded or ambiguous literature conditions
- [ ] Implement independently configurable constraint groups
- [ ] Verify constraint correctness and compatibility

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
- The feasibility of Group C and the combined A+B+C configuration has not yet been verified.
- The Table 2 and §6.1 audit confirms literal auxiliary-condition violations on valid collision vectors and unresolved bit-index, word-index, and carry/rest semantics (including the six numbered §6.1 W4 free-bit heuristics). See `docs/validation/table2_auxiliary_conditions.md`; no corrections or final Group C definition have been adopted.

## Open Decisions

- CNF generation approach: existing encoding tools versus direct CNF generation.
- Intermediate variable mapping and auxiliary variable allocation.
- Modular addition encoding strategy.
- Formal representation of Group C conditions, including Table 2's conflicting Step 6 indices and Step 4 carry semantics.
- Experimental timeout, random seed count, and resource allocation.

## Blockers

The printed Table 2 conditions cannot yet serve as an unambiguous Group C specification. The same-copy literal MSB conditions contain a Boolean contradiction; alternative readings remain investigative and require source clarification before adoption.

SAT-based collision search feasibility remains unverified.

## Maintenance

This document is a shared snapshot of the current research status, not a chronological development log.

- Update this document when a milestone is completed, a major decision is made, or a blocker is identified or resolved.
- Keep completed milestones concise.
- Remove resolved decisions and blockers from their respective sections.
- Use GitHub Issues and Pull Requests for individual tasks and technical discussions.
- Use Git history for historical changes.
- Do not mark unverified work as completed.
