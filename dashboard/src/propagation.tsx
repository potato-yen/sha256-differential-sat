import { useState } from "react";
import { Chart, axis, cat } from "./chart";
import { Load, Panel, Table, css, fmt, github, useApp, type Translate } from "./shared";
import {
  BreakableName,
  compactNum,
  wrapAxisLabel,
  type PropagationData,
  type TargetState,
} from "./round2_types";

const sourceRoot = github + "/blob/main/docs/";
const ALIASES: Record<string, string> = {
  "B+Cs4+Cs5+Cs6+Cs7+Cs8": "B+C\\Cs9+Cs10",
};
const shortName = (v: string) => ALIASES[v] ?? v;

function exportMeta(section: string) {
  return {
    prefix: `round2-propagation-${section}`,
    meta: { scope: "round2", study: "propagation", section },
  };
}

function stateCode(st: TargetState): number {
  if (st.direct === "fixed_true") return 3;
  if (st.direct === "fixed_false") return 4;
  if (st.direct === "eliminated_via_repr") {
    if (st.resolved === "fixed_true") return 2;
    if (st.resolved === "fixed_false") return 5;
    return 1; // repr -> unfixed
  }
  if (st.direct === "eliminated_bve") return 6;
  return 0; // unfixed
}

function StateBadge({
  state,
  t,
}: {
  state: TargetState | string;
  t: Translate;
}) {
  if (typeof state === "string") {
    const tone =
      state === "fixed_true"
        ? "badge-ok"
        : state === "fixed_false"
          ? "badge-err"
          : "badge-muted";
    const text =
      state === "fixed_true"
        ? t("Fixed true", "固定為 1")
        : state === "fixed_false"
          ? t("Fixed false", "固定為 0")
          : t("Unfixed", "未固定");
    return <span className={`badge ${tone}`}>{text}</span>;
  }
  if (state.direct === "fixed_true")
    return <span className="badge badge-ok">{t("Fixed true", "固定為 1")}</span>;
  if (state.direct === "fixed_false")
    return <span className="badge badge-err">{t("Fixed false", "固定為 0")}</span>;
  if (state.direct === "eliminated_via_repr") {
    const resolvedTone =
      state.resolved === "fixed_true"
        ? "badge-repr-ok"
        : state.resolved === "fixed_false"
          ? "badge-err"
          : "badge-repr";
    const resolvedLabel =
      state.resolved === "fixed_true"
        ? t("fixed true", "固定為 1")
        : state.resolved === "fixed_false"
          ? t("fixed false", "固定為 0")
          : t("unfixed", "未固定");
    return (
      <span
        className={`badge ${resolvedTone}`}
        title={`direct: eliminated_via_repr (repr ${state.repr}) → resolved: ${state.resolved}`}
      >
        repr {state.repr} → {resolvedLabel}
      </span>
    );
  }
  if (state.direct === "eliminated_bve")
    return (
      <span className="badge badge-warn">
        {t("Eliminated (BVE)", "BVE 消除")}
      </span>
    );
  return <span className="badge badge-muted">{t("Unfixed", "未固定")}</span>;
}

export function Propagation() {
  const { t } = useApp();
  const [selectedStage3Variant, setSelectedStage3Variant] = useState("B");
  const [selectedStage2Target, setSelectedStage2Target] = useState("M1.e8[31]");

  return (
    <Load<PropagationData> paths={["round2/propagation"]}>
      {(data) => {
        const { meta, gates, stage1, stage2, stage3 } = data;
        const coreTargets = meta.core_targets;
        const configLabels: Record<string, [string, string]> = {
          "substitute-only": ["Substitute only", "僅 Substitute"],
          "congruence-only": ["Congruence only", "僅 Congruence"],
          "backbone-only": ["Backbone only", "僅 Backbone"],
          "sweep-only": ["Sweep only", "僅 Sweep"],
          default: ["Default preprocess", "預設初始預處理"],
          sweepcomplete: [
            "Complete sweeping (diagnostic)",
            "無上限 Sweeping（診斷條件）",
          ],
        };

        const s3Variants = stage3.variants;
        const activeStage2Target = coreTargets.includes(selectedStage2Target)
          ? selectedStage2Target
          : coreTargets[0];
        const s3B = stage3.by_variant["B"] ?? stage3.by_variant[s3Variants[0]];
        const s3E8 = s3B.distinct_pairs["e8[31]"];
        const s3E9 = s3B.distinct_pairs["e9[31]"];
        // repr_var is 0 unless the probe eliminated the M2 literal into an M1
        // representative, so take the first seed that really has one; a variant
        // that fixes both targets directly has none to name.
        const sharedRepr = (pair: { per_seed: { shared_repr: boolean; repr_var: number }[] }) =>
          pair.per_seed.find((s) => s.shared_repr && s.repr_var > 0)?.repr_var ?? null;
        const reprLabel = (value: number | null) => (value === null ? "—" : String(value));
        const e8Repr = sharedRepr(s3E8);
        const e9Repr = sharedRepr(s3E9);
        const stageSummaryRows = [
          {
            stage: t("Stage 1 · Pure BCP", "Stage 1 · 純單元傳播 (BCP)"),
            scope: t("Unit propagation fixpoint only (decisions = 0)", "純布林單元傳播固定點（decisions = 0）"),
            diagnostic: false,
            states: coreTargets.map((tgt) => ({
              direct: stage1["B"].core_targets[tgt],
              repr: 0,
              resolved: stage1["B"].core_targets[tgt],
            })),
            note: t(
              `${stage1["B"].fixed_variables} fixed vars overall; 0/4 core targets fixed.`,
              `共固定 ${stage1["B"].fixed_variables} 個變數；4 個核心目標皆未固定。`,
            ),
          },
          {
            stage: t("Stage 2 · Default Initial Preprocessing", "Stage 2 · 預設初始預處理"),
            scope: t("congruence + backbone + sweep + substitute + factor (decisions = 0)", "congruence + backbone + sweep + substitute + factor（decisions = 0）"),
            diagnostic: false,
            states: coreTargets.map((tgt) => stage2.default["B"].core_states[tgt]),
            note: t(
              `units=${stage2.default["B"].counters.units}, substituted=${stage2.default["B"].counters.substituted}, sweep_units=0. M2 literals merge into M1 representatives (${reprLabel(e8Repr)}, ${reprLabel(e9Repr)}), still unfixed.`,
              `units=${stage2.default["B"].counters.units}、substituted=${stage2.default["B"].counters.substituted}、sweep_units=0。M2 變數已合併至 M1 代表元（${reprLabel(e8Repr)}、${reprLabel(e9Repr)}），但代表元本身仍未固定。`,
            ),
          },
          {
            stage: t("Stage 2 · Complete Sweeping (Non-default diagnostic)", "Stage 2 · 無上限 Sweeping（非預設診斷條件）"),
            scope: t("Default preprocessing + --sweepcomplete=1 (decisions = 0)", "預設預處理 + --sweepcomplete=1（decisions = 0）"),
            diagnostic: true,
            states: coreTargets.map(
              (tgt) => stage2.configurations["B"]["sweepcomplete"].core_states[tgt],
            ),
            note: t(
              `sweep_units jumps from 0 → ${stage2.configurations["B"]["sweepcomplete"].counters.sweep_units}; all 4 core targets become fixed_true (M2 via repr ${reprLabel(e8Repr)}/${reprLabel(e9Repr)}).`,
              `sweep_units 由 0 增至 ${stage2.configurations["B"]["sweepcomplete"].counters.sweep_units}；全部 4 個核心目標皆固定為 1（M2 經由代表元 ${reprLabel(e8Repr)}/${reprLabel(e9Repr)} 解析為固定為 1）。`,
            ),
          },
          {
            stage: t("Stage 3 · Default Search & Inprocessing", "Stage 3 · 預設搜尋與 Inprocessing"),
            scope: t(
              `Full default Kissat search across ${stage3.seeds.length} seeds (${stage3.seeds[0]}–${stage3.seeds.at(-1)}, all SAT)`,
              `完整預設搜尋 ${stage3.seeds.length} seeds（${stage3.seeds[0]}–${stage3.seeds.at(-1)}，全數 SAT）`,
            ),
            diagnostic: false,
            states: null,
            note: t(
              `e8[31] pair fixed at level 0 in only ${s3E8.fixed_seeds}/${s3E8.total_seeds} seeds (probing @ ${s3E8.conflicts_median?.toLocaleString("en-US") ?? "—"} conflicts); e9[31] pair in ${s3E9.fixed_seeds}/${s3E9.total_seeds} seeds.`,
              `e8[31] 等價對僅在 ${s3E8.fixed_seeds}/${s3E8.total_seeds} 個種子於 level 0 固定（probing @ ${s3E8.conflicts_median?.toLocaleString("en-US") ?? "—"} 次衝突）；e9[31] 等價對為 ${s3E9.fixed_seeds}/${s3E9.total_seeds}。`,
            ),
          },
        ];

        // 5.2 Heatmap data: variant × preprocessing configuration for selected core target
        const cfgVariants = stage2.config_variants;
        const cfgOrder = stage2.config_order;
        const heatCells = cfgVariants.flatMap((v, row) =>
          cfgOrder.map((cfg, col) => {
            const entry = stage2.configurations[v][cfg];
            const st = entry.core_states[activeStage2Target];
            return {
              value: [col, row, stateCode(st)],
              variant: v,
              config: cfg,
              state: st,
              counters: entry.counters,
            };
          }),
        );
        const presentCodes = new Set(heatCells.map((c) => c.value[2]));
        const allPieces = [
          { value: 0, label: t("Unfixed", "未固定"), color: css("border") },
          { value: 1, label: t("Repr→?", "代表元→?"), color: css("c100") },
          { value: 2, label: t("Repr→1", "代表元→1"), color: css("accent") },
          { value: 3, label: t("Fixed 1", "固定為 1"), color: css("ok") },
          { value: 4, label: t("Fixed 0", "固定為 0"), color: css("error") },
          { value: 5, label: t("Repr→0", "代表元→0"), color: css("error") },
          { value: 6, label: t("BVE elim", "BVE 消除"), color: css("c111") },
        ];
        const visualPieces = allPieces.filter(
          (p) => p.value <= 3 || presentCodes.has(p.value),
        );

        // 5.3 Stage 3 deduplicated event plot data
        const pairCategories = s3Variants.flatMap((v) => [
          `${shortName(v)} · e8[31]`,
          `${shortName(v)} · e9[31]`,
        ]);
        const wrappedPairCategories = pairCategories.map((label) =>
          wrapAxisLabel(label),
        );
        const probingPoints: [number, number, number, string, number][] = [];
        const stablePoints: [number, number, number, string, number][] = [];
        const fixedCounts: number[] = [];
        const unfixedCounts: number[] = [];

        s3Variants.forEach((v, vi) => {
          (["e8[31]", "e9[31]"] as const).forEach((stepKey, si) => {
            const catIdx = vi * 2 + si;
            const pair = stage3.by_variant[v].distinct_pairs[stepKey];
            fixedCounts.push(pair.fixed_seeds);
            unfixedCounts.push(pair.total_seeds - pair.fixed_seeds);
            for (const row of pair.per_seed) {
              if (!row.fixed || !row.event) continue;
              const pt: [number, number, number, string, number] = [
                row.event.conflicts,
                catIdx,
                row.seed,
                row.event.phase,
                row.event.via,
              ];
              if (row.event.phase === "stable") stablePoints.push(pt);
              else probingPoints.push(pt);
            }
          });
        });

        const currentS3 =
          stage3.by_variant[selectedStage3Variant] ??
          stage3.by_variant[s3Variants[0]];

        return (
          <>
            <Panel
              title={t(
                "5.1 Level-0 Propagation Overview (Round 2 · P3 Mechanism Probe)",
                "5.1 Level-0 傳播總覽（第二輪 · P3 機制探針）",
              )}
            >
              <div className="stats">
                <div>
                  <small>{t("Tool validation gates", "工具驗收閘門")}</small>
                  <strong>
                    {Object.values(gates.verdicts).filter(Boolean).length} /{" "}
                    {Object.keys(gates.verdicts).length}
                  </strong>
                </div>
                <div>
                  <small>{t("Tested CNF variants", "受測 CNF 變體")}</small>
                  <strong>{meta.variants.length}</strong>
                </div>
                <div>
                  <small>{t("Stage 2 configs (sensitivity)", "Stage 2 敏感度設定")}</small>
                  <strong>{meta.stage2_configurations.length}</strong>
                </div>
                <div>
                  <small>{t("Stage 3 search probes", "Stage 3 搜尋探針試次")}</small>
                  <strong>
                    {s3Variants.length} × {stage3.seeds.length}
                  </strong>
                </div>
              </div>

              <div className="callout callout-ok" role="note">
                <strong>
                  {t(
                    "Key mechanism evidence on Group B (e8[31], e9[31])",
                    "B 組核心機制證據（e8[31]、e9[31]）",
                  )}
                </strong>
                <p>
                  {t(
                    "Proposition 2 proves that M1/M2 e8[31]=1 and e9[31]=1 follow algebraically from B (zero pruning). Yet Kissat 4.0.4 does NOT derive them under Pure BCP (Stage 1) or default initial preprocessing (Stage 2 default, where M2 literals are substituted by M1 representatives 6140/6709 that remain unfixed), and fixes them at level 0 during default search in only 1/20 seeds for e8[31] and 0/20 for e9[31]. Lifting the sweeping effort cap (--sweepcomplete=1, non-default diagnostic) fixes all 4 core targets immediately (327 sweep units) without a single decision.",
                    "命題 2 已從代數證明 M1/M2 的 e8[31]=1 與 e9[31]=1 必然由 B 蘊含（零剪枝）。然而實測顯示 Kissat 4.0.4 在 Pure BCP（Stage 1）與預設初始預處理（Stage 2 default，M2 雖已合併至代表元 6140/6709 但代表元仍未固定）下皆未將其固定，在預設搜尋（Stage 3）20 個種子中也僅分別固定 1/20（e8[31]）與 0/20（e9[31]）。一旦解除 sweeping effort 上限（--sweepcomplete=1，非預設診斷條件），無須任何搜尋決策即可固定全部 4 個核心目標（327 個 sweep units）。",
                  )}
                </p>
              </div>

              <Table
                head={[
                  t("Reasoning stage (Variant B)", "推理階段（變體 B）"),
                  "M1.e8[31]",
                  "M2.e8[31]",
                  "M1.e9[31]",
                  "M2.e9[31]",
                  t("Observed behavior", "實測行為摘要"),
                ]}
              >
                {stageSummaryRows.map((row) => (
                  <tr
                    key={row.stage}
                    className={row.diagnostic ? "row-highlight" : undefined}
                  >
                    <th scope="row">
                      <strong>{row.stage}</strong>
                      {row.diagnostic && (
                        <>
                          {" "}
                          <span className="badge badge-warn">
                            {t("Non-default diagnostic", "非預設診斷條件")}
                          </span>
                        </>
                      )}
                      <small className="sub-text">{row.scope}</small>
                    </th>
                    {row.states ? (
                      row.states.map((st, idx) => (
                        <td key={idx}>
                          <StateBadge state={st} t={t} />
                        </td>
                      ))
                    ) : (
                      <>
                        <td>
                          <span
                            className={`badge ${s3E8.fixed_seeds > 0 ? "badge-accent" : "badge-muted"}`}
                          >
                            {s3E8.fixed_seeds} / {s3E8.total_seeds} SAT
                          </span>
                        </td>
                        <td>
                          <span className="badge badge-repr">
                            repr {reprLabel(e8Repr)} · {s3E8.fixed_seeds}/{s3E8.total_seeds}
                          </span>
                        </td>
                        <td>
                          <span
                            className={`badge ${s3E9.fixed_seeds > 0 ? "badge-accent" : "badge-muted"}`}
                          >
                            {s3E9.fixed_seeds} / {s3E9.total_seeds} SAT
                          </span>
                        </td>
                        <td>
                          <span className="badge badge-repr">
                            repr {reprLabel(e9Repr)} · {s3E9.fixed_seeds}/{s3E9.total_seeds}
                          </span>
                        </td>
                      </>
                    )}
                    <td className="wrap-cell">{row.note}</td>
                  </tr>
                ))}
              </Table>
            </Panel>

            {/* 5.2 Preprocessing & Effort Sensitivity */}
            <div className="section-head">
              <h2>
                {t(
                  "5.2 Preprocessing Sub-switches & Sweeping Effort Sensitivity (Stage 2)",
                  "5.2 預處理子開關與 Sweeping Effort 敏感度（Stage 2）",
                )}
              </h2>
              <div
                className="tools"
                role="group"
                aria-label={t("Core target", "核心目標")}
              >
                {coreTargets.map((tgt) => (
                  <button
                    key={tgt}
                    aria-pressed={activeStage2Target === tgt}
                    onClick={() => setSelectedStage2Target(tgt)}
                  >
                    {tgt}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid">
              <Chart
                title={
                  t("Variant × Preprocessing State · ", "變體 × 預處理狀態 · ") +
                  activeStage2Target
                }
                note={t(
                  "Distinct colours preserve direct vs representative-substituted states (eliminated_via_repr is never conflated with unfixed). Only non-default sweepcomplete fixes all 4 core targets across B, B+W9+W10 and A+B.",
                  "以不同狀態色清楚區分直接狀態與代表元替換狀態（eliminated_via_repr 絕不與未固定混同）。僅非預設之 sweepcomplete 在 B、B+W9+W10 與 A+B 三組皆固定全部 4 個核心目標。",
                )}
                exportMeta={exportMeta(`stage2-heatmap-${activeStage2Target}`)}
                data={heatCells}
                min={520}
                height={300}
                option={{
                  grid: { left: 100, right: 24, top: 24, bottom: 96 },
                  xAxis: {
                    ...cat(
                      cfgOrder.map((c) =>
                        c === "sweepcomplete" ? "sweepcomplete*" : c,
                      ),
                    ),
                    axisLabel: { interval: 0, rotate: 20 },
                  },
                  yAxis: { ...cat(cfgVariants), inverse: true },
                  tooltip: {
                    formatter: (p: { data: (typeof heatCells)[number] }) => {
                      const d = p.data;
                      const st = d.state;
                      const stateStr =
                        st.direct === "eliminated_via_repr"
                          ? `eliminated_via_repr (repr ${st.repr}) → ${st.resolved}`
                          : st.direct;
                      return (
                        `<strong>${d.variant} · ${d.config}</strong><br>` +
                        `${activeStage2Target}: <code>${stateStr}</code><br>` +
                        `units: ${d.counters.units} · substituted: ${d.counters.substituted}<br>` +
                        `congruent: ${d.counters.congruent} · sweep_units: ${d.counters.sweep_units}`
                      );
                    },
                  },
                  visualMap: {
                    type: "piecewise",
                    orient: "horizontal",
                    bottom: 0,
                    left: "center",
                    itemGap: 8,
                    itemWidth: 12,
                    textStyle: { color: css("text"), fontSize: 10 },
                    dimension: 2,
                    pieces: visualPieces,
                  },
                  series: [
                    {
                      type: "heatmap",
                      data: heatCells.map((cell) => ({
                        ...cell,
                        label: {
                          show: true,
                          fontSize: 11,
                          color:
                            cell.value[2] >= 2 ? css("canvas") : css("text"),
                          formatter: () =>
                            cell.state.direct === "eliminated_via_repr"
                              ? cell.state.resolved === "fixed_true"
                                ? "repr→1"
                                : cell.state.resolved === "fixed_false"
                                  ? "repr→0"
                                  : "repr→?"
                              : cell.state.direct === "fixed_true"
                                ? "1"
                                : cell.state.direct === "fixed_false"
                                  ? "0"
                                  : cell.state.direct === "eliminated_bve"
                                    ? "BVE"
                                    : "?",
                        },
                      })),
                    },
                  ],
                }}
              />

              <Chart
                title={t(
                  "Preprocessing activity: units, substituted & sweep_units",
                  "預處理推理量：units、substituted 與 sweep_units",
                )}
                note={t(
                  "Comparing default preprocessing against non-default complete sweeping (--sweepcomplete=1) on B, B+W9+W10 and A+B (zero decisions).",
                  "比較 B、B+W9+W10 與 A+B 在預設預處理與無上限 Sweeping（--sweepcomplete=1）下的推理計數（零搜尋決策）。",
                )}
                exportMeta={exportMeta("stage2-counters")}
                min={460}
                height={300}
                option={{
                  grid: { top: 44, bottom: 56, left: 60, right: 20 },
                  xAxis: cat(
                    cfgVariants.flatMap((v) => {
                      const shortV = v === "B+W9+W10" ? "B+W9,10" : v;
                      return [`${shortV}\ndefault`, `${shortV}\nsweep*`];
                    }),
                  ),
                  yAxis: axis(t("Count", "計數")),
                  tooltip: { trigger: "axis" },
                  series: [
                    {
                      name: "units",
                      type: "bar",
                      barMaxWidth: 22,
                      itemStyle: { color: css("accent") },
                      data: cfgVariants.flatMap((v) => [
                        stage2.configurations[v]["default"].counters.units,
                        stage2.configurations[v]["sweepcomplete"].counters.units,
                      ]),
                    },
                    {
                      name: "sweep_units",
                      type: "bar",
                      barMaxWidth: 22,
                      itemStyle: { color: css("ok") },
                      label: {
                        show: true,
                        position: "top",
                        fontSize: 10,
                        color: css("text"),
                      },
                      data: cfgVariants.flatMap((v) => [
                        stage2.configurations[v]["default"].counters.sweep_units,
                        stage2.configurations[v]["sweepcomplete"].counters
                          .sweep_units,
                      ]),
                    },
                  ],
                }}
              />
            </div>

            <Panel
              title={t(
                "Stage 2 detailed matrix: all 9 variants (default) & 6 sub-switch configs",
                "Stage 2 詳細狀態表：全部 9 變體（預設）與 6 種預處理子開關",
              )}
              note={t(
                "No search (decisions = 0, conflicts = 0) verified on every row. Notice B+W9+W10 also remains unfixed under default preprocessing, pointing to effort limits in local sweeping rather than schedule backward propagation alone.",
                "每列皆確認零搜尋（decisions = 0、conflicts = 0）。注意即使直接給定 B+W9+W10，預設預處理下核心目標依然未固定，直至 sweepcomplete 才固定。",
              )}
            >
              <Table
                head={[
                  t("Variant", "變體"),
                  "units",
                  "substituted",
                  "congruent",
                  "sweep_units",
                  ...coreTargets,
                ]}
              >
                {meta.variants.map((v) => {
                  const row = stage2.default[v];
                  return (
                    <tr key={v}>
                      <th scope="row">
                        <strong>{shortName(v)}</strong>
                        {shortName(v) !== v && (
                          <small className="sub-mono">
                            <BreakableName name={v} />
                          </small>
                        )}
                      </th>
                      <td>{row.counters.units}</td>
                      <td>{row.counters.substituted}</td>
                      <td>{row.counters.congruent}</td>
                      <td>{row.counters.sweep_units}</td>
                      {coreTargets.map((tgt) => (
                        <td key={tgt}>
                          <StateBadge state={row.core_states[tgt]} t={t} />
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </Table>

              <details>
                <summary>
                  {t(
                    "Expand Stage 2 sub-switch sensitivity table (18 rows) & Stage 1 Pure BCP table (9 variants)",
                    "展開 Stage 2 預處理子開關敏感度全表（18 列）與 Stage 1 Pure BCP 表（9 變體）",
                  )}
                </summary>
                <div className="details-body">
                  <h3>
                    {t(
                      "Stage 2 sub-switch & effort sensitivity (B, B+W9+W10, A+B)",
                      "Stage 2 子開關與 effort 敏感度（B、B+W9+W10、A+B）",
                    )}
                  </h3>
                  <Table
                    head={[
                      t("Variant", "變體"),
                      t("Configuration", "設定"),
                      "units",
                      "substituted",
                      "congruent",
                      "sweep_units",
                      ...coreTargets,
                    ]}
                  >
                    {cfgVariants.flatMap((v) =>
                      cfgOrder.map((cfg) => {
                        const row = stage2.configurations[v][cfg];
                        return (
                          <tr
                            key={`${v}-${cfg}`}
                            className={
                              cfg === "sweepcomplete" ? "row-highlight" : undefined
                            }
                          >
                            <th scope="row">{v}</th>
                            <td>
                              {t(configLabels[cfg][0], configLabels[cfg][1])}
                            </td>
                            <td>{row.counters.units}</td>
                            <td>{row.counters.substituted}</td>
                            <td>{row.counters.congruent}</td>
                            <td>{row.counters.sweep_units}</td>
                            {coreTargets.map((tgt) => (
                              <td key={tgt}>
                                <StateBadge state={row.core_states[tgt]} t={t} />
                              </td>
                            ))}
                          </tr>
                        );
                      }),
                    )}
                  </Table>

                  <h3>
                    {t(
                      "Stage 1 · Pure BCP fixpoint (Python BCP = Kissat Probe --preprocess=0)",
                      "Stage 1 · 純 BCP 固定點（Python BCP = Kissat Probe --preprocess=0）",
                    )}
                  </h3>
                  <p>
                    {t(
                      "All 11 Proposition 2 chain words (W0..W2, W9..W10, W12..W17) have 0/0/0 bits fixed in Stage 1 across every variant.",
                      "全部 11 個命題 2 鏈排程字（W0..W2、W9..W10、W12..W17）在各變體之 Stage 1 皆為 0/0/0 位元固定。",
                    )}
                  </p>
                  <Table
                    head={[
                      t("Variant", "變體"),
                      t("Clauses", "子句數"),
                      t("Input units", "輸入單位"),
                      t("Fixed vars", "固定變數"),
                      ...coreTargets,
                    ]}
                  >
                    {meta.variants.map((v) => {
                      const s1 = stage1[v];
                      return (
                        <tr key={v}>
                          <th scope="row">{shortName(v)}</th>
                          <td>{s1.nclauses.toLocaleString("en-US")}</td>
                          <td>{s1.input_units}</td>
                          <td>{s1.fixed_variables}</td>
                          {coreTargets.map((tgt) => (
                            <td key={tgt}>
                              <StateBadge state={s1.core_targets[tgt]} t={t} />
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </Table>
                </div>
              </details>
            </Panel>

            {/* 5.3 Search-stage Events */}
            <div className="section-head">
              <h2>
                {t(
                  "5.3 Search-Stage Level-0 Fixing Events (Stage 3 · 20 seeds)",
                  "5.3 搜尋期間 Level-0 固定事件（Stage 3 · 20 seeds）",
                )}
              </h2>
            </div>

            <div className="grid">
              <Chart
                title={t(
                  "Deduplicated search-stage level-0 fixings (of 20 SAT seeds)",
                  "去重複後搜尋期 Level-0 固定比例（共 20 個 SAT 種子）",
                )}
                note={t(
                  "M1 and M2 share one equivalence representative per target (6140 for e8[31], 6709 for e9[31]), so co-fixing M1/M2 is counted as 1 search event, not 2. Unfixed-at-SAT seeds are explicitly shown.",
                  "M1 與 M2 共用同一個等價代表元（e8[31] 為 6140、e9[31] 為 6709），因此共同固定僅計為 1 次搜尋事件，不重複計數。直到 SAT 仍未固定之種子明確分色顯示。",
                )}
                exportMeta={exportMeta("stage3-rates")}
                min={460}
                height={340}
                option={{
                  grid: { left: 132, right: 24, top: 42, bottom: 50 },
                  xAxis: { ...axis(t("Seeds (out of 20)", "種子數（共 20）")), min: 0, max: 20 },
                  yAxis: {
                    ...cat(wrappedPairCategories),
                    inverse: true,
                    axisLabel: { interval: 0, lineHeight: 14 },
                  },
                  tooltip: { trigger: "axis" },
                  series: [
                    {
                      name: t("Fixed at level 0 during search", "搜尋期間於 Level 0 固定"),
                      type: "bar",
                      stack: "s3",
                      barMaxWidth: 20,
                      itemStyle: { color: css("ok") },
                      data: fixedCounts,
                    },
                    {
                      name: t("Unfixed until SAT", "直到 SAT 皆未於 Level 0 固定"),
                      type: "bar",
                      stack: "s3",
                      barMaxWidth: 20,
                      itemStyle: { color: css("border") },
                      data: unfixedCounts,
                    },
                  ],
                }}
              />

              <Chart
                title={t(
                  "Conflicts at first level-0 fixing (observed fixing events only)",
                  "首次於 Level 0 固定時之衝突數（僅含已觀測固定事件）",
                )}
                note={t(
                  "Each point is one deduplicated pair fixing event, coloured by trigger phase (probing vs stable). Seeds that remained unfixed until SAT are NOT plotted at 0 conflicts — see left chart & table.",
                  "每個點代表一次去重複後的等價對固定事件，依觸發階段（probing vs stable）分色。直到 SAT 未固定之種子絕不以 0 衝突繪製，請對照左圖與下表。",
                )}
                exportMeta={exportMeta("stage3-events")}
                min={460}
                height={340}
                option={{
                  grid: { left: 132, right: 24, top: 42, bottom: 52 },
                  xAxis: {
                    ...axis(t("Conflicts at first level-0 fixing", "首次固定時衝突數")),
                    min: 0,
                    axisLabel: { formatter: (v: number) => compactNum(v) },
                  },
                  yAxis: {
                    ...cat(wrappedPairCategories),
                    inverse: true,
                    axisLabel: { interval: 0, lineHeight: 14 },
                  },
                  tooltip: {
                    formatter: ({ value }: { value: [number, number, number, string, number] }) =>
                      `<strong>${pairCategories[value[1]]}</strong><br>` +
                      `${t("Seed", "種子")} ${value[2]} · ${t("phase", "階段")}: <code>${value[3]}</code><br>` +
                      `${t("Conflicts", "衝突數")}: ${value[0].toLocaleString("en-US")} · via repr ${value[4]}`,
                  },
                  series: [
                    {
                      name: "probing",
                      type: "scatter",
                      symbolSize: 10,
                      itemStyle: { color: css("accent") },
                      data: probingPoints,
                    },
                    {
                      name: "stable",
                      type: "scatter",
                      symbol: "diamond",
                      symbolSize: 11,
                      itemStyle: { color: css("ok") },
                      data: stablePoints,
                    },
                  ],
                }}
              />
            </div>

            <Panel
              title={t(
                "Stage 3 summary & per-seed event explorer (20 seeds, 201–220)",
                "Stage 3 統計摘要與逐種子事件檢視（20 seeds，201–220）",
              )}
              note={t(
                "Probe conflict/decision counters are diagnostics only and must not be mixed with formal timing benchmarks. Co-fixing M1/M2 via one representative counts once per seed.",
                "Probe 計數僅作機制診斷，絕不與正式效能實驗混比。M1/M2 透過同一代表元共同固定於每種子僅計 1 次事件。",
              )}
            >
              <Table
                head={[
                  t("Variant", "變體"),
                  t("Target pair (shared repr)", "目標等價對（共用代表元）"),
                  t("Fixed at L0", "L0 固定比例"),
                  t("Unfixed at SAT", "SAT 時未固定"),
                  t("Trigger phases", "觸發階段"),
                  t("Conflicts min / med / max", "衝突數 最小／中位／最大"),
                ]}
              >
                {s3Variants.flatMap((v) =>
                  (["e8[31]", "e9[31]"] as const).map((stepKey) => {
                    const pair = stage3.by_variant[v].distinct_pairs[stepKey];
                    // Per variant, from the data. repr_var is 0 unless the probe
                    // really eliminated the M2 literal into an M1 representative
                    // (shared_repr), so a variant that fixes both targets directly
                    // has no shared representative to name. Seeds that resolve to
                    // different representatives are listed, never collapsed.
                    const reprVars = [
                      ...new Set(
                        pair.per_seed
                          .filter((s) => s.shared_repr && s.repr_var > 0)
                          .map((s) => s.repr_var),
                      ),
                    ];
                    const repr = reprVars.length ? reprVars.join(" / ") : "—";
                    const phaseStr =
                      Object.entries(pair.phases)
                        .map(([ph, n]) => `${ph}: ${n}`)
                        .join(", ") || "—";
                    const spread =
                      pair.conflicts_min == null
                        ? "—"
                        : `${pair.conflicts_min.toLocaleString("en-US")} / ${fmt(pair.conflicts_median, 1)} / ${pair.conflicts_max!.toLocaleString("en-US")}`;
                    return (
                      <tr key={`${v}-${stepKey}`}>
                        <th scope="row">{shortName(v)}</th>
                        <td>
                          {stepKey} <small className="inline-muted">(repr {repr})</small>
                        </td>
                        <td>
                          <span
                            className={`badge ${pair.fixed_seeds > 0 ? "badge-ok" : "badge-muted"}`}
                          >
                            {pair.fixed_seeds} / {pair.total_seeds}
                          </span>
                        </td>
                        <td>
                          {pair.total_seeds - pair.fixed_seeds} / {pair.total_seeds}
                        </td>
                        <td>{phaseStr}</td>
                        <td>{spread}</td>
                      </tr>
                    );
                  }),
                )}
              </Table>

              <details>
                <summary>
                  {t(
                    "Inspect per-seed Stage 3 records (20 seeds per variant)",
                    "展開 Stage 3 逐種子紀錄（每變體 20 個種子）",
                  )}
                </summary>
                <div className="details-body">
                  <div className="tools" role="group" aria-label={t("Stage 3 variant", "Stage 3 變體")}>
                    {s3Variants.map((v) => (
                      <button
                        key={v}
                        aria-pressed={selectedStage3Variant === v}
                        onClick={() => setSelectedStage3Variant(v)}
                      >
                        {shortName(v)}
                      </button>
                    ))}
                  </div>
                  <Table
                    head={[
                      t("Seed", "種子"),
                      t("Status", "狀態"),
                      t("Total conflicts", "總衝突數"),
                      `e8[31] (repr ${reprLabel(sharedRepr(currentS3.distinct_pairs["e8[31]"]))})`,
                      `e9[31] (repr ${reprLabel(sharedRepr(currentS3.distinct_pairs["e9[31]"]))})`,
                      t("Final M1.e8 / M2.e8", "最終 M1.e8 / M2.e8"),
                      t("Final M1.e9 / M2.e9", "最終 M1.e9 / M2.e9"),
                    ]}
                  >
                    {currentS3.runs.map((r) => {
                      const e8 = r.first["M1.e8[31]"];
                      const e9 = r.first["M1.e9[31]"];
                      return (
                        <tr key={r.seed}>
                          <th scope="row">{r.seed}</th>
                          <td>{r.status}</td>
                          <td>{r.total_conflicts?.toLocaleString("en-US") ?? "—"}</td>
                          <td>
                            {e8 ? (
                              <span className="badge badge-ok">
                                {e8.phase} @ {e8.conflicts.toLocaleString("en-US")}
                              </span>
                            ) : (
                              <span className="badge badge-muted">
                                {t("unfixed at SAT", "SAT 時未固定")}
                              </span>
                            )}
                          </td>
                          <td>
                            {e9 ? (
                              <span className="badge badge-ok">
                                {e9.phase} @ {e9.conflicts.toLocaleString("en-US")}
                              </span>
                            ) : (
                              <span className="badge badge-muted">
                                {t("unfixed at SAT", "SAT 時未固定")}
                              </span>
                            )}
                          </td>
                          <td>
                            <StateBadge state={r.final["M1.e8[31]"]} t={t} />{" "}
                            <StateBadge state={r.final["M2.e8[31]"]} t={t} />
                          </td>
                          <td>
                            <StateBadge state={r.final["M1.e9[31]"]} t={t} />{" "}
                            <StateBadge state={r.final["M2.e9[31]"]} t={t} />
                          </td>
                        </tr>
                      );
                    })}
                  </Table>
                </div>
              </details>
            </Panel>

            {/* 5.4 Tool Validation & Interpretation */}
            <Panel
              title={t(
                "5.4 Tool Validation Gates & Methodological Boundaries",
                "5.4 工具驗收閘門與機制解讀邊界",
              )}
              note={t(
                "Probe correctness rests on independent synthetic controls (tests/test_level0.py) and the four runtime gates below; all 18-step SHA-256 outputs are purely observational.",
                "探針正確性建立於人工合成對照（tests/test_level0.py）與以下四項執行期閘門；所有 18 步 SHA-256 結果均為如實觀測數據。",
              )}
            >
              <div className="gate-grid">
                <div className="gate-card">
                  <div className="between">
                    <strong>{t("Original Kissat integrity", "原版 Kissat 完整性")}</strong>
                    <span
                      className={`badge badge-${gates.verdicts.original_unchanged ? "ok" : "err"}`}
                    >
                      {gates.verdicts.original_unchanged ? "PASS" : "FAIL"}
                    </span>
                  </div>
                  <p>
                    commit <code>{gates.original.commit.slice(0, 7)}</code> ·{" "}
                    {gates.original.clean
                      ? t("clean tree", "工作樹乾淨")
                      : t("MODIFIED tree", "工作樹已被修改")}{" "}
                    · binary{" "}
                    <code>{gates.original.binary_sha256.slice(0, 12)}…</code>
                  </p>
                </div>
                <div className="gate-card">
                  <div className="between">
                    <strong>{t("Python BCP = Kissat Probe", "Python BCP 與 Probe 一致")}</strong>
                    <span
                      className={`badge badge-${gates.verdicts.stage1_python_equals_probe ? "ok" : "err"}`}
                    >
                      {gates.verdicts.stage1_python_equals_probe ? "PASS" : "FAIL"}
                    </span>
                  </div>
                  <p>
                    {t(
                      `Exact fixed-literal agreement across all ${gates.stage1_agreement.variants_checked}/${gates.stage1_agreement.variants_checked} variants (--preprocess=0 --lucky=0 --decisions=0).`,
                      `全部 ${gates.stage1_agreement.variants_checked}/${gates.stage1_agreement.variants_checked} 個變體在 --preprocess=0 --lucky=0 --decisions=0 下固定集合 100% 一致。`,
                    )}
                  </p>
                </div>
                <div className="gate-card">
                  <div className="between">
                    <strong>{t("Same-host zero drift", "同機零行為漂移")}</strong>
                    <span
                      className={`badge badge-${gates.verdicts.zero_drift ? "ok" : "err"}`}
                    >
                      {gates.verdicts.zero_drift ? "PASS" : "FAIL"}
                    </span>
                  </div>
                  <p>
                    {t(
                      `${gates.drift.runs_checked}/${gates.drift.runs_checked} runs (4 variants × seeds 201–205): identical status, model and every integer counter vs unmodified Kissat.`,
                      `${gates.drift.runs_checked}/${gates.drift.runs_checked} 次執行（4 變體 × seeds 201–205）：狀態、解碼模型與全部整數計數器與原版 Kissat 完全一致。`,
                    )}
                  </p>
                </div>
                <div className="gate-card">
                  <div className="between">
                    <strong>{t("DRAT proof cross-check", "DRAT 證明交叉核對")}</strong>
                    <span
                      className={`badge badge-${gates.verdicts.drat_subset ? "ok" : "err"}`}
                    >
                      {gates.verdicts.drat_subset ? "PASS" : "FAIL"}
                    </span>
                  </div>
                  <p>
                    {t(
                      `Variant B (seeds ${gates.drat.seeds.join(", ")}): all DRAT proof units ⊆ probe level-0 events with 0 surplus across all ${gates.drat.rows.length} seeds.`,
                      `變體 B（seeds ${gates.drat.seeds.join("、")}）：全部 ${gates.drat.rows.length} 個種子的 DRAT 證明單位皆為 probe level-0 事件子集，溢餘為 0。`,
                    )}
                  </p>
                </div>
              </div>

              <div className="callout callout-muted" role="note">
                <strong>
                  {t(
                    "Interpretation scope & limitations",
                    "機制解讀範圍與限制",
                  )}
                </strong>
                <p>
                  {t(
                    "These observations are consistent with a propagation-shortcut mechanism (default Kissat does not derive Cs9/Cs10 at level 0 during preprocessing and rarely derives them during search, whereas unbounded sweeping can). However, they do not establish a single complete causal mechanism for redundant-clause speedup: VSIDS activity, phase saving, conflict-clause learning and restart dynamics may also contribute. Probe timings must never be compared with formal performance runs.",
                    "上述觀測與「傳播捷徑」工作假說相容（預設 Kissat 於前處理未推導出 Cs9/Cs10、搜尋期間亦極少於 level 0 固定，而解除 sweeping 上限後可推導出），但尚不足以宣稱已確立冗餘子句加速之唯一完整因果機制——VSIDS 權重、phase saving、衝突學習與重啟策略皆可能共同作用。Probe 耗時絕不得與正式效能實驗混合比較。",
                  )}
                </p>
              </div>
            </Panel>

            <Panel title={t("Sources & reports (P3)", "資料來源與報告（P3）")}>
              <ul className="followup-sources">
                <li>
                  <a href={sourceRoot + "experiments/followups-v2/level0-propagation/report.md"}>
                    {t("Level-0 propagation report", "Level-0 傳播機制報表")}
                  </a>
                </li>
                <li>
                  <a href={sourceRoot + "followups/round2/FOLLOWUP_P3_LEVEL0_PROPAGATION.md"}>
                    {t("P3 Study Plan", "P3 專項計畫")}
                  </a>
                </li>
                <li>
                  <a href={github + "/blob/main/scripts/patches/kissat-4.0.4-level0-probe.patch"}>
                    {t("Read-only Kissat 4.0.4 probe patch", "唯讀 Kissat 4.0.4 Probe 補丁")}
                  </a>
                </li>
              </ul>
            </Panel>
          </>
        );
      }}
    </Load>
  );
}
