# Dashboard data

Run from the repository root with Python 3.9+, Make and a C11 compiler.

```sh
make build/cnf_trace_driver
python3 -m scripts.prepare_dashboard_data
python3 -m unittest discover -s tests -p test_dashboard_data.py
```

The generator reads only the published pilot and formal batches under
`docs/experiments`. It checks both Markdown reports verbatim before deriving
additional statistics. It verifies archive coverage by phase, configuration,
seed and attempt, then checks every pair against the C reference. No solver
or network access is required. Regenerate the ignored `dashboard/public/data`
directory before using it. A failed validation leaves previous outputs in place.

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

Expect six pages in both themes and viewport sizes under the ignored
`screenshots/` directory. Inspect labels, tooltips, contrast and horizontal
scrolling. Tests also exercise phase switching, downloads, analysis controls,
collision drill-down, solver selection, filters, pagination and load recovery.
To test the static build, serve it with `npm run preview -- --host 127.0.0.1
--port 4173` and run
`BASE_URL=http://127.0.0.1:4173/sha256-differential-sat/ npm test`.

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
dependencies, builds the independent C driver, verifies both batches, generates
the JSON and builds Vite. Only the contents of `dashboard/dist` are published
on a push to main or a manual dispatch on main. The configured project URL is
https://potato-yen.github.io/sha256-differential-sat/ . Change the Vite base
if serving from a different project path.
