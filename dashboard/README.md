# Dashboard data

Run from the repository root with Python 3.9+, Make and a C11 compiler.

```sh
make build/cnf_trace_driver
python3 -m scripts.prepare_dashboard_data
python3 -m unittest discover -s tests -p test_dashboard_data.py
```

The generator reads the published Pilot, Formal and four follow-up batches
under `docs/experiments`. It checks their Markdown reports byte-for-byte.
For Pilot and Formal, it verifies coverage by phase, configuration, seed
and attempt, then checks every archived pair against the C reference.
For follow-ups, it checks the archived verification flags, source hashes,
trial coverage and report consistency. Generation runs offline with no
solver. Regenerate the ignored `dashboard/public/data` directory before using
the dashboard. Validation of all batches finishes before any files are
written.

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

## Follow-up Trials

The Exploratory navigation item opens the Follow-up Trials Overview at
`#followups`, showing aggregate totals across the four batches (7,100 runs)
and cards linking to W5 Holdout, B Decomposition, C Context and C Random.
Repeated variants and seeds in different batches count as separate trials.
Missing or invalid `plan` or `bg` parameters default to `#followups`. For a
direct link to a batch or background, use `#followups?plan=w5-holdout` or
`#followups?plan=c-context&bg=A%2BB`. Overview requests only
`followups/index.json`; each batch view requests the index and selected batch
on entry.
[Follow-up archives](../docs/experiments/followups)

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

On a phone (viewport at most 640 px), charts drop their desktop minimum
width and fit the screen with tighter margins, smaller axis text, rotated or
thinned crowded labels and legends that wrap onto more lines. Runtime by seed keeps one column
per seed and scrolls sideways with a hint. Wide tables pin their first column
and show edge shadows while scrolling. SVG and PNG exports capture the layout
on screen, so an export taken on a phone is the phone layout; JSON exports
are unchanged. The checks assert that every other chart fits a 390 px screen
and that desktop windows keep the desktop layout.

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
