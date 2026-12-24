# Follow-up Round 2

Round 2 extends the eight formal configurations with a second solver, a pre-specified
ablation design and a mechanism study of level-0 propagation. It is reported apart
from the formal results, as Round 1 is.

Read [`FOLLOWUP_V2_PLAN.md`](FOLLOWUP_V2_PLAN.md) first: it fixes the shared model, the
CNF contract, the verification discipline, the statistical assumptions and decision
rules, the `scripts/stats_v2.py` API and module ownership. Each sub-project document
records only its own design.

| Document | Sub-project | Scope |
|---|---|---|
| [`FOLLOWUP_V2_PLAN.md`](FOLLOWUP_V2_PLAN.md) | master | Shared model, statistics contract (S0), ownership, decision rules |
| [`FOLLOWUP_P1_CADICAL.md`](FOLLOWUP_P1_CADICAL.md) | P1 | CaDiCaL cross-solver batch (900 runs) and Kissat bridge (200 runs) |
| [`FOLLOWUP_P1_SEED_DIAGNOSTIC.md`](FOLLOWUP_P1_SEED_DIAGNOSTIC.md) | P1 | Decision D5: CaDiCaL `--seed` diagnostic, locked configuration, limitations |
| [`FOLLOWUP_P2_ABLATION.md`](FOLLOWUP_P2_ABLATION.md) | P2 | Group B and Group C ablation batches with pre-specified families |
| [`FOLLOWUP_P3_LEVEL0_PROPAGATION.md`](FOLLOWUP_P3_LEVEL0_PROPAGATION.md) | P3 | Whether the solver derives the Cs9 and Cs10 units at level 0 |

The seed diagnostic arrives with the P1 tooling, so its link resolves once that has merged.

## Tools

| Sub-project | Code | Tests |
|---|---|---|
| S0 | `scripts/stats_v2.py` | `tests/test_stats_v2.py` |
| P1 | `scripts/run_cadical_experiment.py`, `scripts/summarize_cadical.py` | `tests/test_cadical_experiment.py`, `tests/test_cnf_cadical.py` (`make test-cnf-cadical`) |
| P2 | `scripts/followup.py` (`V2_PLANS`), `scripts/run_followup.py`, `scripts/summarize_followup.py` (`--mode v2`) | `tests/test_followup.py` |
| P3 | `scripts/check_level0.py`, `scripts/patches/kissat-4.0.4-level0-probe.patch` | `tests/test_level0.py` (`make test-level0`) |

Every statistic in Round 2 goes through `scripts/stats_v2.py`. The Round 1 plans,
reports and `report()` output are frozen and must stay byte for byte identical.

## State

The tooling is implemented and tested. No Round 2 measurement batch has been run on
the formal host, so `docs/experiments/followups-v2/` does not exist yet. Development
runs on other machines are not archived and their timings are not comparable with the
formal results.
