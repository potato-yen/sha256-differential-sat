import { useState } from "react";
import { Chart, axis, cat, dot } from "./chart";
import { Load, Panel, Table, box, css, fmt, github, useApp } from "./shared";
import {
  BreakableName,
  ForestPlot,
  PairedFamilyTable,
  PathFamilyTable,
  compactNum,
  effectRuleNote,
  fmtOrDash,
  fmtP,
  signed,
  signedPct,
  type AblationData,
  type AblationVariant,
  type W5Rule,
} from "./round2_types";

export type AblationSub = "bc" | "ac";

const sourceRoot = github + "/blob/main/docs/";

function exportMeta(sub: AblationSub, section: string) {
  return {
    prefix: `round2-ablation-${sub}-${section}`,
    meta: { scope: "round2", study: "ablation", sub, section },
  };
}

export function Ablation({
  sub,
  onSelectSub,
}: {
  sub: AblationSub;
  onSelectSub: (next: AblationSub) => void;
}) {
  const { t } = useApp();
  return (
    <Load<AblationData> paths={["round2/ablation"]}>
      {(data) => (
        <>
          <div className="between">
            <p className="study-lead">
              {t(
                "Round 2 · P2: Pre-specified constraint ablation on new seeds 301–400 (Kissat 4.0.4, 300 s). B-background and A-background batches are reported independently and never compared across batches.",
                "第二輪 · P2：在全新種子 301–400 上執行的預先指定約束消融實驗（Kissat 4.0.4、300 秒）。B 背景與 A 背景為獨立批次，絕不跨批比較。",
              )}
            </p>
            <div
              className="switch"
              role="group"
              aria-label={t("Ablation batch", "消融子實驗")}
            >
              <button
                aria-pressed={sub === "bc"}
                onClick={() => onSelectSub("bc")}
              >
                {t("B-background (ablation-bc)", "B 背景消融（ablation-bc）")}
              </button>
              <button
                aria-pressed={sub === "ac"}
                onClick={() => onSelectSub("ac")}
              >
                {t("A-background (ablation-ac)", "A 背景消融（ablation-ac）")}
              </button>
            </div>
          </div>
          {sub === "bc" ? (
            <AblationBC data={data.ablation_bc} />
          ) : (
            <AblationAC data={data.ablation_ac} />
          )}
          <AblationSources />
        </>
      )}
    </Load>
  );
}

function AblationBC({ data }: { data: AblationData["ablation_bc"] }) {
  const { t } = useApp();
  const [scale, setScale] = useState<"par2" | "capped">("par2");
  const [chartView, setChartView] = useState<"par2" | "conflicts" | "box">("par2");
  const variants = data.variant_order.map((k) => data.variants[k]);
  const labels = variants.map((v) => v.short_name);

  const barColor = (v: AblationVariant) => {
    if (v.full_name === "B") return css("muted");
    if (v.full_name === "B+C") return css("accent");
    if (v.steps_present.Cs9 && v.steps_present.Cs10) return css("ok");
    if (v.steps_present.Cs9 || v.steps_present.Cs10) return css("c100");
    return css("error");
  };

  const primaryItems = data.families.primary[scale];
  const repItems = data.families.replication[scale];
  const secItems = data.families.secondary.par2;

  const forestRows = [
    ...primaryItems.map((x) => ({
      label: `[${t("Primary", "主")}] ${x.id}: ${x.change}`,
      mean: x.mean,
      ci95: x.ci95,
      tone: (x.label === "−" ? "ok" : x.label === "+" ? "error" : "muted") as
        | "ok"
        | "error"
        | "muted",
      detail: `${signed(x.mean)} s [${signed(x.ci95[0])}, ${signed(x.ci95[1])}] · ${signedPct(x.rel_delta)}<br>Holm p = ${fmtP(x.p_adj_primary)} · ${x.label} (${x.robustness})`,
    })),
    ...repItems.map((x) => ({
      label: `[${t("Rep", "重現")}] ${x.id}: ${x.change}`,
      mean: x.mean,
      ci95: x.ci95,
      tone: "accent" as const,
      detail: `${signed(x.mean)} s [${signed(x.ci95[0])}, ${signed(x.ci95[1])}] · ${signedPct(x.rel_delta)}<br>Holm p = ${fmtP(x.p_adj_primary)} · ${x.label} (${x.robustness})`,
    })),
    ...(scale === "par2"
      ? secItems.map((x) => ({
          label:
            x.id === "c2−r2"
              ? `[${t("Sub", "次要")}] c2−r2: ${t("interaction", "背景交互")}`
              : `[${t("Sub", "次要")}] ${x.id}: ${x.change}`,
          mean: x.mean,
          ci95: x.ci95,
          // Same rule as the primary rows: the sign decides the colour, so a
          // significant PAR2 increase is never drawn as an improvement.
          tone: (x.label === "−" ? "ok" : x.label === "+" ? "error" : "muted") as
            | "ok"
            | "error"
            | "muted",
          detail: `${x.change}<br>${signed(x.mean)} s [${signed(x.ci95[0])}, ${signed(x.ci95[1])}]${x.rel_delta != null ? ` · ${signedPct(x.rel_delta)}` : ""}<br>Holm p = ${fmtP(x.p_adj_primary)} · ${x.label} (${x.robustness})`,
        }))
      : []),
  ];

  const totalRuns = variants.reduce((a, v) => a + v.n, 0);
  const totalWins = variants.reduce((a, v) => a + v.successes, 0);

  return (
    <>
      <Panel
        title={t(
          "4.1 B-background Ablation · Isolating Cs9, Cs10 & Remaining Group C",
          "4.1 B 背景消融 · 釐清 Cs9、Cs10 與其餘 C 組約束貢獻",
        )}
      >
        <div className="stats">
          <div>
            <small>{t("Variants × seeds", "變體 × 種子")}</small>
            <strong>8 × 100</strong>
          </div>
          <div>
            <small>{t("Verified on time", "時限內驗證成功")}</small>
            <strong>
              {totalWins} / {totalRuns}
            </strong>
          </div>
          <div>
            <small>{t("Replication gate", "基準重現閘門")}</small>
            <strong>
              {data.replication_gate_passed
                ? t("PASSED", "通過")
                : t("FAILED", "未通過")}
            </strong>
          </div>
          <div>
            <small>{t("Seeds (new)", "全新種子")}</small>
            <strong>301–400</strong>
          </div>
        </div>
        <div className="callout callout-ok" role="note">
          <strong>
            {t(
              "Core finding (P2-1): Speed-up requires Cs9+Cs10; remaining 30 C conditions lock ΔW4, W5, W7 while adding overhead",
              "核心發現（P2-1）：加速仰賴 Cs9+Cs10；其餘 30 條 C 鎖定 ΔW4、W5、W7 路徑，但在速度上增加額外負荷",
            )}
          </strong>
          <p>
            {t(
              "Removing Cs9+Cs10 from B+C (B+C\\Cs9+Cs10) reverts mean PAR2 to 4.255 s vs B baseline 4.296 s (c1: −1.0%, 0c inconclusive), while still locking ΔW4, ΔW5, ΔW7 to 0 in 100/100 collisions (p1: +100.0 pp). Restoring Cs9+Cs10 cuts PAR2 by −51.6% (c2: −2.195 s, Holm p = 0.0003). Adding the other 30 C conditions on top of B+Cs9+Cs10 increases PAR2 by +24.0% (c3: +0.399 s, Holm p = 0.0003).",
              "從完整 B+C 移除 Cs9+Cs10（B+C\\Cs9+Cs10）後，平均 PAR2 回退至 4.255 秒、接近 B 基線 4.296 秒（c1：−1.0%，0c 不確定），但仍使 ΔW4、ΔW5、ΔW7 100/100 歸零（p1：+100.0 pp）。補回 Cs9+Cs10 則顯著降低 PAR2 達 −51.6%（c2：−2.195 秒，Holm p = 0.0003）；反觀在 B+Cs9+Cs10 上再疊加其餘 30 條 C 條件會提高 PAR2 +24.0%（c3：+0.399 秒，Holm p = 0.0003）。",
            )}
          </p>
        </div>
      </Panel>

      <div className="grid">
        <div className="chart-col">
          <div className="between">
            <small>{t("Variant chart metric:", "變體圖表指標：")}</small>
            <div className="tools" role="group" aria-label={t("Metric", "指標")}>
              {(
                [
                  ["par2", "PAR2 (s)"],
                  ["conflicts", t("Median conflicts", "衝突中位數")],
                  ["box", t("Runtime boxplot", "耗時箱型圖")],
                ] as const
              ).map(([k, lbl]) => (
                <button
                  key={k}
                  aria-pressed={chartView === k}
                  onClick={() => setChartView(k)}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>
          {chartView === "box" ? (
            <Chart
              title={t("Verified runtime distribution (ablation-bc)", "驗證成功耗時分布（ablation-bc）")}
              note={t(
                "All 8 variants achieved 100/100 verified collisions. Min · Q1 · median · Q3 · max.",
                "全部 8 組皆 100/100 驗證成功。最小值 · Q1 · 中位數 · Q3 · 最大值。",
              )}
              exportMeta={exportMeta("bc", "runtime-box")}
              min={460}
              height={310}
              option={{
                grid: { top: 24, bottom: 72, left: 60, right: 20 },
                xAxis: {
                  ...cat(labels),
                  axisLabel: { interval: 0, rotate: 22 },
                },
                yAxis: axis("s"),
                series: [
                  {
                    type: "boxplot",
                    data: variants.map((v) => ({
                      value: box(v.success_seconds),
                      itemStyle: { color: barColor(v), borderColor: barColor(v) },
                    })),
                  },
                ],
              }}
            />
          ) : (
            <Chart
              title={
                chartView === "par2"
                  ? t("Mean PAR2 across all 8 ablation-bc variants", "ablation-bc 全部 8 組平均 PAR2")
                  : t("Median conflicts across all 8 ablation-bc variants", "ablation-bc 全部 8 組衝突中位數")
              }
              note={t(
                "Colour highlights presence of Cs9+Cs10 (teal), single Cs9/Cs10 (blue), full B+C (purple), Cs9+Cs10 removed (red), and B baseline (muted).",
                "顏色區分含 Cs9+Cs10（綠）、單加 Cs9/Cs10（藍）、完整 B+C（紫）、移除 Cs9+Cs10（紅）與 B 基線（灰）。",
              )}
              exportMeta={exportMeta("bc", chartView)}
              min={460}
              height={310}
              option={{
                grid: { top: 28, bottom: 72, left: 64, right: 20 },
                xAxis: {
                  ...cat(labels),
                  axisLabel: { interval: 0, rotate: 22 },
                },
                yAxis: {
                  ...axis(chartView === "par2" ? "s" : ""),
                  axisLabel:
                    chartView === "conflicts"
                      ? { formatter: (v: number) => compactNum(v) }
                      : undefined,
                },
                tooltip: {
                  trigger: "axis",
                  formatter: (items: { dataIndex: number }[]) => {
                    const v = variants[items[0].dataIndex];
                    return (
                      `<strong>${v.short_name}</strong><br>` +
                      `<code>${v.full_name}</code><br>` +
                      `PAR2: ${fmt(v.par2_seconds)} s · ${t("Median", "中位數")}: ${fmtOrDash(v.median_seconds)} s<br>` +
                      `${t("Median conflicts", "衝突中位")}: ${compactNum(v.median_conflicts)} · ΔW4,5,7=0: ${v.w457_zero_count}/${v.n}`
                    );
                  },
                },
                series: [
                  {
                    type: "bar",
                    barMaxWidth: 32,
                    label: {
                      show: true,
                      position: "top",
                      fontSize: 10,
                      color: css("text"),
                      formatter: (p: { value: number }) =>
                        chartView === "par2" ? fmt(p.value, 2) : compactNum(p.value),
                    },
                    data: variants.map((v) =>
                      dot(
                        chartView === "par2"
                          ? v.par2_seconds
                          : v.median_conflicts,
                        barColor(v),
                      ),
                    ),
                  },
                ],
              }}
            />
          )}
        </div>

        <div className="chart-col">
          <div className="between">
            <small>{t("Contrast scale:", "比較尺度：")}</small>
            <div className="tools" role="group" aria-label={t("Contrast scale", "比較尺度")}>
              <button
                aria-pressed={scale === "par2"}
                onClick={() => setScale("par2")}
              >
                {t("PAR2 (primary)", "PAR2（主尺度）")}
              </button>
              <button
                aria-pressed={scale === "capped"}
                onClick={() => setScale("capped")}
              >
                {t("RMST 300 s (sensitivity)", "RMST 300 s（敏感度）")}
              </button>
            </div>
          </div>
          <ForestPlot
            title={t(
              "Pre-specified ablation contrasts (paired Δ & 95% CI)",
              "預先指定消融比較（配對差與 95% CI）",
            )}
            note={t(
              "Primary (c1–c3), Replication (r1–r2) and Secondary/Exploratory (s1–s4, c2−r2). All 800 runs succeeded on time so PAR2 equals capped time.",
              "主確認（c1–c3）、基準重現（r1–r2）與次要探索（s1–s4、c2−r2）。全部 800 筆皆限時內成功，故 PAR2 與截尾時間一致。",
            )}
            unit="Δ (s)"
            rows={forestRows}
            exportMeta={exportMeta("bc", `forest-${scale}`)}
          />
        </div>
      </div>

      <Panel
        title={t(
          "Constraint composition matrix & outcomes (all 8 variants)",
          "約束組合矩陣與結果總表（全部 8 組變體）",
        )}
        note={t(
          "Short names (e.g., B+C\\Cs9) improve readability; full variant names are preserved underneath. ΔW4,5,7=0 counts verified collisions with zero deviation at W4, W5 and W7 simultaneously.",
          "以 B+C\\Cs9 等簡稱提升可讀性，完整變體名稱同步保留於下方。ΔW4,5,7=0 統計同時在 W4、W5、W7 無偏離之驗證成功數。",
        )}
      >
        <Table
          head={[
            t("Variant (full name)", "變體（含完整名稱）"),
            "Cs4–8 (30)",
            "Cs9 (1)",
            "Cs10 (1)",
            t("Added C", "附加 C 數"),
            "PAR2 (s)",
            t("Median (s)", "中位（秒）"),
            t("Med. conflicts", "衝突中位"),
            "ΔW4,5,7 = 0",
            t("ΔW6 / ΔW8 dev.", "ΔW6 / ΔW8 偏離"),
          ]}
        >
          {variants.map((v) => {
            const hasRest = ["Cs4", "Cs5", "Cs6", "Cs7", "Cs8"].every(
              (s) => v.steps_present[s],
            );
            return (
              <tr key={v.full_name}>
                <th scope="row">
                  <strong>{v.short_name}</strong>
                  {v.short_name !== v.full_name && (
                    <small className="sub-mono">
                      <BreakableName name={v.full_name} />
                    </small>
                  )}
                </th>
                <td>
                  <span className={`badge ${hasRest ? "badge-accent" : "badge-muted"}`}>
                    {hasRest ? "✓" : "—"}
                  </span>
                </td>
                <td>
                  <span
                    className={`badge ${v.steps_present.Cs9 ? "badge-ok" : "badge-muted"}`}
                  >
                    {v.steps_present.Cs9 ? "✓" : "—"}
                  </span>
                </td>
                <td>
                  <span
                    className={`badge ${v.steps_present.Cs10 ? "badge-ok" : "badge-muted"}`}
                  >
                    {v.steps_present.Cs10 ? "✓" : "—"}
                  </span>
                </td>
                <td>{v.added_c_conditions}</td>
                <td>{fmt(v.par2_seconds)}</td>
                <td>{fmtOrDash(v.median_seconds)}</td>
                <td>{compactNum(v.median_conflicts)}</td>
                <td>
                  {v.w457_zero_count}/{v.n}
                </td>
                <td>
                  {v.deviations.W6 ?? 0} / {v.deviations.W8 ?? 0}
                </td>
              </tr>
            );
          })}
        </Table>
      </Panel>

      <Panel
        title={t("Pre-specified primary family (ablation-bc-primary, m = 3) & path lock", "預先指定主確認家族（ablation-bc-primary, m = 3）與路徑鎖定")}
        note={effectRuleNote(t)}
      >
        <PairedFamilyTable items={primaryItems} />
        <h3>{t("Path structure check (ablation-bc-path, m = 1): ΔW4, ΔW5, ΔW7 simultaneously 0", "路徑結構檢核（ablation-bc-path, m = 1）：ΔW4、ΔW5、ΔW7 同時歸零")}</h3>
        <PathFamilyTable items={data.families.path.w457_zero} n={100} />
        <details>
          <summary>
            {t(
              "Replication gate family (r1–r2, m = 2) & Secondary single-step / interaction family (s1–s4, c2−r2, m = 5)",
              "展開基準重現家族（r1–r2, m = 2）與次要單步消融／背景交互家族（s1–s4、c2−r2, m = 5）",
            )}
          </summary>
          <div className="details-body">
            <h3>{t("Replication of Round 1 baseline effects (ablation-bc-rep, m = 2)", "重現 Round 1 基準效應（ablation-bc-rep, m = 2）")}</h3>
            <PairedFamilyTable items={repItems} />
            <h3>{t("Secondary & exploratory single-step / interaction comparisons (ablation-bc-sub, m = 5, PAR2)", "次要與探索性單步拆解與背景交互比較（ablation-bc-sub, m = 5，PAR2）")}</h3>
            <p>
              {t(
                "Secondary family is reported as exploratory and does not dilute or support the primary family. Background interaction c2−r2 tests whether the other 30 C conditions modify the marginal effect of Cs9+Cs10 (consistent_null: no interaction detected, not proof of zero interaction).",
                "次要家族定位為探索性，不稀釋亦不支撐主確認家族。背景交互 c2−r2 檢驗其餘 30 條 C 是否改變 Cs9+Cs10 的邊際效應（consistent_null 表示未偵測到交互，不代表交互為零）。",
              )}
            </p>
            <PairedFamilyTable items={secItems} />
          </div>
        </details>
      </Panel>
    </>
  );
}

function AblationAC({ data }: { data: AblationData["ablation_ac"] }) {
  const { t } = useApp();
  const [scale, setScale] = useState<"par2" | "capped">("par2");
  const variants = data.variant_order.map((k) => data.variants[k]);
  const labels = variants.map((v) => v.short_name);
  const effItems = data.families.primary_eff[scale];
  const pathFull = data.families.path.table1_full;
  const pathNoE4 = data.families.path.no_e4_slash;
  const repFull = data.families.replication_path.table1_full;

  const w5Entries: [string, W5Rule][] = Object.entries(data.w5_rules).map(
    ([name, rule]) => [data.meta.aliases[name] ?? name, rule],
  );

  // Derived from the payload, as the B-background panel does: these cells must
  // not keep reporting the archived numbers if ablation-ac is ever re-run.
  const totalRuns = variants.reduce((a, v) => a + v.n, 0);
  const totalWins = variants.reduce((a, v) => a + v.successes, 0);
  const a2Path = pathFull.find((x) => x.id === "a2");
  // Every variant of a batch runs the same seed set, so one variant's n is the
  // batch's seeds per variant; the axis must not assume it is 100.
  const seedsPerVariant = variants[0].n;

  return (
    <>
      <Panel
        title={t(
          "4.2 A-background Ablation · Isolating Cs5 Path Convergence vs Efficiency",
          "4.2 A 背景消融 · 檢驗 Cs5 對路徑收斂之必要性與效率分離",
        )}
      >
        <div className="stats">
          <div>
            <small>{t("Variants × seeds", "變體 × 種子")}</small>
            <strong>
              {variants.length} × {seedsPerVariant}
            </strong>
          </div>
          <div>
            <small>{t("Verified on time", "時限內驗證成功")}</small>
            <strong>
              {totalWins} / {totalRuns}
            </strong>
          </div>
          <div>
            <small>{t("Path convergence (a2)", "補回 Cs5 路徑提升（a2）")}</small>
            <strong>
              {a2Path ? `${signed(a2Path.delta_pp, 1)} pp` : "—"}
            </strong>
          </div>
          <div>
            <small>{t("Seeds (new)", "全新種子")}</small>
            <strong>301–400</strong>
          </div>
        </div>
        <div className="callout callout-ok" role="note">
          <strong>
            {t(
              "Core finding (P2-2): Cs5 is essential for eliminating the Δe4 diagonal, while path convergence decouples from solving speed",
              "核心發現（P2-2）：Cs5 為消除 Δe4 斜線偏離之關鍵必要集合，且路徑收斂與求解速度明顯分離",
            )}
          </strong>
          <p>
            {t(
              "Removing Cs5 from A+C (A+C\\Cs5) collapses full Table 1 conformity from 100/100 down to 25/100 (75/100 Δe4 diagonal deviations, matching A baseline 24/100; a2: +75.0 pp, McNemar Holm p = 1.6e-22). In contrast, efficiency changes a1 (−3.5%) and a2 (+2.4%) are non-significant 0c (inconclusive — do not interpret as equivalence or no effect), while adding the other 18 C conditions on top of A+Cs5 speeds up PAR2 by −15.9% (a3: −15.290 s, Holm p = 0.0180).",
              "從完整 A+C 移除 Cs5（A+C\\Cs5）後，完整 Table 1 符合率由 100/100 驟降至 25/100（75/100 出現 Δe4 斜線，幾乎與 A 基線 24/100 相同；a2：+75.0 pp，McNemar Holm p = 1.6e-22）。相對地，效率比較 a1（−3.5%）與 a2（+2.4%）未達顯著且落於 0c（不確定——不可解讀為無效或等效），而在 A+Cs5 上補回其餘 18 條 C 反而降低 PAR2 −15.9%（a3：−15.290 秒，Holm p = 0.0180）。",
            )}
          </p>
        </div>
      </Panel>

      {/* Primary visual: Path conformity vs Efficiency side by side */}
      <div className="grid">
        <Chart
          title={t(
            "Path structure: Full Table 1 vs Δe4→Δf5→Δg6→Δh7 diagonal",
            "路徑結構：完整表 1 符合 vs Δe4→Δf5→Δg6→Δh7 斜線偏離",
          )}
          note={t(
            "Primary confirmatory focus of P2-b. Every single deviation in A and A+C\\Cs5 is the exact 4-cell Δe4 diagonal (Δe4, Δf5, Δg6, Δh7); other deviations = 0 across all 400 collisions.",
            "P2-b 主確認焦點。A 與 A+C\\Cs5 的所有偏離皆為 Δe4 四格斜線（Δe4、Δf5、Δg6、Δh7）；400 筆碰撞中「其他偏離」全為 0。",
          )}
          exportMeta={exportMeta("ac", "path-structure")}
          min={430}
          height={310}
          option={{
            grid: { top: 44, bottom: 52, left: 56, right: 20 },
            xAxis: cat(labels),
            yAxis: {
              ...axis(
                t(`Collisions (of ${seedsPerVariant})`, `碰撞數（共 ${seedsPerVariant}）`),
              ),
              min: 0,
              max: seedsPerVariant,
            },
            tooltip: { trigger: "axis" },
            series: [
              {
                name: t("Full Table 1 (162/162)", "完整符合表 1（162/162）"),
                type: "bar",
                stack: "path",
                barMaxWidth: 42,
                itemStyle: { color: css("ok") },
                label: {
                  show: true,
                  position: "inside",
                  color: css("canvas"),
                  formatter: (p: { value: number }) => (p.value ? String(p.value) : ""),
                },
                data: variants.map((v) => v.full_table1),
              },
              {
                name: t("Δe4 diagonal only (Δe4,f5,g6,h7)", "僅 Δe4 斜線偏離（Δe4,f5,g6,h7）"),
                type: "bar",
                stack: "path",
                barMaxWidth: 42,
                itemStyle: { color: css("error") },
                label: {
                  show: true,
                  position: "inside",
                  color: css("canvas"),
                  formatter: (p: { value: number }) => (p.value ? String(p.value) : ""),
                },
                data: variants.map((v) => v.e4_slash_count),
              },
            ],
          }}
        />
        <Chart
          title={t(
            "Solving efficiency: Mean PAR2 & verified runtime spread",
            "求解效率：平均 PAR2 與驗證成功耗時分布",
          )}
          note={t(
            "Placed alongside path structure to contrast the two dimensions. A+Cs5 reaches 100% path convergence yet has the highest mean PAR2 (95.961 s); adding remaining C lowers PAR2 to 80.671 s (a3: −15.9%).",
            "與路徑結構並列對照兩維度。A+Cs5 已達 100% 完整路徑符合但平均 PAR2 最高（95.961 秒）；補回其餘 C 後降至 80.671 秒（a3：−15.9%）。",
          )}
          exportMeta={exportMeta("ac", "efficiency-box")}
          min={430}
          height={310}
          option={{
            grid: { top: 44, bottom: 52, left: 60, right: 20 },
            xAxis: cat(labels),
            yAxis: axis("s"),
            tooltip: { trigger: "item" },
            series: [
              {
                name: t("Runtime boxplot", "耗時箱型圖"),
                type: "boxplot",
                itemStyle: { color: "transparent", borderColor: css("accent") },
                data: variants.map((v) => box(v.success_seconds)),
              },
              {
                name: t("Mean PAR2", "平均 PAR2"),
                type: "scatter",
                symbol: "diamond",
                symbolSize: 10,
                itemStyle: { color: css("ok") },
                label: {
                  show: true,
                  position: "right",
                  fontSize: 11,
                  color: css("text"),
                  formatter: (p: { value: number }) => fmt(p.value, 1) + " s",
                },
                data: variants.map((v) => v.par2_seconds),
              },
            ],
          }}
        />
      </div>

      {/* Deviation matrix + Frozen W5 rule */}
      <Panel
        title={t("Constraint composition & Δe4 diagonal matrix", "約束組成與 Δe4 斜線偏離矩陣")}
        note={t(
          "Cs5 contains 14 conditions per message (54 clauses). Full variant names are preserved beneath short names.",
          "Cs5 含單訊息 14 項條件（54 條子句）。簡稱下方保留完整變體名稱。",
        )}
      >
        <Table
          head={[
            t("Variant", "變體"),
            "Cs5 (14)",
            "C\\Cs5 (18)",
            t("Full T1", "完整表 1"),
            "Δe4 / f5 / g6 / h7",
            "PAR2 (s)",
            t("Med. conflicts", "衝突中位"),
          ]}
        >
          {variants.map((v) => {
            const hasOther = ["Cs4", "Cs6", "Cs7", "Cs8", "Cs9", "Cs10"].every(
              (s) => v.steps_present[s],
            );
            return (
              <tr key={v.full_name}>
                <th scope="row">
                  <strong>{v.short_name}</strong>
                  {v.short_name !== v.full_name && (
                    <small className="sub-mono">
                      <BreakableName name={v.full_name} />
                    </small>
                  )}
                </th>
                <td>
                  <span
                    className={`badge ${v.steps_present.Cs5 ? "badge-ok" : "badge-muted"}`}
                  >
                    {v.steps_present.Cs5 ? "✓" : "—"}
                  </span>
                </td>
                <td>
                  <span
                    className={`badge ${hasOther ? "badge-accent" : "badge-muted"}`}
                  >
                    {hasOther ? "✓" : "—"}
                  </span>
                </td>
                <td>
                  {v.full_table1}/{v.n}
                </td>
                <td>
                  {v.deviations.e4 ?? 0} / {v.deviations.f5 ?? 0} /{" "}
                  {v.deviations.g6 ?? 0} / {v.deviations.h7 ?? 0}
                </td>
                <td>{fmt(v.par2_seconds)}</td>
                <td>{compactNum(v.median_conflicts)}</td>
              </tr>
            );
          })}
        </Table>
      </Panel>

      <Panel
        title={t("Frozen W5 8-index rule replication (descriptive)", "凍結 W5 八位元規則重現（描述性）")}
        note={t(
          "Rule: ~W5[i] = Σ1(e4)[i] for i ∈ {3, 4, 7, 12, 16, 18, 23, 25} on both messages. Zero counterexamples on both A and A+C\\Cs5 (zero counterexamples do not establish logical equivalence).",
          "規則：兩訊息皆滿足 ~W5[i] = Σ1(e4)[i]，i ∈ {3, 4, 7, 12, 16, 18, 23, 25}。在 A 與 A+C\\Cs5 上皆為零反例（零反例不代表邏輯等價）。",
        )}
      >
        <Table
          head={[
            t("Variant · Path class", "變體 · 路徑分類"),
            "n",
            t("Pass 8 indices", "通過 8 位元"),
            t("Pass all 9", "通過全 9 位元"),
            t("Counterexamples (per variant)", "反例（每變體）"),
          ]}
        >
          {w5Entries.flatMap(([label, rule], entryIndex) => {
            // The filter keeps a non-empty "other" class, so every class label
            // it can yield needs its own name here.
            const classes = rule.classes.filter(
              (c) => c.label !== "other" || c.n > 0,
            );
            return classes.map((c, index) => (
              <tr key={`${label}-${c.label}`}>
                <th scope="row">
                  {label} ·{" "}
                  {c.label === "full"
                    ? t("Full Table 1", "完整表 1")
                    : c.label === "e4_only"
                      ? t("Δe4 diagonal only", "僅 Δe4 斜線")
                      : t("Other deviations", "其他偏離")}
                </th>
                <td>{c.n}</td>
                <td>{c.pass8}</td>
                <td>{c.pass9}</td>
                {/* Counterexamples are a property of the rule, not of a path
                    class: printed once per variant so the rows cannot be summed
                    into a double count. */}
                {index === 0 ? (
                  <td
                    rowSpan={classes.length}
                    className={
                      entryIndex === w5Entries.length - 1
                        ? "spans-last-row"
                        : undefined
                    }
                  >
                    {rule.pass_but_deviate + rule.fail_but_conform}
                  </td>
                ) : null}
              </tr>
            ));
          })}
        </Table>
      </Panel>

      {/* Path McNemar + Efficiency Forest & Table */}
      <Panel
        title={t("Path structure McNemar tests (ablation-ac-path, m = 3)", "路徑結構 McNemar 檢定（ablation-ac-path, m = 3）")}
        note={t(
          "Event: verified on-time success with full Table 1 conformity (identical counts for no_e4_slash because every deviation is the Δe4 diagonal). Note a3 ceiling: both A+Cs5 and A+C already reach 100/100 (b + c = 0), so non-significance reflects a ceiling rather than lack of power.",
          "事件：限時內成功且完整符合表 1（因所有偏離皆為 Δe4 斜線，故與 no_e4_slash 計數完全一致）。注意 a3 天花板效應：A+Cs5 與 A+C 皆已達 100/100（b + c = 0），未顯著係天花板所致。",
        )}
      >
        <PathFamilyTable items={pathFull} n={100} />
        <details>
          <summary>
            {t(
              "Replication path tests (r1–r2) & no_e4_slash event table",
              "展開重現路徑檢定（r1–r2）與 no_e4_slash 事件表",
            )}
          </summary>
          <div className="details-body">
            <h3>{t("Replication of Round 1 path effects (ablation-ac-rep, m = 2)", "重現 Round 1 路徑效應（ablation-ac-rep, m = 2）")}</h3>
            <PathFamilyTable items={repFull} n={100} />
            <h3>{t("Event: no Δe4 diagonal deviation (ablation-ac-path:no_e4_slash, m = 3)", "事件：無 Δe4 斜線偏離（ablation-ac-path:no_e4_slash, m = 3）")}</h3>
            <PathFamilyTable items={pathNoE4} n={100} />
          </div>
        </details>
      </Panel>

      <div className="between">
        <small>{t("Efficiency comparison scale:", "效率比較尺度：")}</small>
        <div
          className="tools"
          role="group"
          aria-label={t("Efficiency scale", "效率尺度")}
        >
          <button
            aria-pressed={scale === "par2"}
            onClick={() => setScale("par2")}
          >
            {t("PAR2 (primary)", "PAR2（主尺度）")}
          </button>
          <button
            aria-pressed={scale === "capped"}
            onClick={() => setScale("capped")}
          >
            {t("RMST 300 s (sensitivity)", "RMST 300 s（敏感度）")}
          </button>
        </div>
      </div>

      <ForestPlot
        title={t(
          `Efficiency contrasts · ablation-ac-eff (${scale === "par2" ? "PAR2" : "RMST 300 s"})`,
          `求解效率對比 · ablation-ac-eff（${scale === "par2" ? "PAR2" : "RMST 300 s"}）`,
        )}
        note={t(
          "a1 and a2 are 0c (inconclusive: non-significant with relative CI crossing ±10%). Never interpret non-significance as equivalence or absence of effect.",
          "a1 與 a2 歸類為 0c（不確定：未達顯著且相對 CI 跨越 ±10%）。嚴禁將未達顯著解讀為無效、等效或不具必要性。",
        )}
        unit="Δ (s)"
        exportMeta={exportMeta("ac", `eff-forest-${scale}`)}
        rows={effItems.map((x) => ({
          label: `${x.id}: ${x.change}`,
          mean: x.mean,
          ci95: x.ci95,
          tone: x.label === "−" ? "ok" : x.label === "+" ? "error" : "muted",
          detail: `${signed(x.mean)} s [${signed(x.ci95[0])}, ${signed(x.ci95[1])}] · ${signedPct(x.rel_delta)}<br>Holm p = ${fmtP(x.p_adj_primary)} · ${x.label} (${x.robustness})`,
        }))}
      />

      <Panel
        title={t("Efficiency family details (ablation-ac-eff, m = 3)", "效率家族統計詳表（ablation-ac-eff, m = 3）")}
        note={effectRuleNote(t)}
      >
        <PairedFamilyTable items={effItems} />
      </Panel>
    </>
  );
}

function AblationSources() {
  const { t } = useApp();
  return (
    <Panel title={t("Sources & reports (P2)", "資料來源與報告（P2）")}>
      <ul className="followup-sources">
        <li>
          <a href={sourceRoot + "experiments/followups-v2/ablation-bc/report.md"}>
            {t("ablation-bc report", "ablation-bc 報表")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "experiments/followups-v2/ablation-ac/report.md"}>
            {t("ablation-ac report", "ablation-ac 報表")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "followups/round2/FOLLOWUP_P2_ABLATION.md"}>
            {t("P2 Study Plan", "P2 專項計畫")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "followups/round2/FOLLOWUP_V2_PLAN.md"}>
            {t("Round 2 Master Plan & stats_v2 rules", "Round 2 總計畫與 stats_v2 規範")}
          </a>
        </li>
      </ul>
    </Panel>
  );
}
