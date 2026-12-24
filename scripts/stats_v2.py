"""Shared statistics for Follow-up Round 2 (work item S0).

Implements the API contract in docs/followups/round2/FOLLOWUP_V2_PLAN.md §3.4.4
so that the P1 (CaDiCaL) and P2 (ablation) reports use one set of methods:

- paired studentized bootstrap-t: primary test of a within-batch mean difference;
- paired sign-flip randomization: sensitivity test (assumes d_s symmetric about 0);
- exact sign test: nonparametric supplement on P(d > 0) versus P(d < 0);
- studentized (Welch t) permutation and independent resampling: cross-solver
  comparisons, which must never pair runs by seed number;
- exact McNemar and Fisher tests for binary path-structure outcomes;
- Holm–Bonferroni adjustment within one pre-specified family;
- classify_effect: the shared −/+/0a/0a*/0b/0c label and robustness flag (§3.4.3).

Only the standard library is used. Every resampling function that takes a
``label`` draws from ``derive_seed(seed, label)`` so that comparisons in one
report use independent Monte Carlo streams. Extreme-value comparisons accept
``|stat*| >= |stat_obs| - FLOAT_TOL``. Randomization p-values use +1 smoothing,
(1 + hits) / (1 + draws), so they are never 0.

A run is either a mapping with ``status`` and ``seconds`` (or ``solver_seconds``)
or an object with ``status`` and ``seconds`` attributes, such as
summarize_experiment.Run. A run succeeds when it is SAT within the timeout; the
input readers already reject SAT rows without independent verification.
"""

from collections.abc import Mapping
import hashlib
from itertools import combinations
from math import comb, fsum, inf, isfinite, sqrt
import random
from statistics import quantiles

DEFAULT_SEED = 256
FLOAT_TOL = 1e-12
CONFIGS = tuple(f"{number:03b}" for number in range(8))  # ABC masks, as in summarize_experiment

# Thresholds for the descriptive asymmetry flag of difference_diagnostics. The
# flag only prompts a look at the skew and censoring columns; it never changes
# a test or a label.
ASYMMETRY_SKEWNESS = 1.0
ASYMMETRY_CENSORING_GAP = 0.10

MINUS = "\u2212"  # the label for a significant decrease, as written in the plan


def derive_seed(base_seed, label):
    """First 8 bytes of SHA-256("{base_seed}:{label}") as a big-endian integer."""
    digest = hashlib.sha256(f"{base_seed}:{label}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def _rng(seed, label):
    return random.Random(seed if label is None else derive_seed(seed, label))


def _mean(values):
    return fsum(values) / len(values)


def _sample_variance(values, center=None):
    if len(values) < 2:
        return 0.0
    center = _mean(values) if center is None else center
    return fsum((v - center) ** 2 for v in values) / (len(values) - 1)


def _ci95(samples):
    # The 2.5 % and 97.5 % cut points of the inclusive method, as bootstrap_ci uses.
    cuts = quantiles(samples, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def _outcome(run, timeout):
    if isinstance(run, Mapping):
        status = run["status"]
        seconds = float(run["seconds"] if "seconds" in run else run["solver_seconds"])
    else:
        status, seconds = run.status, float(run.seconds)
    return status == "SAT" and seconds <= timeout, seconds


def par2_times(rows, timeout):
    """PAR2 per run: solver seconds when successful, otherwise 2 × timeout."""
    values = []
    for row in rows:
        success, seconds = _outcome(row, timeout)
        values.append(seconds if success else 2 * timeout)
    return values


def capped_times(rows, timeout):
    """Capped time per run (PAR1): min(seconds, timeout) on success, otherwise timeout."""
    values = []
    for row in rows:
        success, seconds = _outcome(row, timeout)
        values.append(min(seconds, timeout) if success else float(timeout))
    return values


def kaplan_meier_rmst(times, events, tau):
    """Kaplan–Meier restricted mean time to success up to tau.

    ``times`` are observed times; ``events`` is True for a success observed at
    that time and False for a censored run. Events after tau count as censored
    at tau. Censored runs leave the risk set after the events at the same time.
    With administrative censoring at tau only, the result equals
    mean(capped_times).
    """
    if len(times) != len(events) or not times:
        raise ValueError("times and events must be non-empty and of equal length")
    if not isfinite(tau) or tau <= 0:
        raise ValueError("tau must be finite and positive")
    observed = []
    for time, event in zip(times, events):
        time = float(time)
        if not isfinite(time) or time < 0:
            raise ValueError("times must be finite and non-negative")
        observed.append((min(time, tau), bool(event) and time <= tau))
    observed.sort(key=lambda item: (item[0], not item[1]))
    at_risk, survival, previous = len(observed), 1.0, 0.0
    curve, pieces = [(0.0, 1.0)], []
    index = 0
    while index < len(observed):
        time = observed[index][0]
        deaths = removed = 0
        while index < len(observed) and observed[index][0] == time:
            deaths += observed[index][1]
            removed += 1
            index += 1
        if deaths:
            pieces.append(survival * (time - previous))
            previous = time
            survival *= 1 - deaths / at_risk
            curve.append((time, survival))
        at_risk -= removed
    pieces.append(survival * (tau - previous))
    censored = sum(not event for _, event in observed)
    return {"rmst": fsum(pieces), "survival_curve": curve, "censored_rate": censored / len(observed)}


def difference_diagnostics(diffs, *, censored_before=None, censored_after=None):
    """Descriptive checks of the paired differences behind the method assumptions.

    ``skewness`` is the adjusted Fisher–Pearson coefficient G1 (None when n < 3
    or the differences have no spread). ``censored_*`` are the censored run
    counts of each arm. ``asymmetry_flag`` is set when |G1| exceeds
    ASYMMETRY_SKEWNESS or the two censoring rates differ by more than
    ASYMMETRY_CENSORING_GAP.
    """
    n = len(diffs)
    if n == 0:
        raise ValueError("diffs must not be empty")
    center = _mean(diffs)
    sd = sqrt(_sample_variance(diffs, center))
    m2 = fsum((d - center) ** 2 for d in diffs) / n
    skewness = None
    if n >= 3 and m2 > 0:
        m3 = fsum((d - center) ** 3 for d in diffs) / n
        skewness = sqrt(n * (n - 1)) / (n - 2) * m3 / m2 ** 1.5
    rate_before = None if censored_before is None else censored_before / n
    rate_after = None if censored_after is None else censored_after / n
    flag = skewness is not None and abs(skewness) > ASYMMETRY_SKEWNESS
    if rate_before is not None and rate_after is not None:
        flag = flag or abs(rate_before - rate_after) > ASYMMETRY_CENSORING_GAP
    return {
        "n": n, "mean": center, "sd": sd, "skewness": skewness,
        "zeros": sum(d == 0 for d in diffs),
        "censored_rate_before": rate_before, "censored_rate_after": rate_after,
        "asymmetry_flag": flag,
    }


def paired_bootstrap_ci(diffs, *, seed=DEFAULT_SEED, resamples=10000, label=None):
    """Percentile 95 % interval of the mean paired difference (uncorrected).

    With label=None and resamples=5000 this reproduces
    summarize_followup.bootstrap_ci bit for bit.
    """
    rng = _rng(seed, label)
    n = len(diffs)
    samples = [fsum(diffs[i] for i in rng.choices(range(n), k=n)) / n for _ in range(resamples)]
    return _ci95(samples)


def paired_relative_ci(before, after, *, seed=DEFAULT_SEED, resamples=10000, label=""):
    """Relative change (mean(after) − mean(before)) / mean(before) with a 95 % interval.

    Each resample draws seed pairs (before_s, after_s) jointly, so the interval
    includes the uncertainty of the denominator. Resamples whose before mean is
    0 are skipped. Degenerate when mean(before) is 0.
    """
    if len(before) != len(after) or not before:
        raise ValueError("before and after must be non-empty and of equal length")
    base = _mean(before)
    if base == 0:
        return {"rel_delta": None, "ci95": None, "degenerate": True}
    rel = (_mean(after) - base) / base
    rng = _rng(seed, label)
    n = len(before)
    samples = []
    for _ in range(resamples):
        picks = rng.choices(range(n), k=n)
        b = fsum(before[i] for i in picks)
        if b != 0:
            samples.append((fsum(after[i] for i in picks) - b) / b)
    if len(samples) < 2:
        return {"rel_delta": rel, "ci95": None, "degenerate": True}
    return {"rel_delta": rel, "ci95": _ci95(samples), "degenerate": False}


def paired_studentized_bootstrap_pvalue(diffs, *, seed=DEFAULT_SEED, resamples=10000, label=""):
    """Two-sided bootstrap-t test of H0: E[d] = 0 (primary within-batch test).

    Resamples are centred at the observed mean, t* = (mean* − mean) / (sd*/√n),
    and resamples with zero spread are skipped. Differences with zero spread
    return pvalue=1.0 and degenerate=True, and so does the case where every
    resample had zero spread (effective_resamples = 0), which leaves the test
    without a reference distribution.
    """
    n = len(diffs)
    if n == 0:
        raise ValueError("diffs must not be empty")
    center = _mean(diffs)
    sd = sqrt(_sample_variance(diffs, center))
    if n < 2 or sd == 0:
        return {"mean": center, "t_obs": None, "pvalue": 1.0, "degenerate": True, "effective_resamples": 0}
    t_obs = center / (sd / sqrt(n))
    rng = _rng(seed, label)
    hits = effective = 0
    for _ in range(resamples):
        sample = [diffs[i] for i in rng.choices(range(n), k=n)]
        sample_mean = _mean(sample)
        sample_sd = sqrt(_sample_variance(sample, sample_mean))
        if sample_sd == 0:
            continue
        effective += 1
        hits += abs((sample_mean - center) / (sample_sd / sqrt(n))) >= abs(t_obs) - FLOAT_TOL
    return {"mean": center, "t_obs": t_obs, "pvalue": (1 + hits) / (1 + effective),
            "degenerate": effective == 0, "effective_resamples": effective}


def paired_sign_flip_pvalue(diffs, *, seed=DEFAULT_SEED, permutations=100000, label=""):
    """Two-sided sign-flip test of H0: d and −d have the same distribution.

    The statistic is |Σ d|. All-zero differences return pvalue=1.0 and
    degenerate=True.
    """
    n = len(diffs)
    if n == 0:
        raise ValueError("diffs must not be empty")
    center = _mean(diffs)
    if all(d == 0 for d in diffs):
        return {"mean": center, "pvalue": 1.0, "degenerate": True}
    total = fsum(diffs)
    observed = abs(total)
    rng = _rng(seed, label)
    hits = 0
    for _ in range(permutations):
        flips = rng.getrandbits(n)
        flipped = fsum(d for i, d in enumerate(diffs) if flips >> i & 1)
        hits += abs(total - 2 * flipped) >= observed - FLOAT_TOL
    return {"mean": center, "pvalue": (1 + hits) / (1 + permutations), "degenerate": False}


def _binomial_two_sided(k, n):
    # Exact two-sided p-value for k successes in n trials with probability 1/2.
    tail = sum(comb(n, i) for i in range(min(k, n - k) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def paired_sign_test_pvalue(diffs):
    """Exact two-sided sign test of P(d > 0) = P(d < 0); ties are dropped."""
    n_pos = sum(d > 0 for d in diffs)
    n_neg = sum(d < 0 for d in diffs)
    n_tie = len(diffs) - n_pos - n_neg
    if n_pos + n_neg == 0:
        return {"n_pos": 0, "n_neg": 0, "n_tie": n_tie, "pvalue": 1.0, "degenerate": True}
    return {"n_pos": n_pos, "n_neg": n_neg, "n_tie": n_tie,
            "pvalue": _binomial_two_sided(n_pos, n_pos + n_neg), "degenerate": False}


def mcnemar_exact_pvalue(b, c):
    """Exact two-sided McNemar test on the discordant pair counts b and c."""
    if b < 0 or c < 0:
        raise ValueError("counts must be non-negative")
    if b + c == 0:
        return {"b": b, "c": c, "pvalue": 1.0, "degenerate": True}
    return {"b": b, "c": c, "pvalue": _binomial_two_sided(b, b + c), "degenerate": False}


def fisher_exact_pvalue(a, b, c, d):
    """Two-sided Fisher exact test of the table [[a, b], [c, d]].

    Sums the hypergeometric probabilities of all tables with the same margins
    that are no more likely than the observed one. Probabilities share the
    denominator C(n, a + c), so the comparison uses exact integers.
    """
    if min(a, b, c, d) < 0:
        raise ValueError("counts must be non-negative")
    row1, row2, col1 = a + b, c + d, a + c
    weight = {x: comb(row1, x) * comb(row2, col1 - x)
              for x in range(max(0, col1 - row2), min(row1, col1) + 1)}
    observed = weight[a]
    return min(1.0, sum(w for w in weight.values() if w <= observed) / comb(row1 + row2, col1))


def _cell_values(runs, timeout, metric):
    if metric == "par2":
        return par2_times(runs, timeout)
    if metric == "capped":
        return capped_times(runs, timeout)
    raise ValueError(f"unknown metric {metric!r}")


def factorial_seed_contrasts(runs_by_seed, configs, timeout, *, metric="par2"):
    """Per-seed contrast vectors Z_s^(k) of a 2^3 batch (P1 §2.4.1).

    ``runs_by_seed`` maps each seed to a mapping from cell label to run.
    ``configs`` maps the eight ABC masks to those cell labels (a sequence of
    the eight masks means the labels are the masks). Returns the seven
    factorial effects, keyed and weighted as summarize_experiment.factorial_effects
    (divisors 4 / 2 / 1), and the two M2 reversal difference-in-differences:

    - "rev-B":  [y(B+C) − y(B)] − [y(C) − y(none)]
    - "rev-AB": [y(A+B+C) − y(A+B)] − [y(C) − y(none)]

    Lists follow the iteration order of runs_by_seed. ``metric`` is "par2" or
    "capped".
    """
    labels = dict(configs) if isinstance(configs, Mapping) else {mask: mask for mask in configs}
    if sorted(labels) != list(CONFIGS):
        raise ValueError("configs must name all eight ABC masks")
    values = {}
    for seed, cells in runs_by_seed.items():
        missing = [mask for mask in CONFIGS if labels[mask] not in cells]
        if missing:
            raise ValueError(f"seed {seed} lacks configurations {missing}")
        row = _cell_values([cells[labels[mask]] for mask in CONFIGS], timeout, metric)
        values[seed] = dict(zip(CONFIGS, row))
    contrasts = {}
    for size in range(1, 4):
        for factors in combinations(range(3), size):
            weights = {mask: (-1) ** sum(mask[index] == "0" for index in factors) for mask in CONFIGS}
            divisor = 2 ** (3 - size)
            name = " × ".join("ABC"[index] for index in factors)
            contrasts[name] = [sum(weights[m] * y[m] for m in CONFIGS) / divisor for y in values.values()]
    contrasts["rev-B"] = [(y["011"] - y["010"]) - (y["001"] - y["000"]) for y in values.values()]
    contrasts["rev-AB"] = [(y["111"] - y["110"]) - (y["001"] - y["000"]) for y in values.values()]
    return contrasts


def _resampled_means(rng, values, resamples):
    n = len(values)
    return [fsum(values[i] for i in rng.choices(range(n), k=n)) / n for _ in range(resamples)]


def independent_two_sample_diff_ci(sample_a, sample_b, *, seed=DEFAULT_SEED, resamples=10000, label=""):
    """mean(a) − mean(b) with a 95 % interval from independent resampling of each sample.

    The samples are sorted first, so the result does not depend on seed order;
    runs are never paired across samples.
    """
    if not sample_a or not sample_b:
        raise ValueError("samples must not be empty")
    a, b = sorted(sample_a), sorted(sample_b)
    diff = _mean(a) - _mean(b)
    rng = _rng(seed, label)
    means_a = _resampled_means(rng, a, resamples)
    means_b = _resampled_means(rng, b, resamples)
    return {"diff": diff, "ci95": _ci95([x - y for x, y in zip(means_a, means_b)]), "degenerate": False}


def _pairs(num, den):
    if len(num) != len(den) or not num:
        raise ValueError("numerator and denominator must be non-empty and of equal length")
    return sorted(zip(num, den))


def _resampled_ratios(rng, pairs, resamples):
    n = len(pairs)
    ratios = []
    for _ in range(resamples):
        picks = rng.choices(range(n), k=n)
        den = fsum(pairs[i][1] for i in picks)
        ratios.append(None if den == 0 else fsum(pairs[i][0] for i in picks) / den)
    return ratios


def independent_ratio_diff_ci(num_a, den_a, num_b, den_b, *, seed=DEFAULT_SEED, resamples=10000, label=""):
    """Difference of two scale-free ratios, mean(num_a)/mean(den_a) − mean(num_b)/mean(den_b).

    Within each sample the (num_s, den_s) pairs are resampled jointly; the two
    samples are resampled independently. Resamples with a zero denominator are
    skipped. Degenerate when either observed denominator mean is 0.
    """
    pairs_a, pairs_b = _pairs(num_a, den_a), _pairs(num_b, den_b)
    mean_den_a = _mean([d for _, d in pairs_a])
    mean_den_b = _mean([d for _, d in pairs_b])
    ratio_a = None if mean_den_a == 0 else _mean([x for x, _ in pairs_a]) / mean_den_a
    ratio_b = None if mean_den_b == 0 else _mean([x for x, _ in pairs_b]) / mean_den_b
    if ratio_a is None or ratio_b is None:
        return {"ratio_a": ratio_a, "ratio_b": ratio_b, "diff": None, "ci95": None, "degenerate": True}
    rng = _rng(seed, label)
    draws_a = _resampled_ratios(rng, pairs_a, resamples)
    draws_b = _resampled_ratios(rng, pairs_b, resamples)
    samples = [x - y for x, y in zip(draws_a, draws_b) if x is not None and y is not None]
    if len(samples) < 2:
        return {"ratio_a": ratio_a, "ratio_b": ratio_b, "diff": ratio_a - ratio_b, "ci95": None, "degenerate": True}
    return {"ratio_a": ratio_a, "ratio_b": ratio_b, "diff": ratio_a - ratio_b,
            "ci95": _ci95(samples), "degenerate": False}


def _welch_t(a, b):
    mean_a, mean_b = _mean(a), _mean(b)
    scale = sqrt(_sample_variance(a, mean_a) / len(a) + _sample_variance(b, mean_b) / len(b))
    diff = mean_a - mean_b
    if scale == 0:
        return diff, (0.0 if diff == 0 else inf)
    return diff, diff / scale


def studentized_permutation_pvalue(sample_a, sample_b, *, seed=DEFAULT_SEED, permutations=100000, label=""):
    """Two-sided permutation test of equal means with the Welch t statistic.

    Group labels are permuted over the pooled, sorted values, so the result
    does not depend on seed order. When the observed Welch denominator is 0
    the result is degenerate with pvalue=1.0. As in
    paired_studentized_bootstrap_pvalue, zero spread alone makes a sample
    degenerate: that includes two constant samples at *different* values (for
    example every run of one arm timing out at the same PAR2 and every run of
    the other succeeding at one identical time), which report pvalue=1.0 and
    degenerate=True although their means differ. A studentized statistic has no
    scale there, so the difference is read from the point estimate and the CI,
    and classify_effect's degenerate flag keeps it out of the confirmatory
    claims.
    """
    if len(sample_a) < 2 or len(sample_b) < 2:
        raise ValueError("each sample needs at least two values")
    a, b = sorted(sample_a), sorted(sample_b)
    diff = _mean(a) - _mean(b)
    if _sample_variance(a) + _sample_variance(b) == 0:
        return {"diff": diff, "t_obs": None, "pvalue": 1.0, "degenerate": True}
    _, t_obs = _welch_t(a, b)
    pooled, size = a + b, len(a)
    rng = _rng(seed, label)
    hits = 0
    for _ in range(permutations):
        rng.shuffle(pooled)
        _, t = _welch_t(pooled[:size], pooled[size:])
        hits += abs(t) >= abs(t_obs) - FLOAT_TOL
    return {"diff": diff, "t_obs": t_obs, "pvalue": (1 + hits) / (1 + permutations), "degenerate": False}


def holm_adjust(pvalues):
    """Holm–Bonferroni adjusted p-values in the input order, capped at 1.0."""
    m = len(pvalues)
    if m == 0:
        raise ValueError("pvalues must not be empty")
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[index]))
        adjusted[index] = running
    return adjusted


def classify_effect(*, delta, rel_delta, rel_ci95, p_adj_primary, p_adj_sensitivity,
                    degenerate=False, alpha=0.05, rel_threshold=0.10):
    """Shared effect label and robustness flag (FOLLOWUP_V2_PLAN.md §3.4.3).

    Labels: "−" / "+" (significant, |relative change| at least the threshold),
    "0a" (significant, point estimate and 95 % relative CI within the
    threshold), "0a*" (significant, small point estimate but CI crosses the
    threshold), "0b" (not significant, CI within the threshold) and "0c" (not
    significant, CI crosses the threshold). Without a relative estimate or
    interval the practical size cannot be established, so the label is "0c".
    No label ever states that an effect is absent or two configurations are
    equivalent.

    Robustness: "degenerate" when a test degenerated; "robust" when both
    adjusted p-values are below alpha in the same direction; "divergent" when
    only one is; otherwise "consistent_null".
    """
    significant = p_adj_primary < alpha
    if rel_delta is None or rel_ci95 is None:
        label = "0c"
    else:
        within = max(abs(rel_ci95[0]), abs(rel_ci95[1])) < rel_threshold
        if significant and rel_delta <= -rel_threshold:
            label = MINUS
        elif significant and rel_delta >= rel_threshold:
            label = "+"
        elif significant:
            label = "0a" if within else "0a*"
        else:
            label = "0b" if within else "0c"
    sensitive = p_adj_sensitivity < alpha
    if degenerate:
        robustness = "degenerate"
    elif significant and sensitive:
        # Both tests here see the same differences, so the direction of delta
        # is shared; a zero delta cannot be a consistent significant direction.
        robustness = "robust" if delta != 0 else "divergent"
    elif significant or sensitive:
        robustness = "divergent"
    else:
        robustness = "consistent_null"
    return {"label": label, "robustness": robustness}
