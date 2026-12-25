import type { CustomSeriesOption } from "echarts/charts";
import { Chart, axis, cat, dot } from "./chart";
import { css, fmt, useApp, type Translate } from "./shared";

export type Status = "SAT" | "UNSAT" | "UNKNOWN" | "TIMEOUT";
export type Counts = Record<Status, number>;
export type PathClass = "full" | "e4_only" | "other";

export type PairedItem = {
  id: string;
  before: string | null;
  after: string | null;
  change: string;
  mean: number;
  ci95: [number, number];
  rel_delta: number | null;
  rel_ci95: [number, number] | null;
  p_boot: number;
  p_adj_primary: number;
  p_flip: number;
  p_adj_sensitivity: number;
  sign: { n_pos: number; n_neg: number; n_tie: number; pvalue: number };
  skewness: number | null;
  asymmetry_flag: boolean;
  not_on_time_before: number | null;
  not_on_time_after: number | null;
  label: string;
  robustness: string;
  degenerate: boolean;
};

export type PathItem = {
  id: string;
  before: string;
  after: string;
  event: string;
  change: string;
  event_before: number;
  event_after: number;
  delta_pp: number;
  b: number;
  c: number;
  p_mcnemar: number;
  mcnemar_degenerate: boolean;
  p_adj: number;
  meets: boolean;
  success_before: [number, number];
  success_after: [number, number];
  p_fisher: number;
};

export type CrossItem = {
  key: string;
  label: string;
  cadical_mean: number;
  kissat_mean: number;
  diff: number;
  ci95: [number, number];
  p_perm: number;
  p_adj: number;
  degenerate: boolean;
  ratio_cadical?: number | null;
  ratio_kissat?: number | null;
  ratio_diff?: number | null;
  ratio_ci95?: [number, number] | null;
};

export type SolverStatField = {
  n: number;
  median: number | null;
  peak_mib?: number | null;
};
export type SolverStatGroup = Record<
  "conflicts" | "decisions" | "propagations" | "max_rss_bytes",
  SolverStatField
>;

export type BehaviorPoint = {
  status: Status;
  success: boolean;
  seconds: number;
  conflicts: number | null;
  decisions: number | null;
  propagations: number | null;
};

export type CrossVariantSummary = {
  name: string;
  mask: string | null;
  n: number;
  statuses: Counts;
  late_sat: number;
  successes: number;
  success_rate: number;
  par2_seconds: number;
  rmst_seconds: number;
  min_seconds: number | null;
  median_seconds: number | null;
  max_seconds: number | null;
  success_seconds: number[];
  cumulative: [number, number][];
  full_table1: number;
  delta_w_patterns?: number;
  path_classes?: Record<PathClass, number>;
  deviations?: Record<string, number>;
  solver_stats: {
    all: SolverStatGroup;
    by_status: Record<Status, SolverStatGroup>;
  };
  seed_sensitivity: {
    runs: number;
    sat_runs: number;
    distinct_conflicts: number;
    distinct_decisions: number;
    distinct_propagations: number;
    distinct_witnesses?: number;
    distinct_trajectories?: number;
    is_deterministic: boolean;
    time_min?: number;
    time_median?: number;
    time_max?: number;
    time_sd?: number;
  };
  behavior?: BehaviorPoint[];
};

export type W5Rule = {
  classes: { label: PathClass; n: number; pass8: number; pass9: number }[];
  pass_but_deviate: number;
  fail_but_conform: number;
  unclassified: number;
};

export type CrossSolverData = {
  scope: "round2";
  study: "cross-solver";
  variant_order_8: string[];
  variant_order_9: string[];
  meta: {
    cadical_formal: {
      phase: string;
      solver_name: string;
      solver_version: string;
      solver_commit: string;
      solver_compiler: string;
      solver_build_flags: string;
      solver_options: string[];
      seeds: number[];
      timeout_seconds: number;
      workers: number;
      git_revision: string;
      mapping_sha256: string;
      c_driver_sha256: string;
      rss_source: string;
      environment: {
        cpu: string;
        os: string;
        memory_limit_bytes: number;
        memory_limit_enforced: boolean;
      };
    };
    cadical_pilot: {
      phase: string;
      solver_name: string;
      solver_version: string;
      solver_commit: string;
      solver_options: string[];
      seeds: number[];
      timeout_seconds: number;
      workers: number;
      git_revision: string;
      environment: { cpu: string; os: string };
    };
    kissat_formal: {
      phase: string;
      solver_version: string;
      seeds: number[];
      timeout_seconds: number;
      workers: number;
      environment: { cpu: string; os: string };
    };
    kissat_pilot: {
      phase: string;
      solver_version: string;
      seeds: number[];
      timeout_seconds: number;
      workers: number;
      environment: { cpu: string; os: string };
    };
    kissat_bridge: {
      plan: string;
      solver_version: string;
      seeds: number[];
      timeout_seconds: number;
      workers: number;
      git_revision: string;
      mapping_sha256: string;
      environment: { cpu: string; os: string };
    };
  };
  formal: {
    cadical: Record<string, CrossVariantSummary>;
    kissat: Record<string, CrossVariantSummary>;
    kissat_bridge: Record<string, CrossVariantSummary>;
    w5_rule_a: W5Rule;
    deterministic_variants: string[];
    deterministic_contrast_impact: {
      both_arms: string[];
      one_arm: string[];
    };
    families: {
      p1_a: { par2: PairedItem[]; capped: PairedItem[] };
      p1_a_prime: { par2: PairedItem[]; capped: PairedItem[] };
      kissat_factorial_ref: {
        scope: string;
        par2: PairedItem[];
        capped: PairedItem[];
      };
      p1_b_cadical: { par2: PairedItem[]; capped: PairedItem[] };
      p1_b_kissat_bridge: {
        par2: PairedItem[];
        capped: PairedItem[];
        cross_report_par2: PairedItem[];
      };
      p1_c: PathItem[];
      p1_d: { par2: CrossItem[]; capped: CrossItem[] };
      exploratory_edges: PairedItem[];
    };
  };
  pilot: {
    cadical: Record<string, CrossVariantSummary>;
    kissat: Record<string, CrossVariantSummary>;
    deterministic_variants: string[];
    seed_diagnostics: {
      variant: string;
      mask: string | null;
      seed: number;
      status: Status;
      success: boolean;
      seconds: number;
      conflicts: number | null;
      decisions: number | null;
      propagations: number | null;
      witness_sha256: string | null;
    }[];
  };
};

export type AblationVariant = {
  full_name: string;
  short_name: string;
  atoms: number;
  nclauses: number;
  added_c_conditions: number;
  steps_present: Record<string, boolean>;
  n: number;
  statuses: Counts;
  successes: number;
  par2_seconds: number;
  rmst_seconds: number;
  min_seconds: number | null;
  median_seconds: number | null;
  max_seconds: number | null;
  success_seconds: number[];
  cumulative: [number, number][];
  median_conflicts: number | null;
  conflicts_n: number;
  full_table1: number;
  w457_zero_count: number;
  e4_slash_count: number;
  no_e4_slash_count: number;
  delta_w_patterns: number;
  path_classes: Record<PathClass, number>;
  deviations: Record<string, number>;
  par2_by_seed: number[];
  conflicts_by_seed: (number | null)[];
  status_by_seed: Status[];
  success_by_seed: boolean[];
};

export type AblationMeta = {
  plan: string;
  seeds: number[];
  timeout_seconds: number;
  workers: number;
  solver_version: string;
  git_revision: string;
  mapping_sha256: string;
  c_driver_sha256: string;
  aliases: Record<string, string>;
  environment: { cpu: string; os: string };
};

export type AblationData = {
  scope: "round2";
  study: "ablation";
  ablation_bc: {
    meta: AblationMeta;
    variant_order: string[];
    variants: Record<string, AblationVariant>;
    replication_gate_passed: boolean;
    families: {
      replication: { par2: PairedItem[]; capped: PairedItem[] };
      primary: { par2: PairedItem[]; capped: PairedItem[] };
      path: Record<string, PathItem[]>;
      secondary: { par2: PairedItem[] };
    };
  };
  ablation_ac: {
    meta: AblationMeta;
    variant_order: string[];
    variants: Record<string, AblationVariant>;
    w5_rules: Record<string, W5Rule>;
    families: {
      replication_path: Record<string, PathItem[]>;
      primary_eff: { par2: PairedItem[]; capped: PairedItem[] };
      path: Record<string, PathItem[]>;
    };
  };
};

export type TargetState = {
  direct: string;
  repr: number;
  resolved: string;
};

export type Stage2Entry = {
  no_search: boolean;
  status: string;
  counters: Record<string, number | null>;
  core_states: Record<string, TargetState>;
  other_states: Record<string, TargetState>;
};

export type Stage3FirstEvent = {
  value: string;
  via: number;
  phase: string;
  conflicts: number;
  decisions: number;
  propagations: number;
};

export type PropagationData = {
  scope: "round2";
  study: "propagation";
  meta: {
    source: string;
    variants: string[];
    core_targets: string[];
    other_targets: string[];
    target_vars: Record<string, number>;
    nvars: number;
    nclauses: Record<string, number>;
    mapping_sha256: string;
    base_body_sha256: string;
    kissat_commit: string;
    probe_patch_sha256: string;
    probe_sha256: string;
    kissat_sha256: string;
    stage1_options: string[];
    stage2_options: string[];
    stage2_configurations: string[];
    stage3_seeds: number[];
    timeout_seconds: number;
    platform: string;
  };
  gates: {
    all_passed: boolean;
    verdicts: {
      original_unchanged: boolean;
      stage1_python_equals_probe: boolean;
      zero_drift: boolean;
      drat_subset: boolean;
    };
    original: { commit: string; clean: boolean; binary_sha256: string };
    stage1_agreement: {
      variants_checked: number;
      all_agree: boolean;
      per_variant: {
        variant: string;
        python_fixed: number;
        probe_fixed: number;
        agree: boolean;
        targets_agree: boolean;
        no_search: boolean;
      }[];
    };
    drift: {
      runs_checked: number;
      all_match: boolean;
      variants: string[];
      seeds: number[];
      rows: {
        key: string;
        variant: string;
        seed: number;
        status: string;
        same_status: boolean;
        same_model: boolean;
        differing_counters_count: number;
        conflicts: number | null;
      }[];
    };
    drat: {
      variant: string;
      seeds: number[];
      all_passed: boolean;
      rows: {
        seed: number;
        status: string;
        drat_units: number;
        probe_fixed: number;
        surplus: number;
        sweep_units: number;
        drat_subset: boolean;
        passed: boolean;
      }[];
    };
  };
  stage1: Record<
    string,
    {
      nclauses: number;
      input_units: number;
      fixed_variables: number;
      conflict: boolean;
      core_targets: Record<string, string>;
      other_targets: Record<string, string>;
      chain_all_zero: boolean;
      chain_words: string[];
    }
  >;
  stage2: {
    default: Record<string, Stage2Entry>;
    config_variants: string[];
    config_order: string[];
    configurations: Record<string, Record<string, Stage2Entry>>;
  };
  stage3: {
    variants: string[];
    seeds: number[];
    by_variant: Record<
      string,
      {
        statuses: Record<string, number>;
        summary_by_target: Record<
          string,
          {
            fixed_count: number;
            total_seeds: number;
            phases: Record<string, number>;
            conflicts_min: number | null;
            conflicts_median: number | null;
            conflicts_max: number | null;
            final_counts: Record<string, number>;
          }
        >;
        distinct_pairs: Record<
          string,
          {
            targets: string[];
            fixed_seeds: number;
            total_seeds: number;
            phases: Record<string, number>;
            conflicts_min: number | null;
            conflicts_median: number | null;
            conflicts_max: number | null;
            per_seed: {
              seed: number;
              fixed: boolean;
              shared_repr: boolean;
              repr_var: number;
              total_conflicts: number | null;
              status: string;
              event: Stage3FirstEvent | null;
            }[];
          }
        >;
        runs: {
          seed: number;
          status: string;
          total_conflicts: number | null;
          decisions: number | null;
          propagations: number | null;
          first: Record<string, Stage3FirstEvent | null>;
          final: Record<string, TargetState>;
        }[];
      }
    >;
  };
};

export type Round2Index = {
  scope: "round2";
  cross_solver: {
    cadical_formal_runs: number;
    cadical_formal_successes: number;
    cadical_pilot_runs: number;
    kissat_bridge_runs: number;
    kissat_formal_runs: number;
    solver_version: string;
    timeout_seconds: number;
    seeds: number[];
    deterministic_variants: string[];
  };
  ablation: {
    total_runs: number;
    total_successes: number;
    seeds: number[];
    timeout_seconds: number;
    bc: {
      variants_count: number;
      runs: number;
      successes: number;
      replication_gate_passed: boolean;
    };
    ac: {
      variants_count: number;
      runs: number;
      successes: number;
    };
  };
  propagation: {
    variants_count: number;
    stages: number;
    gates_passed: number;
    gates_total: number;
    stage3_variants_count: number;
    stage3_seeds_count: number;
    stage3_runs: number;
  };
};

export const fmtP = (value: number) =>
  value >= 1e-4 ? value.toFixed(4) : value.toExponential(1);

export const signed = (n: number, digits = 3) =>
  (n < 0 ? "−" : n > 0 ? "+" : "") + Math.abs(n).toFixed(digits);

export const signedPct = (n: number | null | undefined, digits = 1) =>
  n == null ? "—" : signed(100 * n, digits) + "%";

export function EffectBadge({ label }: { label: string }) {
  const tone =
    label === "−"
      ? "badge-ok"
      : label === "+"
        ? "badge-err"
        : label === "n/a"
          ? "badge-muted"
          : "badge-warn";
  return <span className={`badge ${tone}`}>{label}</span>;
}

export function RobustnessBadge({ value }: { value: string }) {
  const tone =
    value === "robust"
      ? "badge-accent"
      : value === "divergent" || value === "degenerate"
        ? "badge-err"
        : "badge-muted";
  return <span className={`badge ${tone}`}>{value}</span>;
}

export function effectRuleNote(t: Translate) {
  return t(
    "A Holm p ≥ 0.05 never shows that an effect is absent or that two configurations are equivalent. Labels: −/+ significant with |relative Δ| ≥ 10%; 0a significant within ±10%; 0a* significant small estimate with CI crossing ±10%; 0b non-significant with CI within ±10%; 0c non-significant with CI crossing ±10% (inconclusive). 95% CIs are uncorrected; Holm adjustment applies to p-values within each family.",
    "Holm p ≥ 0.05 不代表無效應或兩組等效。分類：−／+ 為顯著且相對變化 ≥ 10%；0a 為顯著且區間落於 ±10% 內；0a* 為顯著但區間跨 ±10%；0b 為未顯著且區間在 ±10% 內；0c 為未顯著且區間跨 ±10%（不確定）。95% 信賴區間未經多重比較校正；Holm 校正僅套用於各家族內 p 值。",
  );
}

export const MAX_Y_LABEL_UNITS = 18;

export function textUnits(text: string): number {
  let units = 0;
  for (const ch of text) {
    units += /[\u3000-\u9fff\uf900-\ufaff\uff00-\uffef]/.test(ch) ? 1.7 : 1;
  }
  return units;
}

export function wrapAxisLabel(
  text: string,
  maxUnits = MAX_Y_LABEL_UNITS,
): string {
  const trimmed = text.trim();
  if (trimmed.includes("\n") || textUnits(trimmed) <= maxUnits) return trimmed;

  const trySplit = (
    sep: string,
    leftSuffix: string,
    rightPrefix: string,
  ): string | null => {
    const idx = trimmed.indexOf(sep);
    if (idx <= 0) return null;
    const left = (trimmed.slice(0, idx) + leftSuffix).trim();
    const right = (rightPrefix + trimmed.slice(idx + sep.length)).trim();
    if (!left || !right) return null;
    return `${wrapAxisLabel(left, maxUnits)}\n${wrapAxisLabel(right, maxUnits)}`;
  };

  for (const [sep, ls, rp] of [
    [" · ", "", ""],
    [": ", ":", ""],
    [" (", "", "("],
    [" → ", " →", ""],
  ] as const) {
    const wrapped = trySplit(sep, ls, rp);
    if (wrapped) return wrapped;
  }

  const words = trimmed.split(/\s+/);
  if (words.length > 1) {
    const lines: string[] = [];
    let current = "";
    for (const word of words) {
      const candidate = current ? `${current} ${word}` : word;
      if (current && textUnits(candidate) > maxUnits) {
        lines.push(current);
        current = word;
      } else {
        current = candidate;
      }
    }
    if (current) lines.push(current);
    return lines.join("\n");
  }

  return trimmed;
}

export function BreakableName({ name }: { name: string }) {
  const parts = name.split(/([+\\])/);
  return (
    <>
      {parts.map((part, i) =>
        part === "+" || part === "\\" ? (
          <span key={i}>
            {part}
            <wbr />
          </span>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

export type ForestRow = {
  label: string;
  mean: number;
  ci95: [number, number];
  detail: string;
  tone?: "ok" | "error" | "accent" | "muted";
};

export function ForestPlot({
  title,
  note,
  unit,
  rows,
  exportMeta,
  left,
}: {
  title: string;
  note: string;
  unit: string;
  rows: ForestRow[];
  exportMeta: { prefix: string; meta: Record<string, unknown> };
  left?: number;
}) {
  const wrappedLabels = rows.map((r) => wrapAxisLabel(r.label));
  const maxLines = Math.max(
    1,
    ...wrappedLabels.map((l) => l.split("\n").length),
  );
  const maxLineUnits = Math.max(
    1,
    ...wrappedLabels.flatMap((l) => l.split("\n").map(textUnits)),
  );
  const autoLeft = Math.max(96, Math.round(maxLineUnits * 7.2) + 18);
  const gridLeft = left ?? autoLeft;
  const rowStep = maxLines >= 3 ? 52 : maxLines === 2 ? 44 : 32;
  const rowColor = (tone?: ForestRow["tone"]) => css(tone ?? "accent");
  const renderItem: NonNullable<CustomSeriesOption["renderItem"]> = (
    _params,
    api,
  ) => {
    const index = Number(api.value(0));
    const [x1, y] = api.coord([api.value(1), index]);
    const [x2] = api.coord([api.value(2), index]);
    const stroke = rowColor(rows[index]?.tone);
    return {
      type: "group",
      children: [
        {
          type: "line",
          shape: { x1, y1: y, x2, y2: y },
          style: { stroke, lineWidth: 2 },
        },
        ...[...new Set([x1, x2])].map((x) => ({
          type: "line" as const,
          shape: { x1: x, y1: y - 5, x2: x, y2: y + 5 },
          style: { stroke, lineWidth: 2 },
        })),
      ],
    };
  };
  return (
    <Chart
      title={title}
      note={note}
      exportMeta={exportMeta}
      data={rows}
      min={480}
      height={Math.max(240, rows.length * rowStep + 92)}
      option={{
        grid: { left: gridLeft, right: 28, top: 20, bottom: 62 },
        xAxis: axis(unit),
        yAxis: {
          ...cat(wrappedLabels),
          inverse: true,
          axisLabel: { interval: 0, lineHeight: 14 },
        },
        tooltip: {
          formatter: ({ dataIndex }: { dataIndex: number }) => {
            const row = rows[dataIndex];
            return `${row.label}<br>${row.detail}`;
          },
        },
        series: [
          {
            type: "custom",
            renderItem,
            silent: true,
            encode: { x: [1, 2], y: 0 },
            data: rows.map((r, i) => [i, r.ci95[0], r.ci95[1]]),
          },
          {
            type: "scatter",
            data: rows.map((r, i) => dot([r.mean, i], rowColor(r.tone))),
            symbolSize: 8,
            z: 3,
            markLine: {
              symbol: "none",
              silent: true,
              label: { show: false },
              lineStyle: { color: css("muted"), type: "dashed" },
              data: [{ xAxis: 0 }],
            },
          },
        ],
      }}
    />
  );
}

export function PairedFamilyTable({
  items,
  unit = "s",
  deterministicIds,
}: {
  items: PairedItem[];
  unit?: string;
  deterministicIds?: { both: string[]; one: string[] };
}) {
  const { t } = useApp();
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>{t("Comparison", "比較")}</th>
            <th>{t(`Mean Δ (${unit})`, `平均 Δ（${unit}）`)}</th>
            <th>{t(`95% CI (${unit})`, `95% CI（${unit}）`)}</th>
            <th>{t("Relative Δ", "相對 Δ")}</th>
            <th>{t("95% rel. CI", "95% 相對 CI")}</th>
            <th>{t("Holm p (boot-t)", "Holm p（boot-t）")}</th>
            <th>{t("Holm p (sign-flip)", "Holm p（sign-flip）")}</th>
            <th>{t("Sign +/−/tie", "符號 +/−/平")}</th>
            <th>{t("Skew", "偏態")}</th>
            <th>{t("Label", "分類")}</th>
            <th>{t("Robustness", "穩健性")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const detBoth = deterministicIds?.both.includes(item.id);
            const detOne = deterministicIds?.one.includes(item.id);
            return (
              <tr key={item.id}>
                <th scope="row">
                  {item.id}
                  {detBoth && (
                    <span
                      className="badge badge-warn"
                      title={t(
                        "Both arms deterministic (D5): wall-clock timing spread only",
                        "雙側皆為確定性軌跡（D5）：僅含牆鐘時間波動",
                      )}
                    >
                      D5×2
                    </span>
                  )}
                  {detOne && (
                    <span
                      className="badge badge-muted"
                      title={t(
                        "One arm deterministic (D5); varying arm carries search variation",
                        "單側為確定性軌跡（D5）；另一側具搜尋變異",
                      )}
                    >
                      D5×1
                    </span>
                  )}
                </th>
                <td>{item.change}</td>
                <td>{signed(item.mean)}</td>
                <td>
                  [{signed(item.ci95[0])}, {signed(item.ci95[1])}]
                </td>
                <td>{signedPct(item.rel_delta)}</td>
                <td>
                  {item.rel_ci95
                    ? `[${signedPct(item.rel_ci95[0])}, ${signedPct(item.rel_ci95[1])}]`
                    : "—"}
                </td>
                <td>{fmtP(item.p_adj_primary)}</td>
                <td>{fmtP(item.p_adj_sensitivity)}</td>
                <td>
                  {item.sign.n_pos} / {item.sign.n_neg} / {item.sign.n_tie} (
                  {fmtP(item.sign.pvalue)})
                </td>
                <td>
                  {item.skewness == null ? "—" : signed(item.skewness, 2)}
                  {item.asymmetry_flag ? " ⚑" : ""}
                </td>
                <td>
                  <EffectBadge label={item.label} />
                </td>
                <td>
                  <RobustnessBadge value={item.robustness} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function PathFamilyTable({
  items,
  n,
}: {
  items: PathItem[];
  n: number;
}) {
  const { t } = useApp();
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>{t("Comparison", "比較")}</th>
            <th>{t(`Event (of ${n})`, `事件數（共 ${n}）`)}</th>
            <th>{t("Δ (pp)", "差（百分點）")}</th>
            <th>b / c</th>
            <th>{t("p McNemar", "McNemar p")}</th>
            <th>{t("Holm p", "Holm p")}</th>
            <th>{t("Threshold (≥10 pp)", "達門檻（≥10 pp）")}</th>
            <th>{t("Among successes", "成功子集比例")}</th>
            <th>{t("p Fisher", "Fisher p")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id + item.event}>
              <th scope="row">{item.id}</th>
              <td>{item.change}</td>
              <td>
                {item.event_before} → {item.event_after}
              </td>
              <td>{signed(item.delta_pp, 1)}</td>
              <td>
                {item.b} / {item.c}
              </td>
              <td>
                {fmtP(item.p_mcnemar)}
                {item.mcnemar_degenerate ? " (b+c=0)" : ""}
              </td>
              <td>{fmtP(item.p_adj)}</td>
              <td>
                <span
                  className={`badge ${item.meets ? "badge-ok" : "badge-muted"}`}
                >
                  {item.meets ? t("yes", "是") : t("no", "否")}
                </span>
              </td>
              <td>
                {item.success_before[0]}/{item.success_before[1]} →{" "}
                {item.success_after[0]}/{item.success_after[1]}
              </td>
              <td>{fmtP(item.p_fisher)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const compactNum = (v: number | null | undefined) =>
  v == null
    ? "N/A"
    : Intl.NumberFormat("en-US", {
        notation: "compact",
        maximumFractionDigits: 2,
      }).format(v);

export const fmtOrDash = (v: number | null | undefined, digits = 3) =>
  v == null ? "—" : fmt(v, digits);
