import { useState } from "react";
import type { CustomSeriesOption } from "echarts/charts";
import { Chart, axis, cat, dot } from "./chart";
import {
  Load,
  Panel,
  Table,
  box,
  css,
  fmt,
  github,
  masks,
  useApp,
  type Translate,
} from "./shared";
import { Ablation, type AblationSub } from "./ablation";
import { Propagation } from "./propagation";
import type { Round2Index } from "./round2_types";

const planNames = {
  "w5-holdout": ["W5 Holdout", "W5 保留驗證"],
  "b-decomposition": ["B Decomposition", "B 拆解"],
  "c-context": ["C Context", "C 背景比較"],
  "c-random": ["C Random", "C 隨機對照"],
} as const;
const planDescriptions: Record<Plan, readonly [string, string]> = {
  "w5-holdout": [
    "Holdout check of the frozen 8-index W5 rule on Group A collisions.",
    "在新的 A 組碰撞樣本上驗證固定的 W5 八位元規則。",
  ],
  "b-decomposition": [
    "Splits Group B into Δa and Δe, then adds W4–W8 one word at a time.",
    "將 B 組拆為 Δa 與 Δe，並逐一加入 W4–W8 排程字差分。",
  ],
  "c-context": [
    "Tests Group C steps across none, A, B and A+B backgrounds.",
    "在 none、A、B 與 A+B 四種背景檢驗 C 組各步條件。",
  ],
  "c-random": [
    "Compares Group C against five matched random controls per background.",
    "在四種背景將 C 組與五組配對隨機對照並列比較。",
  ],
};
const backgrounds = ["none", "A", "B", "A+B"] as const;
const statuses = ["SAT", "UNSAT", "UNKNOWN", "TIMEOUT"] as const;
const pathClasses = ["full", "e4_only", "other"] as const;
const overviewRoute: FollowupRoute = { view: "overview" };
type Plan = keyof typeof planNames;
type Background = (typeof backgrounds)[number];
type Status = (typeof statuses)[number];
type PathClass = (typeof pathClasses)[number];
type Counts = Record<Status, number>;
export type FollowupRoute =
  | { view: "overview" }
  | { view: "batch"; plan: Plan; background: Background }
  | { view: "ablation"; sub: AblationSub }
  | { view: "propagation" };

function usesBackground(plan: Plan) {
  return plan === "c-context" || plan === "c-random";
}

export function followupRoute(hash: string): FollowupRoute | undefined {
  const [page, query] = hash.slice(1).split("?");
  if (page !== "followups") return undefined;
  const params = new URLSearchParams(query);
  const rawPlan = params.get("plan");
  if (rawPlan === null) return overviewRoute;
  if (rawPlan === "ablation") {
    const rawSub = params.get("sub");
    if (rawSub !== null && rawSub !== "bc" && rawSub !== "ac")
      return overviewRoute;
    return { view: "ablation", sub: rawSub === "ac" ? "ac" : "bc" };
  }
  if (rawPlan === "propagation") {
    return { view: "propagation" };
  }
  const plan = rawPlan as Plan;
  const background = (params.get("bg") ?? "none").replace(
    "A B",
    "A+B",
  ) as Background;
  if (!Object.hasOwn(planNames, plan) || !backgrounds.includes(background))
    return overviewRoute;
  return {
    view: "batch",
    plan,
    background: usesBackground(plan) ? background : "none",
  };
}

export function followupUrl(route: FollowupRoute) {
  if (route.view === "overview") return "#followups";
  if (route.view === "ablation")
    return route.sub === "ac"
      ? "#followups?plan=ablation&sub=ac"
      : "#followups?plan=ablation";
  if (route.view === "propagation") return "#followups?plan=propagation";
  const params = new URLSearchParams({ plan: route.plan });
  if (usesBackground(route.plan)) params.set("bg", route.background);
  return "#followups?" + params.toString();
}

type Common = {
  seeds: number[];
  timeout_seconds: number;
  workers: number;
  solver_version: string;
  environment: {
    cpu: string;
    os: string;
    memory_limit_bytes: number;
    memory_limit_enforced: boolean;
  };
};
export type FollowupIndex = {
  scope: "followup";
  totals: {
    runs: number;
    successes: number;
    statuses: Counts;
    contrasts: number;
  };
  bootstrap: {
    seed: number;
    resamples: number;
    multiple_comparison_corrected: boolean;
  };
  group_c_steps: number[];
  common: Common;
  plans: {
    plan: Plan;
    variants_count: number;
    runs: number;
    successes: number;
    timeouts: number;
    contrasts_count: number;
  }[];
};
type Variant = {
  n: number;
  statuses: Counts;
  successes: number;
  par2_seconds: number;
  median_seconds: number | null;
  median_conflicts: number | null;
  conflicts_n: number;
  full_table1: number;
  path_classes: Record<PathClass, number>;
  deviations: Record<string, number>;
  group_c_satisfied: {
    conditions: number[];
    steps: Record<string, number>;
  };
  delta_w_patterns: number;
  par2_by_seed: number[];
  conflicts_by_seed: (number | null)[];
  status_by_seed: Status[];
  success_by_seed: boolean[];
};
type Contrast = {
  before: string;
  after: string;
  success_delta_pp: number;
  par2_delta_mean: number;
  par2_ci95: [number, number];
  counts: { lower: number; higher: number; tied: number };
};
export type FollowupBatch = {
  scope: "followup";
  plan: Plan;
  meta: Common & {
    git_revision: string;
    mapping_sha256: string;
    c_driver_sha256: string;
  };
  variant_order: string[];
  variants: Record<string, Variant>;
  contrasts: Contrast[];
  control_groups: {
    background: Background;
    baseline: string;
    c: string;
    controls: string[];
    c_rank: number | null;
    tied_count: number;
    all_timeout: boolean;
  }[];
  w5_rules: Record<
    string,
    {
      classes: { label: PathClass; n: number; pass8: number; pass9: number }[];
      pass_but_deviate: number;
      fail_but_conform: number;
      unclassified: number;
    }
  >;
};
type ChartContext = { batch: FollowupBatch; background?: Background };

const sourceRoot = github + "/blob/main/docs/";
const planLabel = (plan: Plan, t: Translate) =>
  t(planNames[plan][0], planNames[plan][1]);
const reportPath = (plan: Plan) =>
  sourceRoot + "experiments/followups/" + plan + "/report.md";
const contrastName = ({ before, after }: Contrast) => before + " → " + after;
const signed = (n: number, digits = 3) =>
  (n < 0 ? "−" : n > 0 ? "+" : "") + Math.abs(n).toFixed(digits);
function classLabel(label: PathClass, t: Translate) {
  return {
    full: t("Full Table 1", "完整符合表 1"),
    e4_only: t("Only Δe4 and copies deviate", "僅 Δe4 及其副本偏離"),
    other: t("Other deviations", "其他偏離"),
  }[label];
}

export function Followups({
  route,
  navigate,
}: {
  route: FollowupRoute;
  navigate: (route: FollowupRoute) => void;
}) {
  const { t } = useApp();
  return (
    <>
      <nav
        className="followup-tabs"
        aria-label={t("Follow-up studies", "補充延伸研究")}
      >
        <a
          href={followupUrl(overviewRoute)}
          aria-current={route.view === "overview" ? "page" : undefined}
        >
          {t("Overview", "總覽")}
        </a>
        {(Object.keys(planNames) as Plan[]).map((name) => (
          <a
            key={name}
            href={followupUrl({
              view: "batch",
              plan: name,
              background: "none",
            })}
            aria-current={
              route.view === "batch" && route.plan === name ? "page" : undefined
            }
          >
            {planLabel(name, t)}
          </a>
        ))}
        <a
          href={followupUrl({ view: "ablation", sub: "bc" })}
          aria-current={route.view === "ablation" ? "page" : undefined}
        >
          {t("Constraint Ablation", "約束消融")}
        </a>
        <a
          href={followupUrl({ view: "propagation" })}
          aria-current={route.view === "propagation" ? "page" : undefined}
        >
          {t("Propagation Mechanism", "傳播機制")}
        </a>
      </nav>
      {route.view === "overview" ? (
        <Load<FollowupIndex | Round2Index>
          paths={["followups/index", "round2/index"]}
        >
          {(index, r2) =>
            "plans" in index &&
            "ablation" in r2 && (
              <>
                <OverviewSummary index={index} r2={r2} />
                <StudyOverviewCards index={index} r2={r2} />
                <Sources includeRound2 />
              </>
            )
          }
        </Load>
      ) : route.view === "ablation" ? (
        <Ablation
          sub={route.sub}
          onSelectSub={(sub) => navigate({ view: "ablation", sub })}
        />
      ) : route.view === "propagation" ? (
        <Propagation />
      ) : (
        <Load<FollowupIndex | FollowupBatch>
          paths={["followups/index", "followups/" + route.plan]}
        >
          {(index, batch) =>
            "plans" in index &&
            "variants" in batch && (
              <>
                <BatchSummary index={index} batch={batch} />
                <div className="between">
                  <h2>
                    {planLabel(route.plan, t)}
                    {usesBackground(route.plan) && " · " + route.background}
                  </h2>
                  {usesBackground(route.plan) && (
                    <div
                      className="tools"
                      role="group"
                      aria-label={t("Background", "背景")}
                    >
                      {backgrounds.map((bg) => (
                        <button
                          key={bg}
                          aria-pressed={bg === route.background}
                          onClick={() =>
                            navigate({
                              view: "batch",
                              plan: route.plan,
                              background: bg,
                            })
                          }
                        >
                          {bg}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                {route.plan === "w5-holdout" && (
                  <W5 batch={batch} steps={index.group_c_steps} />
                )}
                {route.plan === "b-decomposition" && (
                  <BDecomposition batch={batch} steps={index.group_c_steps} />
                )}
                {route.plan === "c-context" && (
                  <CContext
                    key={route.background}
                    batch={batch}
                    background={route.background}
                    steps={index.group_c_steps}
                  />
                )}
                {route.plan === "c-random" && (
                  <CRandom
                    key={route.background}
                    batch={batch}
                    background={route.background}
                    steps={index.group_c_steps}
                  />
                )}
                <Sources />
              </>
            )
          }
        </Load>
      )}
    </>
  );
}

function MeasurementStats({
  runs,
  successes,
  timeouts,
  contrasts,
}: {
  runs: number;
  successes: number;
  timeouts: number;
  contrasts: number;
}) {
  const { t } = useApp();
  const stats: [string, number][] = [
    [t("Trials", "試次"), runs],
    [t("Verified within timeout", "限時驗證成功"), successes],
    [t("Timeouts", "逾時"), timeouts],
    [t("Paired contrasts", "配對比較"), contrasts],
  ];
  return (
    <div className="stats">
      {stats.map(([label, value]) => (
        <div key={label}>
          <small>{label}</small>
          <strong>{value.toLocaleString("en-US")}</strong>
        </div>
      ))}
    </div>
  );
}

function OverviewSummary({
  index,
  r2,
}: {
  index: FollowupIndex;
  r2: Round2Index;
}) {
  const { t } = useApp();
  const { totals } = index;
  const { seeds, timeout_seconds, workers, solver_version, environment } =
    index.common;
  const r2Stats: [string, string][] = [
    [
      t("Ablation runs (P2)", "消融試次（P2）"),
      r2.ablation.total_runs.toLocaleString("en-US"),
    ],
    [
      t("Ablation verified", "消融驗證成功"),
      r2.ablation.total_successes.toLocaleString("en-US"),
    ],
    [
      t("Probe tool gates (P3)", "探針工具閘門（P3）"),
      `${r2.propagation.gates_passed} / ${r2.propagation.gates_total}`,
    ],
    [
      t("Stage-3 probe runs", "Stage-3 探針試次"),
      String(r2.propagation.stage3_runs),
    ],
  ];
  return (
    <Panel title={t("Follow-up measurements", "補充研究量測摘要")}>
      <div className="stats-tier">
        <small className="stats-tier-label">
          {t(
            `Round 1 · Exploratory (4 batches · seeds ${seeds[0]}–${seeds.at(-1)})`,
            `第一輪 · 探索實驗（4 批次 · seeds ${seeds[0]}–${seeds.at(-1)}）`,
          )}
        </small>
        <MeasurementStats
          runs={totals.runs}
          successes={totals.successes}
          timeouts={totals.statuses.TIMEOUT}
          contrasts={totals.contrasts}
        />
      </div>
      <div className="stats-tier">
        <small className="stats-tier-label">
          {t(
            `Round 2 · Pre-specified Ablation (seeds ${r2.ablation.seeds[0]}–${r2.ablation.seeds.at(-1)}) & Mechanism Probe (not pooled with Round 1)`,
            `第二輪 · 預先指定消融（seeds ${r2.ablation.seeds[0]}–${r2.ablation.seeds.at(-1)}）與機制探針（不與第一輪混加）`,
          )}
        </small>
        <div className="stats">
          {r2Stats.map(([label, value]) => (
            <div key={label}>
              <small>{label}</small>
              <strong>{value}</strong>
            </div>
          ))}
        </div>
      </div>
      <p>
        {t(
          "Round 1 totals count exploratory trial runs across four batches; Round 2 ablation runs (ablation-bc, ablation-ac) use pre-specified Holm-corrected families; Propagation Mechanism (P3) is a read-only level-0 probe whose runs are never pooled with runtime benchmarks.",
          "第一輪計數涵蓋四個探索批次；第二輪消融實驗（ablation-bc、ablation-ac）採預先指定家族與 Holm 校正；傳播機制（P3）為唯讀 level-0 探針，不與效能實驗試次混計。",
        )}
      </p>
      <p>
        {timeout_seconds} s · {workers} {t("workers", "個工作程序")} · Kissat{" "}
        {solver_version} · {environment.cpu} · {environment.os}
      </p>
    </Panel>
  );
}

function StudyOverviewCards({
  index,
  r2,
}: {
  index: FollowupIndex;
  r2: Round2Index;
}) {
  const { t } = useApp();
  const r2Cards = [
    {
      key: "ablation",
      href: followupUrl({ view: "ablation", sub: "bc" }),
      title: t("Constraint Ablation", "約束消融"),
      tag: t("12 variants · R2", "12 個變體 · R2"),
      description: t(
        "Pre-specified B-background (Cs9, Cs10) and A-background (Cs5) ablations on new seeds 301–400.",
        "在全新種子 301–400 進行預先指定的 B 背景（Cs9、Cs10）與 A 背景（Cs5）約束消融。",
      ),
      metrics: [
        [t("Trials", "試次"), r2.ablation.total_runs.toLocaleString("en-US")],
        [
          t("Verified", "驗證成功"),
          r2.ablation.total_successes.toLocaleString("en-US"),
        ],
        [
          t("B / A batches", "B / A 批次"),
          `${r2.ablation.bc.runs} / ${r2.ablation.ac.runs}`,
        ],
        [t("Seeds", "種子"), "301–400"],
      ] as [string, string][],
      action: t("Open study →", "進入研究 →"),
    },
    {
      key: "propagation",
      href: followupUrl({ view: "propagation" }),
      title: t("Propagation Mechanism", "傳播機制"),
      tag: t("9 variants · Probe", "9 個變體 · 探針"),
      description: t(
        "Read-only Kissat probe observing Pure BCP, preprocessing (+ complete sweeping) and 20-seed search.",
        "唯讀 Kissat 探針觀測 Pure BCP、初始預處理（含無上限 sweeping）與 20 seeds 搜尋事件。",
      ),
      metrics: [
        [t("Stages", "推理階段"), String(r2.propagation.stages)],
        [
          t("Tool gates", "工具閘門"),
          `${r2.propagation.gates_passed} / ${r2.propagation.gates_total}`,
        ],
        [t("Variants", "受測變體"), String(r2.propagation.variants_count)],
        [
          t("Stage-3 probes", "Stage-3 探針"),
          String(r2.propagation.stage3_runs),
        ],
      ] as [string, string][],
      action: t("Open study →", "進入研究 →"),
    },
  ];

  return (
    <div className="followup-group">
      <h2>{t("Follow-up studies", "補充研究項目")}</h2>
      <div className="followup-cards">
        {index.plans.map((item) => {
          const title = planLabel(item.plan, t);
          const description = t(
            planDescriptions[item.plan][0],
            planDescriptions[item.plan][1],
          );
          const metrics: [string, string][] = [
            [t("Trials", "試次"), item.runs.toLocaleString("en-US")],
            [t("Verified", "驗證成功"), item.successes.toLocaleString("en-US")],
            [t("Timeouts", "逾時"), item.timeouts.toLocaleString("en-US")],
            [
              t("Contrasts", "配對比較"),
              item.contrasts_count.toLocaleString("en-US"),
            ],
          ];
          return (
            <a
              key={item.plan}
              className="followup-card"
              href={followupUrl({
                view: "batch",
                plan: item.plan,
                background: "none",
              })}
            >
              <div className="between">
                <h3>{title}</h3>
                <span className="followup-card-variants">
                  {t(
                    `${item.variants_count} ${item.variants_count === 1 ? "variant" : "variants"} · R1`,
                    `${item.variants_count} 個變體 · R1`,
                  )}
                </span>
              </div>
              <p>{description}</p>
              <div className="followup-card-stats">
                {metrics.map(([label, value]) => (
                  <div key={label}>
                    <small>{label}</small>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>
              <span className="followup-card-action">
                {t("Open batch →", "進入批次 →")}
              </span>
            </a>
          );
        })}
        {r2Cards.map((card) => (
          <a key={card.key} className="followup-card" href={card.href}>
            <div className="between">
              <h3>{card.title}</h3>
              <span className="followup-card-variants">{card.tag}</span>
            </div>
            <p>{card.description}</p>
            <div className="followup-card-stats">
              {card.metrics.map(([label, value]) => (
                <div key={label}>
                  <small>{label}</small>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
            <span className="followup-card-action">{card.action}</span>
          </a>
        ))}
      </div>
    </div>
  );
}

function BatchSummary({
  index,
  batch,
}: {
  index: FollowupIndex;
  batch: FollowupBatch;
}) {
  const { t } = useApp();
  const { seeds, timeout_seconds, workers, solver_version, environment } =
    batch.meta;
  const item = index.plans.find(({ plan }) => plan === batch.plan)!;
  const batchTitle = planLabel(batch.plan, t);
  return (
    <Panel title={`${t("Batch measurements", "本批量測")} · ${batchTitle}`}>
      <MeasurementStats
        runs={item.runs}
        successes={item.successes}
        timeouts={item.timeouts}
        contrasts={item.contrasts_count}
      />
      <p>
        {t(
          `Counts above cover only the ${batchTitle} batch (${item.variants_count} ${item.variants_count === 1 ? "variant" : "variants"}). Comparisons use the same seeds and baseline within this batch. Verified on-time collisions use solver time for PAR2; all other runs cost twice the timeout.`,
          `以上計數僅涵蓋 ${batchTitle} 批次（${item.variants_count} 個變體）。各比較採本批相同種子與基準。PAR2 對限時驗證成功採求解秒數，其餘按時限的兩倍計算。`,
        )}
      </p>
      <p>
        Seeds {seeds[0]}–{seeds.at(-1)} · {timeout_seconds} s · {workers}{" "}
        {t("workers", "個工作程序")} · Kissat {solver_version} ·{" "}
        {environment.cpu} · {environment.os} · Git{" "}
        <code>{batch.meta.git_revision.slice(0, 12)}</code>
      </p>
    </Panel>
  );
}

function Sources({ includeRound2 = false }: { includeRound2?: boolean }) {
  const { t } = useApp();
  return (
    <Panel title={t("Sources", "資料來源")}>
      <ul className="followup-sources">
        {(Object.keys(planNames) as Plan[]).map((plan) => (
          <li key={plan}>
            <a href={reportPath(plan)}>
              {planLabel(plan, t)} {t("report", "報表")}
            </a>
          </li>
        ))}
        {includeRound2 && (
          <>
            <li>
              <a
                href={
                  sourceRoot + "experiments/followups-v2/ablation-bc/report.md"
                }
              >
                {t("ablation-bc report (P2)", "ablation-bc 報表（P2）")}
              </a>
            </li>
            <li>
              <a
                href={
                  sourceRoot + "experiments/followups-v2/ablation-ac/report.md"
                }
              >
                {t("ablation-ac report (P2)", "ablation-ac 報表（P2）")}
              </a>
            </li>
            <li>
              <a
                href={
                  sourceRoot +
                  "experiments/followups-v2/level0-propagation/report.md"
                }
              >
                {t(
                  "Level-0 propagation report (P3)",
                  "Level-0 傳播機制報表（P3）",
                )}
              </a>
            </li>
            <li>
              <a href={sourceRoot + "followups/round2/README.md"}>
                {t("Round 2 study plans (P1–P3)", "第二輪研究計畫（P1–P3）")}
              </a>
            </li>
          </>
        )}
        <li>
          <a
            href={
              sourceRoot + "followups/round1/FOLLOWUP_OBSERVATION_REPORT.md"
            }
          >
            {t("Follow-up observations", "探索實驗觀察報告")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "followups/round1/FOLLOWUP_DESIGN.md"}>
            {t("Follow-up trial design", "探索實驗設計")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "experiments/formal/step4_carry.md"}>
            {t(
              "Step-4 carries · formal batch static analysis",
              "第 4 步進位 · 正式批次靜態分析",
            )}
          </a>
        </li>
      </ul>
    </Panel>
  );
}

function exportMeta({ batch, background }: ChartContext) {
  return {
    prefix: "followup-" + batch.plan,
    meta: {
      scope: batch.scope,
      plan: batch.plan,
      seeds: batch.meta.seeds,
      ...(background === undefined ? {} : { background }),
    },
  };
}

type Bar = {
  name: string;
  values: (number | null)[];
  color: string;
  stack?: string;
};
function Bars({
  chart,
  title,
  note,
  labels,
  unit,
  bars,
  min,
}: {
  chart: ChartContext;
  title: string;
  note: string;
  labels: string[];
  unit: string;
  bars: Bar[];
  min?: number;
}) {
  return (
    <Chart
      title={title}
      note={note}
      exportMeta={exportMeta(chart)}
      min={min ?? Math.max(430, labels.length * 88)}
      height={290}
      data={{ labels, bars }}
      option={{
        xAxis: cat(labels),
        yAxis: axis(unit),
        tooltip: { trigger: "axis" },
        series: bars.map(({ name, values, color, stack }) => ({
          name,
          type: "bar",
          stack,
          data: values,
          barMaxWidth: 34,
          itemStyle: { color },
        })),
      }}
    />
  );
}

function W5({ batch, steps }: { batch: FollowupBatch; steps: number[] }) {
  const { t } = useApp();
  const rule = batch.w5_rules.A;
  const axisLabels = {
    full: t("Full path", "完整路徑"),
    e4_only: t("Δe4 only", "僅 Δe4"),
    other: t("Other", "其他"),
  };
  const legend = [
    t("Samples", "樣本"),
    t("Pass 8", "通過 8"),
    t("Pass 9", "通過 9"),
  ];
  const measures = [
    t("Samples", "樣本"),
    t("Pass 8 indices", "通過 8 個位元"),
    t("Pass all 9 indices", "通過全部 9 個位元"),
  ];
  const colors = [css("muted"), css("accent"), css("ok")];
  return (
    <>
      <Bars
        chart={{ batch }}
        title={t("Frozen W5 rule", "固定的 W5 規則")}
        note={t(
          "Counts from the W5 holdout batch with Group A. The Δe4 class includes its copies.",
          "計數取自保留批次中施加 A 組的結果。Δe4 類包含其副本。",
        )}
        labels={rule.classes.map(({ label }) => axisLabels[label])}
        min={0}
        unit={t("Samples", "樣本")}
        bars={legend.map((name, i) => ({
          name,
          color: colors[i],
          values: rule.classes.map(
            ({ n, pass8, pass9 }) => [n, pass8, pass9][i],
          ),
        }))}
      />
      <Panel
        title={t("W5 rule counts by path", "按路徑分類的 W5 規則計數")}
        note={t(
          "Zero counterexamples in this holdout leave logical equivalence unestablished.",
          "保留批次出現零筆反例，仍無法據此建立邏輯等價。",
        )}
      >
        <Table head={[t("Path", "路徑"), ...measures]}>
          {rule.classes.map(({ label, n, pass8, pass9 }) => (
            <tr key={label}>
              <th scope="row">{classLabel(label, t)}</th>
              <td>{n}</td>
              <td>{pass8}</td>
              <td>{pass9}</td>
            </tr>
          ))}
        </Table>
        <p>
          {t("Pass but deviate", "通過但偏離")} {rule.pass_but_deviate} ·{" "}
          {t("Fail but conform", "未通過但符合")} {rule.fail_but_conform} ·{" "}
          {t("Unclassified", "未分類")} {rule.unclassified}
        </p>
      </Panel>
      <Deviations chart={{ batch }} names={batch.variant_order} />
      <Measurements chart={{ batch }} names={batch.variant_order} />
      <GroupCConformity
        chart={{ batch }}
        names={batch.variant_order}
        steps={steps}
      />
    </>
  );
}

function sample(n: number, successes: number, t: Translate) {
  return successes ? `${n}/${successes}` : t("No samples (0)", "無樣本（0）");
}

function conflictNote(t: Translate) {
  return t(
    "Conflict medians include available counts from timeouts, truncated when those runs stopped.",
    "衝突中位數納入逾時試次已記錄的計數，計數在試次停止時截尾。",
  );
}

function Outcomes({
  batch,
  names,
  title,
}: {
  batch: FollowupBatch;
  names: string[];
  title: string;
}) {
  const { t } = useApp();
  return (
    <Panel title={title}>
      <Table
        head={[
          t("Variant", "變體"),
          t("Verified / trials", "驗證成功／試次"),
          ...statuses,
          t("PAR2 (s)", "PAR2（秒）"),
          t("Median success (s)", "成功中位數（秒）"),
          t("Median conflicts (n)", "衝突中位數（筆數）"),
          t("Full path / verified", "完整路徑／驗證成功"),
          t("ΔW patterns / verified", "ΔW 模式／驗證成功"),
        ]}
      >
        {names.map((name) => {
          const v = batch.variants[name];
          return (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>
                {v.successes}/{v.n}
              </td>
              {statuses.map((status) => (
                <td key={status}>{v.statuses[status]}</td>
              ))}
              <td>{fmt(v.par2_seconds)}</td>
              <td>
                {v.median_seconds === null
                  ? t("No samples (0)", "無樣本（0）")
                  : fmt(v.median_seconds)}
              </td>
              <td>
                {v.median_conflicts === null
                  ? t("No samples (0)", "無樣本（0）")
                  : `${fmt(v.median_conflicts, 1)} (${v.conflicts_n})`}
              </td>
              <td>{sample(v.full_table1, v.successes, t)}</td>
              <td>{sample(v.delta_w_patterns, v.successes, t)}</td>
            </tr>
          );
        })}
      </Table>
      {names.some((name) => batch.variants[name].statuses.TIMEOUT > 0) && (
        <p>{conflictNote(t)}</p>
      )}
    </Panel>
  );
}

const subsetLabels = ["Cs4", "Cs5", "Cs6", "Cs7", "Cs8", "Cs9", "Cs10"];
// The configuration palette of the formal pages, reused as categorical variant colours.
const variantColor = (index: number) => css("c" + masks[index % masks.length]);

/** Ascending solving times of the verified collisions, which PAR2 reports unpenalised. */
function successSeconds(variant: Variant, seeds: number[]) {
  return seeds
    .flatMap((_, i) =>
      variant.success_by_seed[i] ? [variant.par2_by_seed[i]] : [],
    )
    .sort((a, b) => a - b);
}

/** Runtime and conflict views of one variant set. */
function Measurements({
  chart,
  names,
}: {
  chart: ChartContext;
  names: string[];
}) {
  return (
    <div className="followup-group">
      <Runtime chart={chart} names={names} />
      <Conflicts chart={chart} names={names} />
    </div>
  );
}

function Runtime({ chart, names }: { chart: ChartContext; names: string[] }) {
  const { t } = useApp();
  const { batch } = chart;
  const { seeds, timeout_seconds } = batch.meta;
  const series = names.map((name) => ({
    name,
    seconds: successSeconds(batch.variants[name], seeds),
  }));
  const counts = series
    .map(({ name, seconds }) => name + " " + seconds.length)
    .join(" / ");
  const spread = t("Runtime of verified collisions", "驗證成功碰撞的求解時間");
  const reached = t("Cumulative success", "累積成功率");
  const times = series.flatMap(({ seconds }) => seconds);
  if (!times.length)
    return (
      <Panel title={spread}>
        <p>
          {t(
            "No verified collisions (0). Every run timed out.",
            "無驗證成功的碰撞（0）。所有試次皆逾時。",
          )}
        </p>
      </Panel>
    );
  const fastest = Math.min(...times);
  return (
    <div className="grid">
      <Chart
        title={spread}
        note={
          t(
            "Min · Q1 · median · Q3 · max, inclusive quantiles, on a log₁₀ time axis. Timed-out runs are left out.",
            "最小值、Q1、中位數、Q3、最大值，含端點分位數，時間軸為對數₁₀。不含逾時試次。",
          ) +
          " n = " +
          counts
        }
        exportMeta={exportMeta(chart)}
        data={series}
        min={Math.max(430, names.length * 100)}
        height={290}
        option={{
          xAxis: cat(names),
          yAxis: axis("s", true),
          series: [
            {
              type: "boxplot",
              data: series.map(({ seconds }, i) => ({
                value: box(seconds),
                itemStyle: {
                  color: variantColor(i),
                  borderColor: variantColor(i),
                },
              })),
            },
          ],
        }}
      />
      <Chart
        title={reached}
        note={
          t(
            "Share of seeds with a verified collision at each elapsed second, across the whole time limit. Log₁₀ time axis.",
            "在時限內，各經過秒數前已取得驗證碰撞的種子佔比；時間軸為對數₁₀。",
          ) +
          " n = " +
          seeds.length +
          " · " +
          timeout_seconds +
          " s"
        }
        exportMeta={exportMeta(chart)}
        data={series}
        min={430}
        height={290}
        option={{
          grid: { top: 48 },
          legend: { type: "scroll" },
          xAxis: { ...axis("s", true), max: timeout_seconds },
          yAxis: { ...axis("%"), min: 0, max: 100 },
          tooltip: { trigger: "axis" },
          series: series.map(({ name, seconds }, i) => ({
            name,
            type: "line",
            color: variantColor(i),
            step: "end",
            showSymbol: false,
            data: [
              [fastest, 0],
              ...seconds.map((x, k) => [x, (100 * (k + 1)) / seeds.length]),
              [timeout_seconds, (100 * seconds.length) / seeds.length],
            ],
          })),
        }}
      />
    </div>
  );
}

function Conflicts({ chart, names }: { chart: ChartContext; names: string[] }) {
  const { t } = useApp();
  const { batch } = chart;
  const series = names.map((name) => {
    const v = batch.variants[name];
    return {
      name,
      points: batch.meta.seeds.flatMap((seed, i) =>
        v.success_by_seed[i] && v.conflicts_by_seed[i] !== null
          ? [[v.conflicts_by_seed[i]!, v.par2_by_seed[i], seed]]
          : [],
      ),
    };
  });
  const title = t("Conflicts and solving time", "衝突數與求解時間");
  const note = t(
    "One verified collision per point. Timed-out runs are left out because the timeout truncates both their conflicts and their time. Log₁₀ axes.",
    "每點為一筆驗證成功的碰撞。逾時試次的衝突數與時間同被時限截尾，故不納入；兩軸皆為對數₁₀。",
  );
  if (series.every(({ points }) => !points.length))
    return (
      <Panel title={title} note={note}>
        <p>{t("No verified collisions (0).", "無驗證成功的碰撞（0）。")}</p>
      </Panel>
    );
  return (
    <Chart
      title={title}
      note={note}
      exportMeta={exportMeta(chart)}
      data={series}
      min={470}
      height={320}
      option={{
        grid: { top: 48 },
        legend: { type: "scroll" },
        xAxis: axis(t("Conflicts", "衝突數"), true),
        yAxis: axis(t("Solving time (s)", "求解時間（秒）"), true),
        tooltip: {
          formatter: ({
            seriesName,
            value,
          }: {
            seriesName: string;
            value: number[];
          }) =>
            `${seriesName} · ${t("seed", "種子")} ${value[2]}<br>` +
            `${value[0].toLocaleString("en-US")} ${t("conflicts", "次衝突")} · ` +
            `${fmt(value[1])} s`,
        },
        series: series.map(({ name, points }, i) => ({
          name,
          type: "scatter",
          color: variantColor(i),
          symbolSize: 6,
          data: points,
        })),
      }}
    />
  );
}

function GroupCConformity({
  chart,
  names,
  steps,
}: {
  chart: ChartContext;
  names: string[];
  steps: number[];
}) {
  const { t } = useApp();
  const { batch } = chart;
  const rate = (name: string, count: number) => {
    const { successes } = batch.variants[name];
    return successes ? (100 * count) / successes : null;
  };
  const cells = names.flatMap((name, row) =>
    batch.variants[name].group_c_satisfied.conditions.flatMap((count, k) => {
      const value = rate(name, count);
      return value === null ? [] : [[k, row, value, count]];
    }),
  );
  const note = t(
    "Share of verified collisions whose two messages both satisfy each Table 2 condition, including variants whose CNF never contained it. Sample observations, not logical implications.",
    "兩份訊息皆滿足各 Table 2 條件的驗證成功碰撞佔比，含未將該條件寫入 CNF 的變體。此為樣本觀察，非邏輯蘊含。",
  );
  return (
    <>
      <Chart
        title={t("Group C conformity", "C 組條件滿足率")}
        note={note}
        exportMeta={exportMeta(chart)}
        data={{ names, steps, cells }}
        min={Math.max(620, steps.length * 27 + 180)}
        height={Math.max(220, names.length * 28 + 128)}
        option={{
          grid: { left: 130, right: 24, top: 18, bottom: 94 },
          xAxis: {
            ...cat(steps.map((_, k) => k)),
            name: t("Condition", "條件"),
            nameLocation: "middle",
            nameGap: 26,
          },
          yAxis: { ...cat(names), inverse: true },
          tooltip: {
            formatter: ({ value }: { value: number[] }) =>
              `${names[value[1]]} · Cs${steps[value[0]]} ` +
              `${t("condition", "條件")} ${value[0]}<br>` +
              `${value[3]}/${batch.variants[names[value[1]]].successes} · ` +
              `${fmt(value[2], 1)}%`,
          },
          visualMap: {
            show: true,
            min: 0,
            max: 100,
            dimension: 2,
            orient: "horizontal",
            bottom: 0,
            left: "center",
            text: ["100%", "0%"],
            textStyle: { color: css("text") },
            inRange: { color: [css("border"), css("accent")] },
          },
          series: [{ type: "heatmap", data: cells }],
        }}
      />
      <Panel
        title={t("Conformity by Table 2 step", "按 Table 2 步驟的滿足率")}
        note={t(
          "A step counts only when every condition it lists holds in both messages.",
          "該步驟所列條件在兩份訊息全數成立時才計入。",
        )}
      >
        <Table
          head={[
            t("Variant", "變體"),
            t("Verified", "驗證成功"),
            ...subsetLabels,
          ]}
        >
          {names.map((name) => {
            const v = batch.variants[name];
            return (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{v.successes}</td>
                {subsetLabels.map((label) => (
                  <td key={label}>
                    {sample(v.group_c_satisfied.steps[label], v.successes, t)}
                  </td>
                ))}
              </tr>
            );
          })}
        </Table>
        <p>{note}</p>
      </Panel>
    </>
  );
}

const registers = [..."Wabcdefgh"];
const pathSteps = Array.from({ length: 18 }, (_, t) => t);

function Deviations({
  chart,
  names,
}: {
  chart: ChartContext;
  names: string[];
}) {
  const { t } = useApp();
  const { batch } = chart;
  const [name, pick] = useState(names[0]);
  const current = names.includes(name) ? name : names[0];
  const variant = batch.variants[current];
  const cells = pathSteps.flatMap((step) =>
    registers.map((register, row) => [
      step,
      row,
      variant.deviations[register + step] ?? 0,
    ]),
  );
  const title = t("Table 1 deviations", "表 1 偏離格");
  const note = t(
    "Verified collisions deviating from the 18-step path at each of its 162 cells. Zero-based steps, with ΔW above the eight registers.",
    "各格偏離 18 步路徑的驗證成功筆數，共 162 格。步驟從 0 起算，ΔW 列於八個暫存器之上。",
  );
  const picker = (
    <div className="tools">
      <select
        aria-label={t("Variant", "變體")}
        value={current}
        onChange={(e) => pick(e.target.value)}
      >
        {names.map((item) => (
          <option key={item}>{item}</option>
        ))}
      </select>
    </div>
  );
  // Keep the picker in reach: a variant may have nothing to draw, the next one may.
  if (!variant.successes)
    return (
      <div className="followup-group">
        {picker}
        <Panel title={title + " · " + current} note={note}>
          <p>
            {t(
              "No verified collisions (0). Every run timed out.",
              "無驗證成功的碰撞（0）。所有試次皆逾時。",
            )}
          </p>
        </Panel>
      </div>
    );
  return (
    <div className="followup-group">
      {picker}
      <Chart
        title={title + " · " + current}
        note={
          note +
          (cells.some(([, , count]) => count)
            ? ""
            : t(
                " Every verified collision followed the path, so no cell deviates.",
                " 全數驗證成功的碰撞皆符合路徑，無任何格偏離。",
              )) +
          " n = " +
          variant.successes
        }
        exportMeta={exportMeta(chart)}
        data={{ variant: current, cells }}
        min={620}
        height={360}
        option={{
          grid: { left: 52, right: 24, top: 18, bottom: 94 },
          xAxis: {
            ...cat(pathSteps),
            name: t("Step", "步驟"),
            nameLocation: "middle",
            nameGap: 26,
          },
          yAxis: { ...cat(registers.map((r) => "Δ" + r)), inverse: true },
          tooltip: {
            formatter: ({ value }: { value: number[] }) =>
              `Δ${registers[value[1]]}${value[0]} · ` +
              `${value[2]}/${variant.successes}`,
          },
          visualMap: {
            show: true,
            min: 0,
            max: variant.successes,
            dimension: 2,
            orient: "horizontal",
            bottom: 0,
            left: "center",
            text: [String(variant.successes), "0"],
            textStyle: { color: css("text") },
            inRange: { color: [css("border"), css("accent")] },
          },
          series: [{ type: "heatmap", data: cells }],
        }}
      />
    </div>
  );
}

function BDecomposition({
  batch,
  steps,
}: {
  batch: FollowupBatch;
  steps: number[];
}) {
  const { t } = useApp();
  const [metric, setMetric] = useState<"par2_seconds" | "median_conflicts">(
    "par2_seconds",
  );
  const metricLabel =
    metric === "par2_seconds"
      ? t("Mean PAR2 (s)", "平均 PAR2（秒）")
      : t("Median conflicts", "衝突中位數");
  const groups = [
    {
      id: "split",
      title: t("Splitting Group B", "拆解 B 組"),
      note: t(
        "Compare Δa, Δe and their combination on the unconstrained background.",
        "在無約束背景比較 Δa、Δe 及兩者合用。",
      ),
      names: ["none", "Ba", "Be", "B"],
    },
    {
      id: "schedule",
      title: t("Adding one schedule difference", "逐一加入排程字差分"),
      note: t(
        "Add W4–W8 individually on top of B, alongside the full A+B comparison.",
        "在 B 背景逐一加入 W4–W8，並與完整 A+B 比較。",
      ),
      names: ["B", "B+W4", "B+W5", "B+W6", "B+W7", "B+W8", "A+B"],
    },
  ];
  return (
    <>
      <div
        className="tools"
        role="group"
        aria-label={t("Performance metric", "效能指標")}
      >
        {(["par2_seconds", "median_conflicts"] as const).map((key) => (
          <button
            key={key}
            aria-pressed={metric === key}
            onClick={() => setMetric(key)}
          >
            {key === "par2_seconds"
              ? "PAR2"
              : t("Median conflicts", "衝突中位數")}
          </button>
        ))}
      </div>
      {groups.map(({ id, title, note, names }) => {
        const contrasts = batch.contrasts.filter(
          (row) => names.includes(row.before) && names.includes(row.after),
        );
        const withConflictNote =
          metric === "median_conflicts" &&
          names.some((name) => batch.variants[name].statuses.TIMEOUT > 0);
        return (
          <div className="followup-group" key={id}>
            <Bars
              chart={{ batch }}
              title={
                metric === "median_conflicts"
                  ? title + " · " + metricLabel
                  : title
              }
              note={withConflictNote ? note + " " + conflictNote(t) : note}
              unit={metricLabel}
              labels={names}
              bars={[
                {
                  name: metricLabel,
                  color: css("accent"),
                  values: names.map((name) => batch.variants[name][metric]),
                },
              ]}
            />
            <Outcomes
              batch={batch}
              names={names}
              title={title + " · " + t("Outcomes", "結果")}
            />
            <Deviations chart={{ batch }} names={names} />
            <Measurements chart={{ batch }} names={names} />
            <Forest chart={{ batch }} contrasts={contrasts} />
            <Pairs chart={{ batch }} contrasts={contrasts} />
          </div>
        );
      })}
      <GroupCConformity
        chart={{ batch }}
        names={batch.variant_order}
        steps={steps}
      />
    </>
  );
}

function CContext({
  batch,
  background,
  steps,
}: {
  batch: FollowupBatch;
  background: Background;
  steps: number[];
}) {
  const { t } = useApp();
  const contrasts = batch.contrasts.filter((row) => row.before === background);
  const names = [background, ...contrasts.map((row) => row.after)];
  const chart = { batch, background };
  const note = t(
    "Cs9+Cs10 tests the two steps together. Adding that pair alone does not establish whether it is necessary within full C.",
    "Cs9+Cs10 合測兩步條件。單加這組的結果仍無法判定它在完整 C 組中是否必要。",
  );
  return (
    <>
      {background === "B" ? (
        <WDeviations batch={batch} names={names} contextNote={note} />
      ) : (
        <Bars
          chart={chart}
          note={note}
          labels={names}
          {...(background === "A"
            ? {
                title: t("Table 1 path classes", "表 1 路徑分類"),
                unit: t("Verified", "驗證成功"),
                bars: pathClasses.map((label, i) => ({
                  name: classLabel(label, t),
                  values: names.map(
                    (name) => batch.variants[name].path_classes[label],
                  ),
                  color: [css("ok"), css("accent"), css("muted")][i],
                  stack: "path",
                })),
              }
            : background === "none"
              ? {
                  title: t(
                    "Verified collisions and timeouts",
                    "驗證成功與逾時",
                  ),
                  unit: t("Trials", "試次"),
                  bars: [
                    {
                      name: t("Verified", "驗證成功"),
                      values: names.map(
                        (name) => batch.variants[name].successes,
                      ),
                      color: css("ok"),
                      stack: "trials",
                    },
                    {
                      name: t("Timeout", "逾時"),
                      values: names.map(
                        (name) => batch.variants[name].statuses.TIMEOUT,
                      ),
                      color: css("muted"),
                      stack: "trials",
                    },
                  ],
                }
              : {
                  title: t("PAR2 with A+B", "A+B 背景的 PAR2"),
                  unit: t("Mean PAR2 (s)", "平均 PAR2（秒）"),
                  bars: [
                    {
                      name: "PAR2",
                      values: names.map(
                        (name) => batch.variants[name].par2_seconds,
                      ),
                      color: css("accent"),
                    },
                  ],
                })}
        />
      )}
      <Outcomes batch={batch} names={names} title={t("Outcomes", "結果")} />
      <Deviations chart={chart} names={names} />
      <Measurements chart={chart} names={names} />
      {background !== "none" && <Forest chart={chart} contrasts={contrasts} />}
      <GroupCConformity chart={chart} names={names} steps={steps} />
      <Pairs chart={chart} contrasts={contrasts} />
    </>
  );
}

function WDeviations({
  batch,
  names,
  contextNote,
}: {
  batch: FollowupBatch;
  names: string[];
  contextNote: string;
}) {
  const { t } = useApp();
  const words = ["W4", "W5", "W6", "W7", "W8"];
  return (
    <Panel
      title={t("W4–W8 deviations", "W4–W8 偏離")}
      note={t(
        "Verified collisions with a deviation at each word, divided by the number of verified collisions.",
        "各字的偏離筆數除以限時驗證成功數。",
      )}
    >
      <Table head={[t("Variant", "變體"), ...words]}>
        {names.map((name) => {
          const v = batch.variants[name];
          return (
            <tr key={name}>
              <th scope="row">{name}</th>
              {words.map((word) => (
                <td key={word}>
                  {sample(v.deviations[word] ?? 0, v.successes, t)}
                </td>
              ))}
            </tr>
          );
        })}
      </Table>
      <p>{contextNote}</p>
    </Panel>
  );
}

function CRandom({
  batch,
  background,
  steps,
}: {
  batch: FollowupBatch;
  background: Background;
  steps: number[];
}) {
  const { t } = useApp();
  const group = batch.control_groups.find(
    (item) => item.background === background,
  )!;
  const contrasts = batch.contrasts.filter(
    (row) => row.before === group.baseline,
  );
  const chart = { batch, background };
  return (
    <>
      <Panel title={t("Matched controls", "配對隨機對照")}>
        <p>
          {t(
            "The five matched controls keep each C condition’s form and words. They use another bit index with a value or polarity compatible with the known literature collisions, which favors those solutions. The rank is descriptive.",
            "五組配對對照保留各 C 條件的形式與作用字，改用與已知文獻碰撞相容的位元索引及其值或極性，因此偏向這些解。排名僅作描述。",
          )}
        </p>
        <p>
          {group.all_timeout
            ? t(
                "All six variants timed out on every seed. Each has PAR2 of 600 s and zero verified collisions. The time limit leaves them indistinguishable.",
                "六組變體在每個種子皆逾時。每組的 PAR2 為 600 秒，驗證成功數為零。時限內無法區分。",
              )
            : t(
                `C ranks ${group.c_rank} of ${group.controls.length + 1} by mean PAR2${group.tied_count > 1 ? ` (${group.tied_count} tied)` : ""}.`,
                `依平均 PAR2，C 在 ${group.controls.length + 1} 組中排名第 ${group.c_rank}${group.tied_count > 1 ? `（${group.tied_count} 組持平）` : ""}。`,
              )}
        </p>
      </Panel>
      {!group.all_timeout && (
        <Forest chart={chart} contrasts={contrasts} highlight={group.c} />
      )}
      <Outcomes
        batch={batch}
        names={[group.baseline, group.c, ...group.controls]}
        title={
          background === "A"
            ? t("Outcomes and full-path conformity", "結果與完整路徑符合率")
            : t("Outcomes", "結果")
        }
      />
      <Deviations
        chart={chart}
        names={[group.baseline, group.c, ...group.controls]}
      />
      <Measurements
        chart={chart}
        names={[group.baseline, group.c, ...group.controls]}
      />
      <GroupCConformity
        chart={chart}
        names={[group.baseline, group.c, ...group.controls]}
        steps={steps}
      />
      <Pairs chart={chart} contrasts={contrasts} />
    </>
  );
}

function Forest({
  chart,
  contrasts,
  highlight,
}: {
  chart: ChartContext;
  contrasts: Contrast[];
  highlight?: string;
}) {
  const { t } = useApp();
  const color = (row: Contrast) =>
    css(!highlight || row.after === highlight ? "accent" : "muted");
  const renderItem: NonNullable<CustomSeriesOption["renderItem"]> = (
    _params,
    api,
  ) => {
    const index = Number(api.value(0));
    const [left, y] = api.coord([api.value(1), index]);
    const [right] = api.coord([api.value(2), index]);
    const stroke = color(contrasts[index]);
    return {
      type: "group",
      children: [
        {
          type: "line",
          shape: { x1: left, y1: y, x2: right, y2: y },
          style: { stroke, lineWidth: 2 },
        },
        ...[...new Set([left, right])].map((x) => ({
          type: "line" as const,
          shape: { x1: x, y1: y - 5, x2: x, y2: y + 5 },
          style: { stroke, lineWidth: 2 },
        })),
      ],
    };
  };
  const title = t("Paired ΔPAR2 and 95% intervals", "配對 ΔPAR2 與 95% 區間");
  return (
    <Chart
      title={title}
      exportMeta={exportMeta(chart)}
      data={contrasts}
      min={470}
      note={
        t(
          "After minus before. The dashed line marks zero, and each point represents a mean.",
          "變體減基準。虛線表示零差，各點為平均值。",
        ) +
        (highlight ? t(" Purple identifies Group C.", " 紫色代表 C 組。") : "")
      }
      height={Math.max(240, contrasts.length * 28 + 90)}
      option={{
        grid: { left: 156, right: 28, top: 20, bottom: 62 },
        xAxis: axis(t("ΔPAR2 (s)", "ΔPAR2（秒）")),
        yAxis: { ...cat(contrasts.map(contrastName)), inverse: true },
        tooltip: {
          formatter: ({ dataIndex }: { dataIndex: number }) => {
            const row = contrasts[dataIndex];
            return `${contrastName(row)}<br>${signed(row.par2_delta_mean)} s · [${row.par2_ci95.map((n) => signed(n)).join(", ")}]`;
          },
        },
        series: [
          {
            type: "custom",
            renderItem,
            silent: true,
            encode: { x: [1, 2], y: 0 },
            data: contrasts.map((row, i) => [i, ...row.par2_ci95]),
          },
          {
            type: "scatter",
            data: contrasts.map((row, i) =>
              dot([row.par2_delta_mean, i], color(row)),
            ),
            symbolSize: 7,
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

export function pairedRows(batch: FollowupBatch, contrast: Contrast) {
  const before = batch.variants[contrast.before];
  const after = batch.variants[contrast.after];
  return batch.meta.seeds.map((seed, index) => ({
    seed,
    delta: after.par2_by_seed[index] - before.par2_by_seed[index],
    before: before.status_by_seed[index],
    after: after.status_by_seed[index],
    beforePenalty: !before.success_by_seed[index],
    afterPenalty: !after.success_by_seed[index],
  }));
}

function Pairs({
  chart,
  contrasts,
}: {
  chart: ChartContext;
  contrasts: Contrast[];
}) {
  const { t } = useApp();
  const [selected, setSelected] = useState<string>();
  const current = contrasts.find((row) => contrastName(row) === selected);
  return (
    <Panel
      title={t("Paired contrasts", "配對比較")}
      note={t(
        "Select a contrast to inspect its paired seeds. Intervals use a percentile bootstrap of paired seeds (5,000 resamples, seed 256) without multiple-comparison correction.",
        "選取一組比較可查看配對種子。區間以配對種子做百分位數 bootstrap（重抽 5,000 次，種子 256），未校正多重比較。",
      )}
    >
      <Table
        head={[
          t("Before → after", "基準 → 變體"),
          t("Success Δ (pp)", "成功差（百分點）"),
          t("Mean ΔPAR2 (s)", "平均 ΔPAR2（秒）"),
          t("95% paired interval (s)", "95% 配對區間（秒）"),
          t("Lower / higher / tied", "較低／較高／持平"),
        ]}
      >
        {contrasts.map((row) => {
          const name = contrastName(row);
          return (
            <tr key={name}>
              <td>
                <button
                  aria-expanded={selected === name}
                  onClick={() =>
                    setSelected(selected === name ? undefined : name)
                  }
                >
                  {name}
                </button>
              </td>
              <td>{signed(row.success_delta_pp, 1)}</td>
              <td>{signed(row.par2_delta_mean)}</td>
              <td>[{row.par2_ci95.map((n) => signed(n)).join(", ")}]</td>
              <td>
                {row.counts.lower} / {row.counts.higher} / {row.counts.tied}
              </td>
            </tr>
          );
        })}
      </Table>
      {current && <SeedPairs chart={chart} contrast={current} />}
    </Panel>
  );
}

function SeedPairs({
  chart,
  contrast,
}: {
  chart: ChartContext;
  contrast: Contrast;
}) {
  const { t } = useApp();
  const rows = pairedRows(chart.batch, contrast);
  const name = contrastName(contrast);
  const outcome = (status: Status, penalty: boolean) =>
    status + (penalty ? t(" · penalty", " · 罰分") : "");
  return (
    <div className="followup-pair">
      <Chart
        title={t("By seed", "逐種子") + " · " + name}
        note={t(
          "Muted points include a penalty on one or both sides and represent paired cost differences.",
          "較淡的點表示至少一側有罰分，呈現配對成本差。",
        )}
        height={240}
        min={440}
        exportMeta={exportMeta(chart)}
        data={{ contrast: name, rows }}
        option={{
          xAxis: {
            ...axis(t("Seed", "種子")),
            min: rows[0].seed,
            max: rows.at(-1)!.seed,
            minInterval: 1,
          },
          yAxis: axis(t("ΔPAR2 (s)", "ΔPAR2（秒）")),
          tooltip: {
            formatter: ({ dataIndex }: { dataIndex: number }) => {
              const row = rows[dataIndex];
              return `${t("Seed", "種子")} ${row.seed} · ${signed(row.delta)} s<br>${outcome(row.before, row.beforePenalty)} → ${outcome(row.after, row.afterPenalty)}`;
            },
          },
          series: [
            {
              type: "scatter",
              symbolSize: 7,
              data: rows.map((row) =>
                dot(
                  [row.seed, row.delta],
                  css(
                    row.beforePenalty || row.afterPenalty ? "muted" : "accent",
                  ),
                ),
              ),
              markLine: {
                symbol: "none",
                silent: true,
                label: { show: false },
                lineStyle: { color: css("muted"), type: "dashed" },
                data: [{ yAxis: 0 }],
              },
            },
          ],
        }}
      />
      <Table
        head={[
          t("Seed", "種子"),
          contrast.before,
          contrast.after,
          t("ΔPAR2 (s)", "ΔPAR2（秒）"),
        ]}
      >
        {rows.map((row) => (
          <tr key={row.seed}>
            <th scope="row">{row.seed}</th>
            <td>{outcome(row.before, row.beforePenalty)}</td>
            <td>{outcome(row.after, row.afterPenalty)}</td>
            <td>{signed(row.delta)}</td>
          </tr>
        ))}
      </Table>
    </div>
  );
}
