# Dashboard data

Run from the repository root with Python 3.9+, Make and a C11 compiler.

```sh
make build/cnf_trace_driver
python3 -m scripts.prepare_dashboard_data
python3 -m unittest discover -s tests -p test_dashboard_data.py
```

The generator reads the published Pilot, Formal, four Round 1 follow-up batches
and all Round 2 batches (P1–P3) under `docs/experiments`. It checks their
Markdown reports against the archived files (normalizing only the Python report
version line on Round 2). For Pilot and Formal, it verifies coverage by phase,
configuration, seed and attempt, then checks every archived pair against the C
reference. For Round 1 and Round 2, it checks the archived verification flags,
source hashes, trial coverage, P3 tool gates and report consistency. Generation
runs offline with no solver. Regenerate the ignored `dashboard/public/data`
directory before using the dashboard. Validation of all batches finishes before
any files are written.

## File layout

- `reference_path.json` contains Sanadhya & Sarkar (2008) Table 1, the two
  literature pairs from Tables 3 and 4, and the selected Table 2 subset.
  Literature samples never enter experiment statistics.
- `{phase}/summary.json` contains metadata and per-configuration statistics.
  Rates are fractions. Missing estimates are null. Collision success counts
  verified SAT within the original deadline. Path recovery counts those
  successes matching all 162 cells. Both divide by all runs. Conditional
  path conformity, output equality and Group C conformity divide by successes.
  Group C requires 64/64. Success times are sorted seconds. Cumulative points
  are [seconds, successes by that time / all runs]. Mean PAR2 charges twice
  the deadline for each failure. This penalty is a cost, not elapsed time.
  Solver summaries use available observations per field, both pooled as in
  the report and separately by status. RSS peaks are in MiB.
- `{phase}/comparisons.json` stores differences in seed array order. For
  `x-y` the direction is y minus x. A single changed bit identifies a simple
  effect (off to on). Higher collision success in percentage points and lower
  PAR2 in seconds count as improvements. Ties use exact equality. Counts and
  rates cover all seeds. Factorial values use the report's per-seed differences
  of differences averaged over unused factors. Signs for interactions describe
  contrasts, not benefits of switching a configuration.
- `{phase}/{ABC}/runs.json` preserves typed CSV fields, replacing diagnostics
  with an error flag. TIMEOUT work counts are censored at stopping time.
  They do not measure inherent difficulty or bound work on a rerun.
- `{phase}/{ABC}/collisions.json` is indexed by successful seed. Each matrix
  uses steps 0–17 and columns W followed by post-step a–h. Words are eight
  hex digits. The two Group C strings follow reference condition order,
  one flag per bit (1 for satisfied), LSB index 0. Equations apply at the
  named bit after word arithmetic. See the [condition audit](../docs/validation/table2_auxiliary_conditions.md).
- `{phase}/{ABC}/aggregate.json` counts successful records. Duplicate fraction
  is one minus unordered distinct pairs divided by records. Patterns use all
  18 XOR schedule words. Times and solver arrays align with each pattern's
  seeds. Cell match fractions, Hamming weight counts and Table 1 histograms
  weight each successful record equally, including repeated pairs.

## Follow-up Studies (Round 1 & Round 2)

The sidebar separates **Core Experiment** (the six Formal/Pilot pages) from
**Extended Studies**: **Cross-Solver Analysis** (`#cross-solver`, Round 2 P1)
and **Follow-up Studies** (`#followups`, Round 1 Exploratory Trials + Round 2
Constraint Ablation P2 and Propagation Mechanism P3).

### Round 1 · Exploratory Trials

`#followups` opens the Follow-up Studies Overview, showing a stratified summary
panel (Round 1 exploratory totals across the four batches — 7,100 runs — above
a separate Round 2 summary row for P2 ablation and P3 probe runs, without
pooling across tiers) and a six-card grid linking to W5 Holdout, B Decomposition,
C Context, C Random, Constraint Ablation and Propagation Mechanism. Repeated
variants and seeds in different batches count as separate trials. Missing or
invalid `plan`, `bg` or `sub` parameters default to `#followups`. For a direct
link to a batch or background, use `#followups?plan=w5-holdout` or
`#followups?plan=c-context&bg=A%2BB`. Overview requests only
`followups/index.json` and `round2/index.json`; each Round 1 batch view requests
`followups/index.json` and the selected batch on entry.
[Follow-up Round 1 archives](../docs/experiments/followups)

### Round 2 · Cross-Solver, Ablations & Propagation Mechanism

All Round 2 statistics are generated offline via `scripts/prepare_followup_v2_data.py`
directly from `scripts/stats_v2.py`, `scripts/summarize_cadical.py`,
`scripts/summarize_followup.py` and `scripts/check_level0.py`, and written under
`dashboard/public/data/round2/` without exposing raw `m1_hex`/`m2_hex` pairs:

- `round2/index.json`: summary counts for the Follow-up Studies overview.
- `round2/cross_solver.json` (`#cross-solver`, `#cross-solver?phase=pilot`):
  CaDiCaL 2.2.1 Formal (9 variants × 100 seeds) and Pilot (9 × 5, strictly
  separated), Kissat Formal (8 × 100) and Kissat Bridge (2 × 100), Family
  P1-A/A′/B/C/D statistics (Welch permutation, Holm-adjusted p-values, RMST and
  scale-free ratio sensitivity), and Decision D5 trajectory diagnostics.
- `round2/ablation.json` (`#followups?plan=ablation`, `&sub=bc|ac`):
  Pre-specified B-background (`ablation-bc`, 800 runs) and A-background
  (`ablation-ac`, 400 runs) ablations on seeds 301–400, preserving full variant
  names alongside readable aliases, Holm-adjusted primary/replication/secondary
  families, McNemar path tests and W5 rule replication.
- `round2/propagation.json` (`#followups?plan=propagation`):
  Three-stage level-0 propagation probe (Stage 1 Pure BCP, Stage 2 initial
  preprocessing + 6 sub-switch/effort configs including non-default
  `sweepcomplete`, Stage 3 20-seed search events deduplicated across shared
  M1/M2 equivalence representatives, and all 4 tool validation gates).
[Follow-up Round 2 archives](../docs/experiments/followups-v2)

- `followups/index.json` contains the total trial, result status and contrast
  counts, common manifest settings, bootstrap parameters, the Table 2 step
  behind each of the 32 Group C conditions and summaries for the four batches.
- `followups/{plan}.json` contains the batch metadata, ordered variants,
  64 manifest contrasts across the four files, applicable control groups
  and W5 rule counts. Each variant's PAR2, conflict, status and success arrays
  align with that batch's seed array; conflicts are null where a run reported
  none and are truncated by the timeout where it did. The payloads use
  `scope: "followup"` and omit collision messages. Chart exports use
  `followup-{plan}-` filenames.
- `group_c_satisfied` counts the verified collisions whose two messages both
  satisfy each Group C condition, individually and per Table 2 step, where a
  step counts only when every condition it lists holds. Variants whose CNF
  never contained those clauses are counted the same way, so the counts are
  sample observations rather than established logical implications.
- Each contrast pairs seeds within one batch and reports after minus before.
  Success differences are in percentage points. Mean ΔPAR2 and its 95%
  percentile interval are in seconds. The interval uses 5,000 paired
  resamples with seed 256 and no multiple-comparison correction. Failures
  contribute 600 seconds to PAR2. Path statistics divide by verified
  on-time collisions, with zero successes shown as no samples.

## Exploratory scope

Paired bootstrap draws use Python Random seed 256 and 5,000 samples per phase.
Each draw resamples the original number of seeds with replacement, retaining
all eight observations together. The same indices apply to both metrics
and every contrast. The interval uses the 2.5th and 97.5th percentiles of
resampled means with linear interpolation at (N − 1)p. Constant contrasts
can give zero-width intervals. Pilot has only five seeds.

Intervals and pattern summaries are post-hoc exploratory. They describe
random-seed variation on one fixed CNF per configuration under this encoding,
18-step path and Kissat setup. Frequencies do not estimate shares of the
feasible solution space or establish logical implications or solver mechanisms.

## Local web app

Use Node.js 24 and npm. After generating the data as above, run these commands
from the repository root.

```sh
cd dashboard
npm ci
npm run dev -- --host 127.0.0.1 --port 5177 --strictPort
```

Open [the local dashboard](http://127.0.0.1:5177/sha256-differential-sat/).
The hash carries the page, phase, configuration and seed. For example,
`#differential?phase=formal&config=010&seed=101` opens a collision.
The theme and language are saved locally. The site uses system fonts and
fetches only generated static files at runtime.

In a second terminal, run the following from the repository root. The browser
checks use Playwright with installed Chrome by default. Set BROWSER_CHANNEL
to another installed Playwright channel if needed.

```sh
cd dashboard
npm run check
npm run build
npm test
```

The browser suite saves screenshots of the six research pages, the Follow-up
Trials overview and all four Follow-up Trials batch tabs under the ignored
`screenshots/` directory. It checks
desktop and mobile layouts, dark and light themes, both languages, navigation,
exports, data requests, and recovery from a failed request. Inspect labels,
tooltips, keyboard focus, contrast and horizontal scrolling.

To verify the static build, run the preview server from `dashboard/`.

```sh
npm run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

Run the browser suite against the preview server in another terminal.

```sh
BASE_URL=http://127.0.0.1:4173/sha256-differential-sat/ npm test
```

The build publishes five JSON files in `dist/data/followups/`.

Performance box plots interpolate quartiles at (n − 1)p and show the full
successful range. Timeout sensitivity reclassifies recorded on-time successes
at the selected threshold and charges twice that threshold for every other
run. This is exploratory censoring. Propagations per decision uses the two
counts from the same run and excludes absent counts and zero denominators.
Data Explorer exports all filtered rows in the displayed order. Import ABC
as text to retain leading zeros in spreadsheet software.

## GitHub Pages

Select GitHub Actions as the Pages source in repository settings.
The workflow in `.github/workflows/deploy-dashboard.yml` installs locked
dependencies, builds the independent C driver, validates the archives, generates
the JSON and builds Vite. Only the contents of `dashboard/dist` are published
on a push to main or a manual dispatch on main. The configured project URL is
https://potato-yen.github.io/sha256-differential-sat/ . Change the Vite base
if serving from a different project path.
