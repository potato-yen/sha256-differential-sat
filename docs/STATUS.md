# Project Status

Last updated: 2026-12-24

## Current Phase

Pilot and formal experiments (Phase 5).

The [CNF encoding specification](encoding/cnf_encoding_spec.md) defines the implemented direct DIMACS encoder and shared mapping. Fixed-input correctness verification and unfixed-input Kissat 4.0.4 pipeline integration are complete. See the [README](../README.md#kissat-setup-on-ubuntu) for the pinned build commands.

The [experiment design](design/EXPERIMENT_DESIGN.md) specifies validation gates, paired-seed runs, and the results to record for the eight configurations. Both the fixed-input check tool and the unfixed-input experiment runner support parallel runs, reproducible per-seed scheduling, independent C verification, per-run logs, and resume. The offline report computes success rates, PAR2, paired factorial effects (or reduced 4-configuration sequential contrasts), Table 1 and Group C conformity rates, and solver statistics summaries. Both measurement batches are complete. The [pilot](experiments/pilot/collisions.jsonl) and [formal](experiments/formal/collisions.jsonl) archives contain 29 and 692 independently reverified on-time collisions, respectively.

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
- [x] Integrate Kissat
- [x] Decode and independently verify SAT solutions

### Phase 4 — Differential Constraints

- [x] Audit Table 2 and §6.1 auxiliary conditions on both known collision pairs, separating original conditions, literal probes, alternatives, and carry observations
- [x] Formalize Group A — Message differences
- [x] Formalize Group B — Internal state differences
- [x] Record the approved Group C scope as 32 original bit conditions per message, with source and bit indices
- [x] Document excluded or ambiguous literature conditions
- [x] Implement independently configurable constraint groups
- [x] Verify constraint correctness and compatibility

### Phase 5 — Experiments and Analysis

- [x] Conduct preliminary feasibility experiments
- [x] Finalize experimental parameters
- [x] Evaluate all eight constraint configurations
- [x] Verify the [offline dashboard data](../dashboard/README.md) against both reports and all 721 archived collisions (Task 2a)
- [x] Build and locally verify the bilingual static dashboard for performance, factorial effects, differential traces, solver behavior and run exploration (Tasks 2b–2d)
- [x] Add the GitHub Pages build and deployment workflow. Live publication remains unverified.
- [x] Add the bilingual Follow-up Trials dashboard for all four exploratory batches. Regenerated the archive reports exactly and locally verified the static build, deep links, paired views and scoped exports in Chrome.
- [ ] Collect and analyze experimental results
- [x] Implement the exploratory follow-up tooling motivated by the formal results ([follow-up design](followups/round1/FOLLOWUP_DESIGN.md)): constraint-subset variants on the shared base CNF and mapping, per-atom C verification, the frozen W5 eight-index rule, and the `w5-holdout`, `b-decomposition` and `c-context` plans
- [x] Analyze the step-4 carries of all 400 formal collisions with Group A ([step-4 carry analysis](experiments/formal/step4_carry.md))
- [x] Add matched random controls for Group C and the `c-random` plan: same form and words as each C condition, another bit index where all four known messages agree, five reproducible sets
- [x] (Optional) Run the follow-up batches on the formal host and report them apart from the formal results ([observation report](followups/round1/FOLLOWUP_OBSERVATION_REPORT.md); archives in [experiments/followups](experiments/followups/))
- [x] Finalize the [Follow-up Round 2 plans](followups/round2/README.md) (master plan, P1 CaDiCaL, P2 ablation, P3 level-0 propagation) after independent review
- [x] Implement and test the Round 2 tooling: the shared statistics module `scripts/stats_v2.py` (S0), the ablation plans and pre-specified family report (P2), the CaDiCaL runner, reports and fixed-input checks (P1), and the level-0 propagation check with its read-only Kissat probe (P3)
- [x] Run the Round 2 batches on the formal host and report them apart from the formal results: P1 CaDiCaL formal (900 runs) and Kissat bridge (200 runs), P2 ablation (1,200 runs), P3 stages 1-3
- [x] Integrate Follow-up Round 2 (P1 Cross-Solver Analysis, P2 Constraint Ablation, P3 Propagation Mechanism) into the bilingual static dashboard with offline `stats_v2` data generation, validation tests, and Playwright verification
- [ ] Interpret results with reference to the underlying cryptographic and SAT-solving principles
- [ ] Prepare the final research report

## Established Findings

- Both literature collision pairs have been reproduced under the standard IV at 18 steps.
- Both pairs conform to the complete Table 1 XOR differential path.
- The combined Group A and Group B constraints have known feasible collision solutions under the primary research model.
- Both known collision pairs satisfy the selected 32 Group C conditions on each message, in addition to A and B. Kissat 4.0.4 returned SAT for both input-fixed pairs in all eight configurations. Decoded witnesses and internal traces matched the C reference.
- Group C uses the unambiguous Table 2 bit conditions shared by all four known messages. The [Table 2 and §6.1 audit](validation/table2_auxiliary_conditions.md) records failed original conditions, unresolved ambiguities, and alternative interpretations, including the six §6.1 W4 free-bit heuristics that remain diagnostic only.
- Independently verified the published 38-step semi-free-start collision from Alamgir et al. (2024). The [validation report](validation/alamgir2024.md) documents a word-boundary issue in the printed chaining value and summarizes the published success counts.
- Post hoc, in all 400 formal collisions with Group A, δe4 has the signed form ±2⁹ ± 2¹⁸ ± 2²⁹ (optionally + 2³¹). The 72 configuration `100` collisions that deviate only at Δe4 and its copies extend carry runs from bits 9, 18 and 29, and step 5 absorbs the difference modularly: δ(Σ1(e4) ⊞ Ch ⊞ W5) = 2³¹ in every sample.
- With unfixed message inputs under configuration `111`, Kissat 4.0.4 finds distinct 512-bit message pairs within seconds that decode cleanly through `mapping.json` and pass independent C verification for 18-step standard-IV working/output collision, full Table 1 conformity, and all 64 Group C bit conditions.

## Open Decisions

- The [formal manifest](experiments/formal/manifest.json) records the finalized host, resource limits, timeout and seeds.
- Decision D5 of [P1](followups/round2/FOLLOWUP_P1_CADICAL.md) is settled: CaDiCaL runs with its default options. Under them the seed first reaches the search at the first random walk, so a variant that solves earlier runs one identical search for every seed; the [seed diagnostic](followups/round2/FOLLOWUP_P1_SEED_DIAGNOSTIC.md) records the evidence and the limitations every P1 report must carry.
- The follow-up experiments in [FOLLOWUP_DESIGN.md](followups/round1/FOLLOWUP_DESIGN.md) are optional exploratory work. The final report is based on the eight formal configurations; follow-up results, if available in time, go to an appendix or a further-work section and do not block the report.

## Blockers

None.

## Maintenance

This document is a shared snapshot of the current research status, not a chronological development log.

- Update this document when a milestone is completed, a major decision is made, or a blocker is identified or resolved.
- Keep completed milestones concise.
- Remove resolved decisions and blockers from their respective sections.
- Use GitHub Issues and Pull Requests for individual tasks and technical discussions.
- Use Git history for historical changes.
- Do not mark unverified work as completed.
