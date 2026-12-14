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
