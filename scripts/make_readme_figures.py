"""Generate publication-style figures for README.md from archived CSV data.

Reads the published batches under ``docs/experiments/``, writes clean SVGs to a
temporary directory, and rasterizes them to 2x retina PNGs under ``docs/images/``
using headless Chrome via the Playwright installation in ``dashboard/``.

Run from the repository root:
    python3 -m scripts.make_readme_figures
"""

from __future__ import annotations

import csv
import html
import json
import math
import random
import statistics
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "docs" / "experiments"
OUT_DIR = ROOT / "docs" / "images"

FONT = "-apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
INK = "#18181b"
MUTED = "#52525b"
SUBTLE = "#71717a"
GRID = "#e4e4e7"
AXIS = "#a1a1aa"
BLUE = "#2563eb"
BLUE_LIGHT = "#93c5fd"
RED = "#dc2626"
RED_SOFT = "#ef4444"
BAR_NEUTRAL = "#52525b"
BAR_DARK = "#27272a"

TIMEOUT = 300.0


def load_runs(csv_path: Path, key_col: str) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    with csv_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            k = row[key_col]
            grouped.setdefault(k, []).append(row)
    return grouped


def par2_value(row: dict, timeout: float = TIMEOUT) -> float:
    if row["status"] == "SAT" and row.get("verified", "yes") == "yes":
        t = float(row["solver_seconds"])
        if t <= timeout:
            return t
    return 2.0 * timeout


def par2_by_seed(rows: list[dict]) -> dict[int, float]:
    return {int(r["seed"]): par2_value(r) for r in rows}


def quantiles(vals: list[float]) -> tuple[float, float, float]:
    s = sorted(vals)
    n = len(s)

    def q(p: float) -> float:
        idx = (n - 1) * p
        lo = math.floor(idx)
        hi = math.ceil(idx)
        return s[lo] + (s[hi] - s[lo]) * (idx - lo)

    return q(0.25), q(0.50), q(0.75)


def bootstrap_rel_ci(
    before_by_seed: dict[int, float],
    after_by_seed: dict[int, float],
    resamples: int = 5000,
    seed: int = 256,
) -> tuple[float, float, float]:
    seeds = sorted(before_by_seed.keys())
    b = [before_by_seed[s] for s in seeds]
    a = [after_by_seed[s] for s in seeds]
    n = len(seeds)
    point = (sum(a) / n - sum(b) / n) / (sum(b) / n) * 100.0
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(resamples):
        sb = 0.0
        sa = 0.0
        for _ in range(n):
            i = rng.randrange(n)
            sb += b[i]
            sa += a[i]
        draws.append((sa - sb) / sb * 100.0)
    draws.sort()
    lo = draws[int(0.025 * (resamples - 1))]
    hi = draws[int(0.975 * (resamples - 1))]
    return point, lo, hi


def bootstrap_mean_ci(
    vals: list[float], resamples: int = 5000, seed: int = 256
) -> tuple[float, float, float]:
    n = len(vals)
    mean = sum(vals) / n
    rng = random.Random(seed)
    draws = []
    for _ in range(resamples):
        s = sum(vals[rng.randrange(n)] for _ in range(n))
        draws.append(s / n)
    draws.sort()
    return mean, draws[int(0.025 * (resamples - 1))], draws[int(0.975 * (resamples - 1))]


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def svg_wrap(w: int, h: int, body: list[str]) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
            f'  <rect width="{w}" height="{h}" fill="#ffffff"/>',
            f'  <g font-family="{FONT}">',
            *body,
            "  </g>",
            "</svg>",
        ]
    )


def make_formal_par2() -> str:
    """Figure 1: Formal 2x2x2 experiment (Kissat 4.0.4, seeds 101-200)."""
    formal = load_runs(EXP / "formal/runs.csv", "config")
    W, H = 1040, 410
    els: list[str] = []

    # Left panel: all 8 configurations
    lx0, lx1 = 128, 490
    lw = lx1 - lx0
    els.append(
        f'    <text x="{lx0}" y="30" font-size="15" font-weight="600" fill="{INK}">All 8 configurations — Mean PAR2 (s)</text>'
    )

    def lx(val: float) -> float:
        return lx0 + (val / 600.0) * lw

    # Gridlines & axis ticks for left panel
    top_y = 54
    bot_y = 336
    for tick in [0, 150, 300, 450, 600]:
        x = lx(tick)
        if tick == 300:
            els.append(
                f'    <line x1="{x:.1f}" y1="{top_y}" x2="{x:.1f}" y2="{bot_y}" stroke="{AXIS}" stroke-width="1" stroke-dasharray="3,3"/>'
            )
            els.append(
                f'    <text x="{x:.1f}" y="{top_y - 6}" text-anchor="middle" font-size="10.5" fill="{SUBTLE}">300 s timeout</text>'
            )
        else:
            els.append(
                f'    <line x1="{x:.1f}" y1="{top_y}" x2="{x:.1f}" y2="{bot_y}" stroke="{GRID if tick > 0 else AXIS}" stroke-width="1"/>'
            )
        els.append(
            f'    <text x="{x:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick}</text>'
        )

    rows_left = [
        ("000", "none", False, False),
        ("001", "C", False, True),
        ("100", "A", False, False),
        ("101", "A+C", False, False),
        ("010", "B", True, False),
        ("110", "A+B", True, False),
        ("011", "B+C", True, False),
        ("111", "A+B+C", True, False),
    ]

    # Row Y positions with a clean gap between Without B and With B
    ys_left = [72, 104, 136, 168, 224, 256, 288, 320]
    els.append(
        f'    <line x1="20" y1="196" x2="{lx1}" y2="196" stroke="{GRID}" stroke-width="1"/>'
    )
    els.append(
        f'    <text x="20" y="210" font-size="10.5" font-weight="600" letter-spacing="0.4" fill="{SUBTLE}">WITH GROUP B</text>'
    )
    els.append(
        f'    <text x="20" y="54" font-size="10.5" font-weight="600" letter-spacing="0.4" fill="{SUBTLE}">WITHOUT B</text>'
    )

    for (cfg, name, has_b, is_to), y in zip(rows_left, ys_left):
        vals = [par2_value(r) for r in formal[cfg]]
        mean = sum(vals) / len(vals)
        succ = sum(1 for r in formal[cfg] if r["status"] == "SAT")
        bw = max(2.2, lx(mean) - lx0)
        if is_to:
            fill = RED
        elif has_b and cfg.endswith("1"):
            fill = BLUE
        elif has_b:
            fill = BAR_DARK
        else:
            fill = BAR_NEUTRAL

        # Left label
        els.append(
            f'    <text x="{lx0 - 10}" y="{y + 4}" text-anchor="end" font-size="12.5" fill="{INK}">'
            f'<tspan font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-weight="600">{cfg}</tspan>'
            f'<tspan fill="{MUTED}"> · {esc(name)}</tspan></text>'
        )
        # Bar
        els.append(
            f'    <rect x="{lx0}" y="{y - 9}" width="{bw:.1f}" height="18" rx="2" fill="{fill}"/>'
        )
        # Value label
        if is_to:
            els.append(
                f'    <text x="{lx1 - 8}" y="{y + 4}" text-anchor="end" font-size="11.5" font-weight="600" fill="#ffffff">600.0 s · 0/100 solved</text>'
            )
        else:
            extra = f" · {succ}%" if succ < 100 else ""
            val_str = f"{mean:.2f} s" if mean < 10 else f"{mean:.1f} s{extra}"
            els.append(
                f'    <text x="{lx0 + bw + 7:.1f}" y="{y + 4}" font-size="11.5" font-weight="{600 if fill == BLUE else 400}" fill="{BLUE if fill == BLUE else MUTED}">{esc(val_str)}</text>'
            )

    # Right panel: Zoom on configurations with B (0..12 s)
    rx0, rx1 = 625, 922
    rw = rx1 - rx0
    rmax = 12.0
    els.append(
        f'    <text x="{rx0}" y="30" font-size="15" font-weight="600" fill="{INK}">Zoom on Group B (100 seeds each)</text>'
    )

    def rx(val: float) -> float:
        return rx0 + (min(val, rmax) / rmax) * rw

    r_top, r_bot = 54, 336
    for tick in [0, 2, 4, 6, 8, 10, 12]:
        x = rx(tick)
        els.append(
            f'    <line x1="{x:.1f}" y1="{r_top}" x2="{x:.1f}" y2="{r_bot}" stroke="{GRID if tick > 0 else AXIS}" stroke-width="1"/>'
        )
        els.append(
            f'    <text x="{x:.1f}" y="{r_bot + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick} s</text>'
        )

    els.append(
        f'    <text x="{rx1 + 14}" y="{r_top - 4}" font-size="11" font-weight="600" fill="{SUBTLE}">Mean PAR2</text>'
    )

    zoom_rows = [
        ("010", "B", BAR_DARK, ""),
        ("110", "A+B", RED, "+32% vs B"),
        ("011", "B+C", BLUE, "−43% vs B"),
        ("111", "A+B+C", BLUE, "−52% vs A+B"),
    ]
    ys_right = [92, 162, 232, 302]
    rng = random.Random(42)

    for (cfg, name, color, note), y in zip(zoom_rows, ys_right):
        vals = [par2_value(r) for r in formal[cfg]]
        mean = sum(vals) / len(vals)
        q25, q50, q75 = quantiles(vals)

        # Horizontal faint guide
        els.append(
            f'    <line x1="{rx0}" y1="{y}" x2="{rx1}" y2="{y}" stroke="#f4f4f5" stroke-width="1"/>'
        )
        # Left label
        els.append(
            f'    <text x="{rx0 - 12}" y="{y + 4}" text-anchor="end" font-size="12.5" fill="{INK}">'
            f'<tspan font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-weight="600">{cfg}</tspan>'
            f'<tspan fill="{MUTED}"> · {esc(name)}</tspan></text>'
        )
        # Jittered seed dots
        for v in vals:
            jy = y + rng.uniform(-12.0, 12.0)
            els.append(
                f'    <circle cx="{rx(v):.1f}" cy="{jy:.1f}" r="2.2" fill="{color}" fill-opacity="0.22"/>'
            )
        # IQR thick line
        els.append(
            f'    <line x1="{rx(q25):.1f}" y1="{y}" x2="{rx(q75):.1f}" y2="{y}" stroke="{color}" stroke-width="3.2" stroke-linecap="round"/>'
        )
        # Mean dot with white ring
        els.append(
            f'    <circle cx="{rx(mean):.1f}" cy="{y}" r="5.5" fill="{color}" stroke="#ffffff" stroke-width="1.6"/>'
        )
        # Right column annotation
        els.append(
            f'    <text x="{rx1 + 14}" y="{y + 1}" font-size="12.5" font-weight="600" fill="{color if color != BAR_DARK else INK}">{mean:.2f} s</text>'
        )
        if note:
            els.append(
                f'    <text x="{rx1 + 14}" y="{y + 16}" font-size="11" fill="{color if color != BAR_DARK else MUTED}">{esc(note)}</text>'
            )

    # Legend / footnote
    els.append(
        f'    <text x="20" y="388" font-size="11.5" fill="{SUBTLE}">Formal batch (Kissat 4.0.4, 100 paired seeds 101–200, 300 s timeout). Right panel: individual seed times, IQR bar, and mean PAR2 (dot).</text>'
    )
    return svg_wrap(W, H, els)


def make_ablation_redundant() -> str:
    """Figure 2: Pre-specified ablation-bc (seeds 301-400, Kissat 4.0.4)."""
    abl = load_runs(EXP / "followups-v2/ablation-bc/runs.csv", "variant")
    W, H = 980, 385
    els: list[str] = []

    x0, x1 = 235, 695
    pw = x1 - x0
    xmax = 8.0

    def px(val: float) -> float:
        return x0 + (min(val, xmax) / xmax) * pw

    els.append(
        f'    <text x="20" y="30" font-size="15" font-weight="600" fill="{INK}">Ablation on Group B — Four redundant unit clauses outperform the full Group C</text>'
    )
    els.append(
        f'    <text x="{x0}" y="52" font-size="11" font-weight="600" fill="{SUBTLE}">Solving time across 100 seeds (s)</text>'
    )
    els.append(
        f'    <text x="{x1 + 20}" y="52" font-size="11" font-weight="600" fill="{SUBTLE}">Mean PAR2 (vs B)</text>'
    )
    els.append(
        f'    <text x="{x1 + 178}" y="52" font-size="11" font-weight="600" fill="{SUBTLE}">ΔW4,5,7 locked</text>'
    )

    top_y, bot_y = 66, 326
    for tick in [0, 2, 4, 6, 8]:
        x = px(tick)
        els.append(
            f'    <line x1="{x:.1f}" y1="{top_y}" x2="{x:.1f}" y2="{bot_y}" stroke="{GRID if tick > 0 else AXIS}" stroke-width="1"/>'
        )
        els.append(
            f'    <text x="{x:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick} s</text>'
        )

    b_mean = sum(par2_value(r) for r in abl["B"]) / len(abl["B"])
    # Dashed vertical reference at B baseline mean
    els.append(
        f'    <line x1="{px(b_mean):.1f}" y1="{top_y}" x2="{px(b_mean):.1f}" y2="{bot_y}" stroke="{AXIS}" stroke-width="1" stroke-dasharray="3,3"/>'
    )

    items = [
        ("B", "B", "baseline (0 C atoms)", BAR_DARK, "0%"),
        (
            "B+Cs4+Cs5+Cs6+Cs7+Cs8",
            "B + C \\ {Cs9, Cs10}",
            "30 of 32 C atoms",
            "#71717a",
            "100%",
        ),
        ("B+Cs9", "B + Cs9", "1 atom · 2 redundant units", "#3f3f46", "0%"),
        ("B+Cs10", "B + Cs10", "1 atom · 2 redundant units", "#3f3f46", "0%"),
        ("B+C", "B + C", "all 32 C atoms", "#1d4ed8", "100%"),
        (
            "B+Cs9+Cs10",
            "B + Cs9 + Cs10",
            "2 atoms · 4 redundant units",
            BLUE,
            "0%",
        ),
    ]

    ys = [88, 132, 176, 220, 264, 308]
    rng = random.Random(7)
    clipped_count = 0

    for (key, label, sub, color, locked), y in zip(items, ys):
        vals = [par2_value(r) for r in abl[key]]
        clipped_count += sum(1 for v in vals if v > xmax)
        mean, lo, hi = bootstrap_mean_ci(vals)
        q25, q50, q75 = quantiles(vals)
        rel = (mean - b_mean) / b_mean * 100.0
        is_hero = key == "B+Cs9+Cs10"

        if is_hero:
            els.append(
                f'    <rect x="14" y="{y - 20}" width="{W - 28}" height="40" rx="4" fill="#eff6ff"/>'
            )

        # Left label
        els.append(
            f'    <text x="{x0 - 14}" y="{y - 1}" text-anchor="end" font-size="12.5" font-weight="{700 if is_hero else 600}" fill="{BLUE if is_hero else INK}">{esc(label)}</text>'
        )
        els.append(
            f'    <text x="{x0 - 14}" y="{y + 13}" text-anchor="end" font-size="10.5" fill="{SUBTLE}">{esc(sub)}</text>'
        )

        # Jittered dots (clip visually at xmax with small indicator if >8s)
        for v in vals:
            if v <= xmax:
                jy = y + rng.uniform(-9.0, 9.0)
                els.append(
                    f'    <circle cx="{px(v):.1f}" cy="{jy:.1f}" r="2.0" fill="{color}" fill-opacity="0.20"/>'
                )

        # IQR line
        els.append(
            f'    <line x1="{px(q25):.1f}" y1="{y}" x2="{px(q75):.1f}" y2="{y}" stroke="{color}" stroke-width="3.0" stroke-linecap="round"/>'
        )
        # Mean dot
        els.append(
            f'    <circle cx="{px(mean):.1f}" cy="{y}" r="{6.0 if is_hero else 5.0}" fill="{color}" stroke="#ffffff" stroke-width="1.6"/>'
        )

        # Mean + delta text
        if key == "B":
            stat_txt = f"{mean:.2f} s"
            delta_txt = "baseline"
        else:
            sign = "+" if rel >= 0 else "−"
            stat_txt = f"{mean:.2f} s"
            delta_txt = f"({sign}{abs(rel):.1f}%)"
        els.append(
            f'    <text x="{x1 + 20}" y="{y + 4}" font-size="12.5" font-weight="{700 if is_hero else 600}" fill="{BLUE if is_hero else INK}">{esc(stat_txt)} '
            f'<tspan font-weight="{600 if is_hero else 400}" fill="{BLUE if is_hero else MUTED}">{esc(delta_txt)}</tspan></text>'
        )

        # Locked column
        lock_color = INK if locked == "100%" else SUBTLE
        els.append(
            f'    <text x="{x1 + 178}" y="{y + 4}" font-size="12" font-weight="{600 if locked == "100%" else 400}" fill="{lock_color}">{locked}</text>'
        )

    clip_note = (
        f" {clipped_count} seeds above {int(xmax)} s omitted from strip."
        if clipped_count
        else ""
    )
    els.append(
        f'    <text x="20" y="366" font-size="11.5" fill="{SUBTLE}">Pre-specified ablation-bc (Kissat 4.0.4, fresh seeds 301–400, 100/100 solved in every variant). Bars show IQR; dots show mean PAR2.{clip_note}</text>'
    )
    return svg_wrap(W, H, els)


def make_random_controls() -> str:
    """Figure 3: True Group C vs. 5 matched random controls (c-random, seeds 201-300)."""
    cr = load_runs(EXP / "followups/c-random/runs.csv", "variant")
    W, H = 1040, 362
    els: list[str] = []

    panels = [
        ("A", "Background: A", 93.611),
        ("B", "Background: B", 3.928),
        ("A+B", "Background: A+B", 4.802),
    ]
    row_specs = [
        ("C", "C (Table 2)", True),
        ("R0", "R0", False),
        ("R1", "R1", False),
        ("R2", "R2", False),
        ("R3", "R3", False),
        ("R4", "R4", False),
    ]

    p_starts = [108, 424, 740]
    p_width = 276
    xmin, xmax = -88.0, 96.0

    def xmap(x0: float, val: float) -> float:
        return x0 + (val - xmin) / (xmax - xmin) * p_width

    top_y, bot_y = 62, 286
    ys = [84, 120, 156, 192, 228, 264]

    for pi, ((bg, title, base_mean), x0) in enumerate(zip(panels, p_starts)):
        els.append(
            f'    <text x="{x0}" y="28" font-size="14.5" font-weight="600" fill="{INK}">{esc(title)}</text>'
        )
        els.append(
            f'    <text x="{x0}" y="46" font-size="11.5" fill="{SUBTLE}">Baseline mean PAR2: {base_mean:.2f} s</text>'
        )

        # Grid & zero line
        for tick in [-50, 0, 50]:
            tx = xmap(x0, tick)
            is_zero = tick == 0
            els.append(
                f'    <line x1="{tx:.1f}" y1="{top_y}" x2="{tx:.1f}" y2="{bot_y}" stroke="{AXIS if is_zero else GRID}" stroke-width="{1.3 if is_zero else 1.0}"/>'
            )
            lbl = "0%" if tick == 0 else (f"+{tick}%" if tick > 0 else f"−{abs(tick)}%")
            els.append(
                f'    <text x="{tx:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11" fill="{MUTED}">{lbl}</text>'
            )

        b_map = par2_by_seed(cr[bg])
        zx = xmap(x0, 0.0)

        for (suffix, rlabel, is_true_c), y in zip(row_specs, ys):
            if pi == 0:
                els.append(
                    f'    <text x="{x0 - 12}" y="{y + 4}" text-anchor="end" font-size="12.5" font-weight="{700 if is_true_c else 400}" fill="{BLUE if is_true_c else INK}">{esc(rlabel)}</text>'
                )

            a_map = par2_by_seed(cr[f"{bg}+{suffix}"])
            pt, lo, hi = bootstrap_rel_ci(b_map, a_map)
            cx = xmap(x0, pt)
            xlo = xmap(x0, lo)
            xhi = xmap(x0, hi)
            color = BLUE if is_true_c else RED_SOFT

            # Subtle highlight band for C
            if is_true_c:
                els.append(
                    f'    <rect x="{x0}" y="{y - 14}" width="{p_width}" height="28" rx="3" fill="#eff6ff"/>'
                )

            # Lollipop stem from 0 to point
            els.append(
                f'    <line x1="{zx:.1f}" y1="{y}" x2="{cx:.1f}" y2="{y}" stroke="{color}" stroke-width="2.4" stroke-opacity="0.75"/>'
            )
            # 95% CI whisker
            els.append(
                f'    <line x1="{xlo:.1f}" y1="{y}" x2="{xhi:.1f}" y2="{y}" stroke="{color}" stroke-width="1.3"/>'
            )
            els.append(
                f'    <line x1="{xlo:.1f}" y1="{y - 3.5}" x2="{xlo:.1f}" y2="{y + 3.5}" stroke="{color}" stroke-width="1.3"/>'
            )
            els.append(
                f'    <line x1="{xhi:.1f}" y1="{y - 3.5}" x2="{xhi:.1f}" y2="{y + 3.5}" stroke="{color}" stroke-width="1.3"/>'
            )
            # Point dot
            els.append(
                f'    <circle cx="{cx:.1f}" cy="{y}" r="{5.0 if is_true_c else 4.2}" fill="{color}" stroke="#ffffff" stroke-width="1.3"/>'
            )
            # Direct label
            if is_true_c:
                lbl = f"−{abs(pt):.0f}%"
                els.append(
                    f'    <text x="{max(x0 + 4, xlo - 6):.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" font-weight="600" fill="{BLUE}">{lbl}</text>'
                )
            else:
                lbl = f"+{pt:.0f}%"
                els.append(
                    f'    <text x="{xhi + 6:.1f}" y="{y + 4}" text-anchor="start" font-size="11" fill="{MUTED}">{lbl}</text>'
                )

    els.append(
        f'    <text x="{W / 2:.0f}" y="328" text-anchor="middle" font-size="12" fill="{MUTED}">Relative change in mean PAR2 vs. background baseline (left = faster, right = slower)</text>'
    )
    els.append(
        f'    <text x="20" y="350" font-size="11" fill="{SUBTLE}">c-random (Kissat 4.0.4, seeds 201–300, 95% paired bootstrap relative CI). Under no background (none), C and R0–R4 all timed out (0/100 solved, 600 s PAR2).</text>'
    )
    return svg_wrap(W, H, els)


def make_cross_solver() -> str:
    """Figure 4: Kissat 4.0.4 vs CaDiCaL 2.2.1 across all 9 variants (seeds 101-200)."""
    k_formal = load_runs(EXP / "formal/runs.csv", "config")
    k_bridge = load_runs(EXP / "followups-v2/kissat-bridge-101-200/runs.csv", "variant")
    cadical = load_runs(EXP / "followups-v2/cadical-formal/runs.csv", "variant")

    W, H = 1040, 395
    els: list[str] = []

    # Top title + legend
    els.append(
        f'    <text x="20" y="28" font-size="15" font-weight="600" fill="{INK}">Cross-solver replication — Kissat 4.0.4 vs. CaDiCaL 2.2.1 (seeds 101–200)</text>'
    )
    # Legend on top right
    leg_x = 740
    els.append(
        f'    <circle cx="{leg_x}" cy="23" r="5" fill="{INK}"/>'
    )
    els.append(
        f'    <text x="{leg_x + 11}" y="27" font-size="12.5" font-weight="500" fill="{INK}">Kissat 4.0.4</text>'
    )
    els.append(
        f'    <rect x="{leg_x + 118}" y="18" width="10" height="10" rx="1.5" fill="{BLUE}"/>'
    )
    els.append(
        f'    <text x="{leg_x + 134}" y="27" font-size="12.5" font-weight="500" fill="{BLUE}">CaDiCaL 2.2.1</text>'
    )

    def mean_par2(rows: list[dict]) -> float:
        return sum(par2_value(r) for r in rows) / len(rows)

    # Left panel: Without B (0..600 s)
    lx0, lx1 = 115, 470
    lw = lx1 - lx0
    els.append(
        f'    <text x="{lx0}" y="58" font-size="13" font-weight="600" fill="{MUTED}">Without Group B — Mean PAR2 (s)</text>'
    )

    def lx(val: float) -> float:
        return lx0 + (val / 600.0) * lw

    top_y, bot_y = 74, 326
    for tick in [0, 150, 300, 450, 600]:
        x = lx(tick)
        els.append(
            f'    <line x1="{x:.1f}" y1="{top_y}" x2="{x:.1f}" y2="{bot_y}" stroke="{GRID if tick > 0 else AXIS}" stroke-width="1"/>'
        )
        els.append(
            f'    <text x="{x:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick}</text>'
        )

    left_rows = [
        ("none (000)", mean_par2(k_formal["000"]), mean_par2(cadical["none"])),
        ("C (001)", mean_par2(k_formal["001"]), mean_par2(cadical["C"])),
        ("A (100)", mean_par2(k_formal["100"]), mean_par2(cadical["A"])),
        ("A+C (101)", mean_par2(k_formal["101"]), mean_par2(cadical["A+C"])),
    ]
    ys_l = [108, 170, 232, 294]

    for (label, kv, cv), y in zip(left_rows, ys_l):
        els.append(
            f'    <text x="{lx0 - 12}" y="{y + 4}" text-anchor="end" font-size="12.5" font-weight="500" fill="{INK}">{esc(label)}</text>'
        )
        xk, xc = lx(kv), lx(cv)
        els.append(
            f'    <line x1="{xk:.1f}" y1="{y}" x2="{xc:.1f}" y2="{y}" stroke="#a1a1aa" stroke-width="2.2"/>'
        )
        if abs(kv - cv) < 0.5:
            # Both 600 s
            els.append(
                f'    <rect x="{xc - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5" fill="{BLUE}" stroke="#ffffff" stroke-width="1.2"/>'
            )
            els.append(
                f'    <circle cx="{xk:.1f}" cy="{y}" r="4.5" fill="{INK}" stroke="#ffffff" stroke-width="1.2"/>'
            )
            els.append(
                f'    <text x="{xk - 12:.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" font-weight="600" fill="{RED}">Both 600 s (0/100)</text>'
            )
        else:
            els.append(
                f'    <rect x="{xc - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5" fill="{BLUE}" stroke="#ffffff" stroke-width="1.3"/>'
            )
            els.append(
                f'    <circle cx="{xk:.1f}" cy="{y}" r="5.2" fill="{INK}" stroke="#ffffff" stroke-width="1.3"/>'
            )
            if kv < cv:
                if xk - lx0 < 56:
                    els.append(
                        f'    <text x="{xk:.1f}" y="{y - 11}" text-anchor="middle" font-size="11.5" fill="{INK}">{kv:.1f} s</text>'
                    )
                else:
                    els.append(
                        f'    <text x="{xk - 9:.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" fill="{INK}">{kv:.1f} s</text>'
                    )
                els.append(
                    f'    <text x="{xc + 9:.1f}" y="{y + 4}" text-anchor="start" font-size="11.5" fill="{BLUE}">{cv:.1f} s</text>'
                )
            else:
                if xc - lx0 < 56:
                    els.append(
                        f'    <text x="{max(lx0 + 22, xc):.1f}" y="{y - 11}" text-anchor="middle" font-size="11.5" fill="{BLUE}">{cv:.1f} s</text>'
                    )
                else:
                    els.append(
                        f'    <text x="{xc - 9:.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" fill="{BLUE}">{cv:.1f} s</text>'
                    )
                els.append(
                    f'    <text x="{xk + 9:.1f}" y="{y + 4}" text-anchor="start" font-size="11.5" fill="{INK}">{kv:.1f} s</text>'
                )

    # Right panel: With B (0..10 s)
    rx0, rx1 = 625, 995
    rw = rx1 - rx0
    els.append(
        f'    <text x="{rx0}" y="58" font-size="13" font-weight="600" fill="{MUTED}">With Group B — Mean PAR2 (s)</text>'
    )

    def rx(val: float) -> float:
        return rx0 + (val / 10.0) * rw

    for tick in [0, 2, 4, 6, 8, 10]:
        x = rx(tick)
        els.append(
            f'    <line x1="{x:.1f}" y1="{top_y}" x2="{x:.1f}" y2="{bot_y}" stroke="{GRID if tick > 0 else AXIS}" stroke-width="1"/>'
        )
        els.append(
            f'    <text x="{x:.1f}" y="{bot_y + 18}" text-anchor="middle" font-size="11.5" fill="{MUTED}">{tick} s</text>'
        )

    right_rows = [
        ("B (010)", mean_par2(k_formal["010"]), mean_par2(cadical["B"]), False),
        ("A+B (110)", mean_par2(k_formal["110"]), mean_par2(cadical["A+B"]), False),
        ("B+C (011)*", mean_par2(k_formal["011"]), mean_par2(cadical["B+C"]), False),
        ("A+B+C (111)", mean_par2(k_formal["111"]), mean_par2(cadical["A+B+C"]), False),
        (
            "B+Cs9+Cs10*",
            mean_par2(k_bridge["B+Cs9+Cs10"]),
            mean_par2(cadical["B+Cs9+Cs10"]),
            True,
        ),
    ]
    ys_r = [98, 148, 198, 248, 298]

    for (label, kv, cv, is_hero), y in zip(right_rows, ys_r):
        if is_hero:
            els.append(
                f'    <rect x="{rx0 - 110}" y="{y - 18}" width="{rw + 125}" height="36" rx="4" fill="#eff6ff"/>'
            )
        els.append(
            f'    <text x="{rx0 - 12}" y="{y + 4}" text-anchor="end" font-size="12.5" font-weight="{700 if is_hero else 500}" fill="{BLUE if is_hero else INK}">{esc(label)}</text>'
        )
        xk, xc = rx(kv), rx(cv)
        els.append(
            f'    <line x1="{xk:.1f}" y1="{y}" x2="{xc:.1f}" y2="{y}" stroke="#a1a1aa" stroke-width="2.2"/>'
        )
        els.append(
            f'    <rect x="{xc - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5" fill="{BLUE}" stroke="#ffffff" stroke-width="1.3"/>'
        )
        els.append(
            f'    <circle cx="{xk:.1f}" cy="{y}" r="5.2" fill="{INK}" stroke="#ffffff" stroke-width="1.3"/>'
        )
        if abs(xk - xc) < 18:
            # Very close values (B+Cs9+Cs10: 1.68 s vs 1.65 s)
            els.append(
                f'    <text x="{max(xk, xc) + 10:.1f}" y="{y + 4}" text-anchor="start" font-size="11.5" font-weight="600" fill="{INK}">{kv:.2f} s <tspan fill="{SUBTLE}" font-weight="400">/</tspan> <tspan fill="{BLUE}">{cv:.2f} s</tspan></text>'
            )
        elif kv < cv:
            if xk - rx0 < 52:
                els.append(
                    f'    <text x="{max(rx0 + 20, xk):.1f}" y="{y - 11}" text-anchor="middle" font-size="11.5" fill="{INK}">{kv:.2f} s</text>'
                )
            else:
                els.append(
                    f'    <text x="{xk - 9:.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" fill="{INK}">{kv:.2f} s</text>'
                )
            els.append(
                f'    <text x="{xc + 9:.1f}" y="{y + 4}" text-anchor="start" font-size="11.5" fill="{BLUE}">{cv:.2f} s</text>'
            )
        else:
            if xc - rx0 < 52:
                els.append(
                    f'    <text x="{max(rx0 + 20, xc):.1f}" y="{y - 11}" text-anchor="middle" font-size="11.5" fill="{BLUE}">{cv:.2f} s</text>'
                )
            else:
                els.append(
                    f'    <text x="{xc - 9:.1f}" y="{y + 4}" text-anchor="end" font-size="11.5" fill="{BLUE}">{cv:.2f} s</text>'
                )
            els.append(
                f'    <text x="{xk + 9:.1f}" y="{y + 4}" text-anchor="start" font-size="11.5" fill="{INK}">{kv:.2f} s</text>'
            )

    els.append(
        f'    <text x="20" y="366" font-size="11" fill="{SUBTLE}">Same host, 12 workers, 300 s timeout. Kissat B+Cs9+Cs10 is from the seeds 101–200 bridge batch (B baseline 3.62 s; −53.5% vs −77.9% on CaDiCaL).</text>'
    )
    els.append(
        f'    <text x="20" y="382" font-size="11" fill="{SUBTLE}">*Under CaDiCaL default options, B+C and B+Cs9+Cs10 solved before the first random walk, running one identical search across all 100 seeds.</text>'
    )
    return svg_wrap(W, H, els)


def render_svgs_to_png(svg_files: list[tuple[Path, Path]]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pairs_json = json.dumps([[str(s), str(p)] for s, p in svg_files])
    node_script = """
import { chromium } from 'playwright';
import { readFile } from 'node:fs/promises';
const pairs = JSON.parse(process.argv[1]);
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
try {
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  for (const [svgPath, pngPath] of pairs) {
    const svg = await readFile(svgPath, 'utf8');
    await page.setContent(`<!doctype html><html><body style="margin:0;padding:0;background:#fff;display:inline-block;">${svg}</body></html>`);
    const el = page.locator('svg');
    await el.screenshot({ path: pngPath });
  }
} finally {
  await browser.close();
}
"""
    subprocess.run(
        ["node", "--input-type=module", "-e", node_script, pairs_json],
        cwd=ROOT / "dashboard",
        check=True,
    )


def main() -> None:
    figures = {
        "formal-par2": make_formal_par2(),
        "ablation-redundant": make_ablation_redundant(),
        "random-controls": make_random_controls(),
        "cross-solver": make_cross_solver(),
    }
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        pairs: list[tuple[Path, Path]] = []
        for name, svg in figures.items():
            svg_path = tmp_dir / f"{name}.svg"
            png_path = OUT_DIR / f"{name}.png"
            svg_path.write_text(svg, encoding="utf-8")
            pairs.append((svg_path, png_path))
        render_svgs_to_png(pairs)
    for name in figures:
        print(f"Wrote {OUT_DIR / (name + '.png')}")


if __name__ == "__main__":
    main()
