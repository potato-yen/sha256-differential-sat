import { useState } from "react";
import { Chart, axis, cat, dot } from "./chart";
import {
  Load,
  Panel,
  Scale,
  Table,
  Tag,
  box,
  color,
  css,
  fmt,
  github,
  useApp,
} from "./shared";
import {
  EffectBadge,
  ForestPlot,
  PairedFamilyTable,
  PathFamilyTable,
  RobustnessBadge,
  compactNum,
  effectRuleNote,
  fmtOrDash,
  fmtP,
  signed,
  signedPct,
  type CrossSolverData,
  type CrossVariantSummary,
} from "./round2_types";

export type CrossSolverRoute = { phase: "formal" | "pilot" };

export function crossSolverRoute(hash: string): CrossSolverRoute | undefined {
  const [page, query] = hash.slice(1).split("?");
  if (page !== "cross-solver") return undefined;
  const p = new URLSearchParams(query);
  return { phase: p.get("phase") === "pilot" ? "pilot" : "formal" };
}

export function crossSolverUrl(route: CrossSolverRoute) {
  return route.phase === "pilot" ? "#cross-solver?phase=pilot" : "#cross-solver";
}

const sourceRoot = github + "/blob/main/docs/";
const FACTORS_7 = ["A", "B", "C", "A × B", "A × C", "B × C", "A × B × C"];

function exportMeta(phase: "formal" | "pilot", section: string) {
  return {
    prefix: `round2-cross-solver-${phase}-${section}`,
    meta: { scope: "round2", study: "cross-solver", phase, section },
  };
}

function variantLabel(v: CrossVariantSummary) {
  return v.mask ? `${v.name} (${v.mask})` : v.name;
}

export function CrossSolver({
  route,
  navigate,
}: {
  route: CrossSolverRoute;
  navigate: (next: CrossSolverRoute) => void;
}) {
  const { t } = useApp();
  return (
    <Load<CrossSolverData> paths={["round2/cross_solver"]}>
      {(data) => (
        <>
          <div className="between">
            <p className="study-lead">
              {t(
                "Round 2 · P1: Independent cross-solver replication on CaDiCaL 2.2.1 vs Kissat 4.0.4 (reported apart from Core Formal).",
                "第二輪 · P1：以 CaDiCaL 2.2.1 對照 Kissat 4.0.4 的獨立跨求解器驗證（與核心正式實驗分開報告）。",
              )}
            </p>
            <div
              className="switch"
              role="group"
              aria-label={t("Cross-solver batch", "跨求解器批次")}
            >
              {(["formal", "pilot"] as const).map((p) => (
                <button
                  key={p}
                  aria-pressed={route.phase === p}
                  onClick={() => navigate({ phase: p })}
                >
                  {p === "formal"
                    ? t("Formal (101–200)", "Formal（101–200）")
                    : t("Pilot (1–5)", "Pilot（1–5）")}
                </button>
              ))}
            </div>
          </div>
          {route.phase === "formal" ? (
            <CrossSolverFormal data={data} />
          ) : (
            <CrossSolverPilot data={data} />
          )}
          <CrossSolverSources />
        </>
      )}
    </Load>
  );
}

function CrossSolverFormal({ data }: { data: CrossSolverData }) {
  const { t } = useApp();
  const { formal, meta, variant_order_8: order8, variant_order_9: order9 } = data;
  const [perfLog, setPerfLog] = useState(true);
  const [perfMetric, setPerfMetric] = useState<"par2" | "rmst">("par2");
  const [factScale, setFactScale] = useState<"par2" | "capped" | "ratio">("par2");
  const [behaviorField, setBehaviorField] = useState<
    "conflicts" | "decisions" | "propagations"
  >("conflicts");
  const [behaviorLog, setBehaviorLog] = useState(true);
  const [curveFilter, setCurveFilter] = useState<"all" | "fast" | "slow">("all");

  const kissatColor = css("accent");
  const cadicalColor = css("ok");
  const warnColor = css("error");

  const cadRuns = order9.reduce((a, k) => a + formal.cadical[k].n, 0);
  const cadWins = order9.reduce((a, k) => a + formal.cadical[k].successes, 0);
  const bridgeRuns = Object.values(formal.kissat_bridge).reduce(
    (a, v) => a + v.n,
    0,
  );
  // success requires seconds <= timeout, so a late SAT must not be counted here.
  const bridgeWins = Object.values(formal.kissat_bridge).reduce(
    (a, v) => a + v.successes,
    0,
  );
  const kisRuns = order8.reduce((a, k) => a + formal.kissat[k].n, 0);
  const kisWins = order8.reduce((a, k) => a + formal.kissat[k].successes, 0);
  // Only name a per-configuration seed count when every series really shares it.
  const seedCounts = new Set(
    order8.flatMap((k) => [formal.kissat[k].n, formal.cadical[k].n]),
  );
  const seedsPerConfig = seedCounts.size === 1 ? [...seedCounts][0] : null;
  const timedOut = order8.filter(
    (k) =>
      formal.kissat[k].statuses.TIMEOUT > 0 ||
      formal.cadical[k].statuses.TIMEOUT > 0,
  );
  const timedOutNames = timedOut.map((k) => `${k} (${formal.kissat[k].mask})`);
  const timedOutLabel =
    timedOutNames.length < 2
      ? timedOutNames.join("")
      : `${timedOutNames.slice(0, -1).join(", ")} and ${timedOutNames.at(-1)}`;
  const timedOutLabelZh = timedOutNames.join("、");

  const curveVariants =
    curveFilter === "fast"
      ? ["B", "B+C", "A+B", "A+B+C"]
      : curveFilter === "slow"
        ? ["none", "A", "A+C", "C"]
        : order8;

  // 3.1 survival curve fastest positive time for log x-axis
  const allSuccessTimes = [
    ...order8.flatMap((k) => formal.kissat[k].success_seconds),
    ...order8.flatMap((k) => formal.cadical[k].success_seconds),
  ];
  const minTime = Math.min(...allSuccessTimes);

  // 3.2 factorial comparisons
  const p1dItems =
    factScale === "capped"
      ? formal.families.p1_d.capped
      : formal.families.p1_d.par2;
  const fact7Cad = (
    factScale === "capped"
      ? formal.families.p1_a_prime.capped
      : formal.families.p1_a_prime.par2
  ).filter((x) => FACTORS_7.includes(x.id));
  const fact7Kis = (
    factScale === "capped"
      ? formal.families.kissat_factorial_ref.capped
      : formal.families.kissat_factorial_ref.par2
  ).filter((x) => FACTORS_7.includes(x.id));

  const factBarCad =
    factScale === "ratio"
      ? formal.families.p1_d.par2
          .filter((x) => FACTORS_7.includes(x.key))
          .map((x) => x.ratio_cadical ?? 0)
      : fact7Cad.map((x) => x.mean);
  const factBarKis =
    factScale === "ratio"
      ? formal.families.p1_d.par2
          .filter((x) => FACTORS_7.includes(x.key))
          .map((x) => x.ratio_kissat ?? 0)
      : fact7Kis.map((x) => x.mean);

  const forestRows = p1dItems.map((item) => {
    const useRatio = factScale === "ratio";
    const val = useRatio ? (item.ratio_diff ?? 0) : item.diff;
    const ci: [number, number] = useRatio
      ? (item.ratio_ci95 ?? [val, val])
      : item.ci95;
    const sig = !useRatio && item.p_adj < 0.05;
    const tone = useRatio
      ? ci[0] > 0 || ci[1] < 0
        ? "accent"
        : "muted"
      : sig
        ? val < 0
          ? "ok"
          : "error"
        : "muted";
    return {
      label: item.label,
      mean: val,
      ci95: ci,
      tone: tone as "ok" | "error" | "accent" | "muted",
      detail: useRatio
        ? `CaDiCaL ${fmtOrDash(item.ratio_cadical)} vs Kissat ${fmtOrDash(item.ratio_kissat)}<br>` +
          `${t("Ratio Δ", "比值差")}: ${signed(val)} [${signed(ci[0])}, ${signed(ci[1])}]`
        : `CaDiCaL ${signed(item.cadical_mean)} s vs Kissat ${signed(item.kissat_mean)} s<br>` +
          `${t("Diff", "差異")}: ${signed(val)} s [${signed(ci[0])}, ${signed(ci[1])}]<br>` +
          `p = ${fmtP(item.p_perm)} · Holm p = ${fmtP(item.p_adj)}`,
    };
  });

  // 3.3 redundant clause metrics (strictly within-batch!)
  const cadRed = formal.families.p1_b_cadical.par2[0]; // B -> B+Cs9+Cs10
  const cadRedToFull = formal.families.p1_b_cadical.par2[1]; // B+Cs9+Cs10 -> B+C
  const kisRed = formal.families.p1_b_kissat_bridge.par2[0]; // B -> B+Cs9+Cs10 (Bridge batch)
  const crossRed = formal.families.p1_d.par2.find((x) => x.key === "Cs9+10")!;
  // Improvement / regression colour follows the sign, as the pre-specified
  // labels do; a cross-solver effect difference is neither, so it stays neutral.
  const effectTone = (label: string) =>
    label === "−" ? "ok" : label === "+" ? "error" : "muted";
  // D5 marks how many arms of a contrast ran one identical search for every seed.
  const d5Arms = (...arms: string[]) =>
    arms.filter((k) => formal.cadical[k].seed_sensitivity.is_deterministic).length;
  const d5Suffix = (count: number) => (count ? ` (D5×${count})` : "");
  const behaviorTimeout = meta.cadical_formal.timeout_seconds;
  const behaviorRuns = seedsPerConfig ?? formal.cadical[order9[0]].n;

  const fieldLabel = (f: "conflicts" | "decisions" | "propagations") =>
    t(
      f,
      { conflicts: "衝突數", decisions: "決策數", propagations: "傳播數" }[f],
    );

  return (
    <>
      <Panel
        title={t(
          "Cross-solver scope · Formal batches (separated from Pilot)",
          "跨求解器實驗範圍 · Formal 批次（與 Pilot 嚴格分離）",
        )}
      >
        <div className="stats">
          <div>
            <small>{t("CaDiCaL 2.2.1 (9 variants)", "CaDiCaL 2.2.1（9 組）")}</small>
            <strong>
              {cadWins} / {cadRuns}
            </strong>
          </div>
          <div>
            <small>{t("Kissat 4.0.4 Formal (8 configs)", "Kissat 4.0.4 Formal（8 組）")}</small>
            <strong>
              {kisWins} / {kisRuns}
            </strong>
          </div>
          <div>
            <small>{t("Kissat Bridge (B, B+Cs9+Cs10)", "Kissat Bridge（B、B+Cs9+Cs10）")}</small>
            <strong>
              {bridgeWins} / {bridgeRuns}
            </strong>
          </div>
          <div>
            <small>{t("Shared settings", "共同設定")}</small>
            <strong>{meta.cadical_formal.timeout_seconds} s</strong>
          </div>
        </div>
        <p>
          {t(
            "Each solver is an independent sample (seeds 101–200, 12 workers, same host and CNF bodies). Runs are never paired across solvers by seed number. Kissat Formal was observed prior to Round 2 (within-Kissat reference tests are post hoc); CaDiCaL Formal and Kissat Bridge are new Round 2 data.",
            "兩求解器各自為獨立樣本（seeds 101–200、12 workers、同主機與相同 CNF 本體），嚴禁跨求解器以相同 seed 編號配對。Kissat Formal 為既有觀測資料（其內部檢定為事後參考）；CaDiCaL Formal 與 Kissat Bridge 為本輪新採集數據。",
          )}
        </p>
        <div className="callout callout-warn" role="note">
          <strong>
            {t(
              "Key methodological observation (Decision D5 · CaDiCaL seed sensitivity)",
              "重要方法論觀察（決議 D5 · CaDiCaL 種子敏感度）",
            )}
          </strong>
          <p>
            {t(
              "Under CaDiCaL 2.2.1 default options, the random seed first enters search at the first random walk (~17k conflicts). Consequently, B+C (1,011 conflicts) and B+Cs9+Cs10 (7,175 conflicts) each executed 100 repetitions of 1 identical search trajectory (1 distinct witness) rather than 100 independent search trajectories. Their timing spread reflects wall-clock jitter only, and contrasts involving both arms (b2) must be read via point estimates rather than search-variance intervals.",
              "在 CaDiCaL 2.2.1 預設參數下，隨機種子要到首次 random walk（約 17,000 次衝突）才進入搜尋。因此 B+C（1,011 次衝突）與 B+Cs9+Cs10（7,175 次衝突）在 100 個 seeds 下各自重複執行了同一條搜尋軌跡（僅 1 組相異 witness），並非 100 條獨立搜尋軌跡。其耗時變異僅反映牆鐘時間波動，雙側皆屬此類的比較（b2）應判讀點估計而非將區間視為搜尋變異。",
            )}
          </p>
        </div>
      </Panel>

      {/* 3.1 Performance Comparison */}
      <div className="section-head">
        <h2>{t("3.1 Performance Comparison (Base 8 Configurations)", "3.1 效能比較（基礎 8 組配置）")}</h2>
        <div className="tools">
          <div className="tools" role="group" aria-label={t("Cost metric", "成本尺度")}>
            <button
              aria-pressed={perfMetric === "par2"}
              onClick={() => setPerfMetric("par2")}
            >
              {t("PAR2 (2T penalty)", "PAR2（2T 罰分）")}
            </button>
            <button
              aria-pressed={perfMetric === "rmst"}
              onClick={() => setPerfMetric("rmst")}
            >
              {t("RMST / Capped (300 s)", "RMST／截尾（300 s）")}
            </button>
          </div>
          <Scale log={perfLog} set={setPerfLog} />
        </div>
      </div>

      <div className="grid">
        <Chart
          title={
            perfMetric === "par2"
              ? t("Mean PAR2 · Kissat vs CaDiCaL", "平均 PAR2 · Kissat vs CaDiCaL")
              : t("RMST(300 s) · Kissat vs CaDiCaL", "RMST(300 s) · Kissat vs CaDiCaL")
          }
          note={
            (perfMetric === "par2"
              ? t(
                  "Unsuccessful runs charged 600 s. ",
                  "失敗試次計 600 秒罰分。",
                )
              : t(
                  "Capped time = min(t, 300 s), removing 2T penalty distortion. ",
                  "截尾時間 = min(t, 300 s)，消除 2T 罰分扭曲。",
                )) +
            (perfLog
              ? t("Log₁₀ vertical axis; bar labels show actual seconds.", "縱軸為對數₁₀尺度；柱頂標示實際秒數。")
              : t("Linear vertical axis (seconds).", "線性縱軸（秒）。"))
          }
          exportMeta={exportMeta("formal", "par2-comparison")}
          data={{
            metric: perfMetric,
            log: perfLog,
            configs: order8.map((name) => ({
              name,
              mask: formal.kissat[name].mask,
              kissat:
                perfMetric === "par2"
                  ? formal.kissat[name].par2_seconds
                  : formal.kissat[name].rmst_seconds,
              cadical:
                perfMetric === "par2"
                  ? formal.cadical[name].par2_seconds
                  : formal.cadical[name].rmst_seconds,
            })),
          }}
          min={460}
          height={310}
          option={{
            grid: { top: 44, bottom: 56, left: 64, right: 20 },
            xAxis: cat(order8.map((k) => `${k}\n(${formal.kissat[k].mask})`)),
            yAxis: { ...axis("s", perfLog), min: perfLog ? 0.1 : 0 },
            tooltip: {
              trigger: "axis",
              formatter: (items: { seriesName: string; value: number; dataIndex: number }[]) => {
                const name = order8[items[0].dataIndex];
                const k = formal.kissat[name];
                const c = formal.cadical[name];
                return (
                  `<strong>${variantLabel(k)}</strong><br>` +
                  `Kissat 4.0.4: PAR2 ${fmt(k.par2_seconds)} s · RMST ${fmt(k.rmst_seconds)} s (${k.successes}/${k.n})<br>` +
                  `CaDiCaL 2.2.1: PAR2 ${fmt(c.par2_seconds)} s · RMST ${fmt(c.rmst_seconds)} s (${c.successes}/${c.n})` +
                  (c.seed_sensitivity.is_deterministic
                    ? `<br><em>${t(
                        `CaDiCaL D5: 1 distinct trajectory repeated ${c.seed_sensitivity.runs}×`,
                        `CaDiCaL D5：1 條軌跡重複 ${c.seed_sensitivity.runs} 次`,
                      )}</em>`
                    : "")
                );
              },
            },
            series: [
              {
                name: "Kissat 4.0.4",
                type: "bar",
                barMaxWidth: 22,
                itemStyle: { color: kissatColor },
                label: {
                  show: true,
                  position: "top",
                  fontSize: 10,
                  color: css("muted"),
                  formatter: (p: { value: number }) => fmt(p.value, 1),
                },
                data: order8.map((k) =>
                  perfMetric === "par2"
                    ? formal.kissat[k].par2_seconds
                    : formal.kissat[k].rmst_seconds,
                ),
              },
              {
                name: "CaDiCaL 2.2.1",
                type: "bar",
                barMaxWidth: 22,
                itemStyle: { color: cadicalColor },
                label: {
                  show: true,
                  position: "top",
                  fontSize: 10,
                  color: css("muted"),
                  formatter: (p: { value: number }) => fmt(p.value, 1),
                },
                data: order8.map((k) =>
                  perfMetric === "par2"
                    ? formal.cadical[k].par2_seconds
                    : formal.cadical[k].rmst_seconds,
                ),
              },
            ],
          }}
        />
        <Chart
          title={t("Success rate & timeouts · Base 8", "成功率與逾時數 · 基礎 8 組")}
          note={t(
            `Verified on-time collisions as a percentage of ${seedsPerConfig === null ? "each configuration's own seeds" : `the ${seedsPerConfig} seeds per configuration`}. ${timedOut.length ? `Only ${timedOutLabel} experienced timeouts in either solver.` : "No configuration timed out in either solver."}`,
            `${seedsPerConfig === null ? "各組自身種子數" : `每組 ${seedsPerConfig} 個種子`}內限時驗證成功的百分比。${timedOut.length ? `兩求解器皆僅在 ${timedOutLabelZh} 發生逾時。` : "兩求解器皆未發生逾時。"}`,
          )}
          exportMeta={exportMeta("formal", "success-rate")}
          min={460}
          height={310}
          option={{
            grid: { top: 44, bottom: 56, left: 56, right: 20 },
            xAxis: cat(order8.map((k) => `${k}\n(${formal.kissat[k].mask})`)),
            yAxis: { ...axis("%"), min: 0, max: 100 },
            tooltip: {
              trigger: "axis",
              formatter: (items: { dataIndex: number }[]) => {
                const name = order8[items[0].dataIndex];
                const k = formal.kissat[name];
                const c = formal.cadical[name];
                return (
                  `<strong>${variantLabel(k)}</strong><br>` +
                  `Kissat: ${k.successes}/${k.n} SAT · ${k.statuses.TIMEOUT} TIMEOUT<br>` +
                  `CaDiCaL: ${c.successes}/${c.n} SAT · ${c.statuses.TIMEOUT} TIMEOUT`
                );
              },
            },
            series: [
              {
                name: "Kissat 4.0.4",
                type: "bar",
                barMaxWidth: 22,
                itemStyle: { color: kissatColor },
                label: {
                  show: true,
                  position: "top",
                  fontSize: 10,
                  color: css("muted"),
                  formatter: (p: { value: number }) => `${fmt(p.value, 0)}%`,
                },
                // A percentage axis needs the rate, not the raw count. Scaling the
                // counts keeps the exported series free of float noise, and
                // success_rate is successes / n by construction.
                data: order8.map(
                  (k) => (100 * formal.kissat[k].successes) / formal.kissat[k].n,
                ),
              },
              {
                name: "CaDiCaL 2.2.1",
                type: "bar",
                barMaxWidth: 22,
                itemStyle: { color: cadicalColor },
                label: {
                  show: true,
                  position: "top",
                  fontSize: 10,
                  color: css("muted"),
                  formatter: (p: { value: number }) => `${fmt(p.value, 0)}%`,
                },
                // A percentage axis needs the rate, not the raw count. Scaling the
                // counts keeps the exported series free of float noise, and
                // success_rate is successes / n by construction.
                data: order8.map(
                  (k) => (100 * formal.cadical[k].successes) / formal.cadical[k].n,
                ),
              },
            ],
          }}
        />
      </div>

      <div className="between">
        <small>
          {t("Cumulative curve subset:", "累積成功曲線顯示子集：")}
        </small>
        <div className="tools" role="group" aria-label={t("Curve subset", "曲線子集")}>
          {(
            [
              ["all", t("All 8", "全部 8 組")],
              ["fast", t("B-group (fast)", "含 B 組（快）")],
              ["slow", t("No-B (slow)", "無 B 組（慢）")],
            ] as const
          ).map(([key, lbl]) => (
            <button
              key={key}
              aria-pressed={curveFilter === key}
              onClick={() => setCurveFilter(key)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      <div className="grid">
        <Chart
          title={t("Verified solving time distribution", "驗證成功求解時間分布")}
          note={
            t(
              "Paired side-by-side boxplots (min · Q1 · median · Q3 · max) of verified collisions. C (001) has 0 successes in both solvers; CaDiCaL B+C reflects wall-clock timing of 1 repeated trajectory.",
              "驗證成功試次的並列箱型圖（最小 · Q1 · 中位數 · Q3 · 最大）。C (001) 兩求解器皆 0 成功；CaDiCaL B+C 僅反映單一軌跡重複執行的牆鐘波動。",
            ) + (perfLog ? " · log₁₀" : "")
          }
          exportMeta={exportMeta("formal", "runtime-boxplot")}
          min={480}
          height={310}
          option={{
            grid: { top: 44, bottom: 56, left: 64, right: 20 },
            xAxis: cat(order8.filter((k) => k !== "C")),
            yAxis: axis("s", perfLog),
            tooltip: { trigger: "item" },
            series: [
              {
                name: "Kissat 4.0.4",
                type: "boxplot",
                itemStyle: { color: "transparent", borderColor: kissatColor },
                data: order8
                  .filter((k) => k !== "C")
                  .map((k) => box(formal.kissat[k].success_seconds)),
              },
              {
                name: "CaDiCaL 2.2.1",
                type: "boxplot",
                itemStyle: { color: "transparent", borderColor: cadicalColor },
                data: order8
                  .filter((k) => k !== "C")
                  .map((k) => box(formal.cadical[k].success_seconds)),
              },
            ],
          }}
        />
        <Chart
          title={t(
            "Cumulative success curves · Kissat (solid) vs CaDiCaL (dashed)",
            "累積成功率曲線 · Kissat（實線）vs CaDiCaL（虛線）",
          )}
          note={t(
            "Share of 100 seeds solved by elapsed time up to 300 s (log₁₀ time axis). Same colour per ABC mask.",
            "300 秒時限內隨經過時間的累積解題比例（對數₁₀時間軸）。同 ABC 組態採相同顏色。",
          )}
          exportMeta={exportMeta("formal", "cumulative-success")}
          min={460}
          height={310}
          option={{
            grid: { top: 52, bottom: 54, left: 56, right: 20 },
            legend: { type: "scroll" },
            xAxis: { ...axis("s", true), min: Math.max(0.3, minTime * 0.8), max: 300 },
            yAxis: { ...axis("%"), min: 0, max: 100 },
            tooltip: { trigger: "axis" },
            series: curveVariants.flatMap((name) => {
              const k = formal.kissat[name];
              const c = formal.cadical[name];
              const col = color(k.mask!);
              return [
                {
                  name: `${name} (K)`,
                  type: "line",
                  step: "end",
                  showSymbol: false,
                  lineStyle: { color: col, width: 2, type: "solid" },
                  itemStyle: { color: col },
                  data: [
                    [Math.max(0.3, minTime * 0.8), 0],
                    ...k.cumulative.map(([x, y]) => [x, y * 100]),
                    [300, k.success_rate * 100],
                  ],
                },
                {
                  name: `${name} (C)`,
                  type: "line",
                  step: "end",
                  showSymbol: false,
                  lineStyle: { color: col, width: 2, type: "dashed" },
                  itemStyle: { color: col },
                  data: [
                    [Math.max(0.3, minTime * 0.8), 0],
                    ...c.cumulative.map(([x, y]) => [x, y * 100]),
                    [300, c.success_rate * 100],
                  ],
                },
              ];
            }),
          }}
        />
      </div>

      <Panel
        title={t("Side-by-side outcomes · Base 8 configurations", "並列結果表 · 基礎 8 組配置")}
        note={t(
          "PAR2 charges 600 s on failure; RMST(300 s) caps failure at 300 s. Full Table 1 divides by verified successes.",
          "PAR2 對失敗計 600 秒罰分；RMST(300 s) 將失敗截尾於 300 秒。完整 Table 1 以驗證成功數為分母。",
        )}
      >
        <Table
          head={[
            t("Variant (ABC)", "變體（ABC）"),
            t("Kissat SAT / TO", "Kissat 成功／逾時"),
            t("CaDiCaL SAT / TO", "CaDiCaL 成功／逾時"),
            t("Kissat PAR2 (s)", "Kissat PAR2（秒）"),
            t("CaDiCaL PAR2 (s)", "CaDiCaL PAR2（秒）"),
            t("Kissat RMST (s)", "Kissat RMST（秒）"),
            t("CaDiCaL RMST (s)", "CaDiCaL RMST（秒）"),
            t("Kissat Med (s)", "Kissat 中位（秒）"),
            t("CaDiCaL Med (s)", "CaDiCaL 中位（秒）"),
            t("Full T1 (K / C)", "完整表 1（K / C）"),
          ]}
        >
          {order8.map((name) => {
            const k = formal.kissat[name];
            const c = formal.cadical[name];
            return (
              <tr key={name}>
                <th scope="row">
                  <Tag m={k.mask!} /> {name}
                  {c.seed_sensitivity.is_deterministic && (
                    <span className="badge badge-warn">D5</span>
                  )}
                </th>
                <td>
                  {k.successes} / {k.statuses.TIMEOUT}
                </td>
                <td>
                  {c.successes} / {c.statuses.TIMEOUT}
                </td>
                <td>{fmt(k.par2_seconds)}</td>
                <td>{fmt(c.par2_seconds)}</td>
                <td>{fmt(k.rmst_seconds)}</td>
                <td>{fmt(c.rmst_seconds)}</td>
                <td>{fmtOrDash(k.median_seconds)}</td>
                <td>{fmtOrDash(c.median_seconds)}</td>
                <td>
                  {k.successes ? `${k.full_table1}/${k.successes}` : "—"} /{" "}
                  {c.successes ? `${c.full_table1}/${c.successes}` : "—"}
                </td>
              </tr>
            );
          })}
        </Table>
      </Panel>

      {/* 3.2 Factorial Comparison */}
      <div className="section-head">
        <h2>
          {t(
            "3.2 Factorial Effects & Solver × Constraint Interactions (Family P1-D)",
            "3.2 因子效應與跨求解器交互作用（Family P1-D）",
          )}
        </h2>
        <div className="tools" role="group" aria-label={t("Factorial scale", "因子分析尺度")}>
          {(
            [
              ["par2", t("PAR2 (primary)", "PAR2（主尺度）")],
              ["capped", t("RMST 300 s (sensitivity)", "RMST 300 s（敏感度）")],
              ["ratio", t("Scale-free ratio (sensitivity)", "無尺度比值（敏感度）")],
            ] as const
          ).map(([key, lbl]) => (
            <button
              key={key}
              aria-pressed={factScale === key}
              onClick={() => setFactScale(key)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      <div className="grid">
        <Chart
          title={
            factScale === "ratio"
              ? t(
                  "Within-solver factorial effects · Ratio to solver mean PAR2",
                  "各求解器內部因子效應 · 相對各自平均 PAR2 比值",
                )
              : t(
                  `Within-solver factorial effects (${factScale === "par2" ? "PAR2" : "RMST 300 s"})`,
                  `各求解器內部因子效應（${factScale === "par2" ? "PAR2" : "RMST 300 s"}）`,
                )
          }
          note={t(
            "Shows each solver's own 7 factorial contrasts side by side (same sign pattern across both solvers). Within-Kissat statistics are post hoc prior-formal references; within-CaDiCaL is pre-specified Family P1-A′.",
            "並列呈現兩求解器各自的 7 項因子對比（兩者方向完全一致）。Kissat 內部檢定為事後參考；CaDiCaL 內部為預先指定 Family P1-A′。",
          )}
          exportMeta={exportMeta("formal", `factorial-within-${factScale}`)}
          min={460}
          height={330}
          option={{
            grid: { left: 88, right: 24, top: 44, bottom: 54 },
            xAxis: axis(factScale === "ratio" ? t("Ratio", "比值") : "s"),
            yAxis: { ...cat(FACTORS_7), inverse: true },
            tooltip: { trigger: "axis" },
            series: [
              {
                name: "Kissat 4.0.4",
                type: "bar",
                barMaxWidth: 14,
                itemStyle: { color: kissatColor },
                data: factBarKis,
              },
              {
                name: "CaDiCaL 2.2.1",
                type: "bar",
                barMaxWidth: 14,
                itemStyle: { color: cadicalColor },
                data: factBarCad,
              },
            ],
          }}
        />
        <ForestPlot
          title={
            factScale === "ratio"
              ? t(
                  "Cross-solver ratio difference (CaDiCaL − Kissat)",
                  "跨求解器無尺度比值差（CaDiCaL − Kissat）",
                )
              : t(
                  `Cross-solver effect difference · Family P1-D (${factScale === "par2" ? "PAR2" : "RMST 300 s"})`,
                  `跨求解器效應差 · Family P1-D（${factScale === "par2" ? "PAR2" : "RMST 300 s"}）`,
                )
          }
          note={
            factScale === "ratio"
              ? t(
                  "Each factorial effect divided by that solver's 8-config mean PAR2 (and B→B+Cs9+Cs10 by its own B mean). Separates overall speed scaling from structural differences; not part of the m = 8 Holm family.",
                  "各因子效應除以該求解器 8 組平均 PAR2（冗餘子句效應除以各自 B 均值），區分整體速度縮放與結構差異；不列入 m = 8 Holm 家族。",
                )
              : t(
                  "Independent two-sample Welch-t permutation (100,000 draws, Holm m = 8); uncorrected 95% independent-resampling CIs. Green/red: Holm p < 0.05; muted: no cross-solver difference detected (does not imply agreement).",
                  "獨立雙樣本 Welch-t 置換檢定（100,000 次、Holm m = 8）；未校正 95% 獨立重抽 CI。綠／紅表 Holm p < 0.05；灰色表未偵測到顯著差異（不代表兩者相等）。",
                )
          }
          unit={factScale === "ratio" ? t("Ratio Δ (C − K)", "比值差（C − K）") : "Δ (s) · CaDiCaL − Kissat"}
          rows={forestRows}
          exportMeta={exportMeta("formal", `factorial-cross-forest-${factScale}`)}
          left={182}
        />
      </div>

      <Panel
        title={t("Family P1-D · Cross-solver interaction table (m = 8)", "Family P1-D · 跨求解器交互作用表（m = 8）")}
        note={t(
          "Independent samples: runs are never paired across solvers by seed number. A Holm p ≥ 0.05 means no cross-solver difference was detected, not that the two solvers agree. Note D5: CaDiCaL B+C and B+Cs9+Cs10 carry wall-clock variation only.",
          "獨立樣本：嚴禁跨求解器以相同種子配對。Holm p ≥ 0.05 表示未偵測到跨求解器差異，不代表兩求解器一致。注意 D5：CaDiCaL 之 B+C 與 B+Cs9+Cs10 僅含牆鐘時間變異。",
        )}
      >
        <Table
          head={
            factScale === "capped"
              ? [
                  t("Contrast", "對比項"),
                  t("CaDiCaL mean (s)", "CaDiCaL 均值（秒）"),
                  t("Kissat mean (s)", "Kissat 均值（秒）"),
                  t("Diff C − K (s)", "差異 C − K（秒）"),
                  t("95% CI (s)", "95% CI（秒）"),
                  t("p Welch perm", "Welch 置換 p"),
                  t("Holm p (m=8)", "Holm p (m=8)"),
                ]
              : [
                  t("Contrast", "對比項"),
                  t("CaDiCaL mean (s)", "CaDiCaL 均值（秒）"),
                  t("Kissat mean (s)", "Kissat 均值（秒）"),
                  t("Diff C − K (s)", "差異 C − K（秒）"),
                  t("95% CI (s)", "95% CI（秒）"),
                  t("p Welch perm", "Welch 置換 p"),
                  t("Holm p (m=8)", "Holm p (m=8)"),
                  t("CaDiCaL ratio", "CaDiCaL 比值"),
                  t("Kissat ratio", "Kissat 比值"),
                  t("Ratio Δ [95% CI]", "比值差 [95% CI]"),
                ]
          }
        >
          {(factScale === "capped"
            ? formal.families.p1_d.capped
            : formal.families.p1_d.par2
          ).map((item) => (
            <tr key={item.key}>
              <th scope="row">{item.label}</th>
              <td>{signed(item.cadical_mean)}</td>
              <td>{signed(item.kissat_mean)}</td>
              <td>{signed(item.diff)}</td>
              <td>
                [{signed(item.ci95[0])}, {signed(item.ci95[1])}]
              </td>
              <td>{fmtP(item.p_perm)}</td>
              <td>
                <span
                  className={`badge ${item.p_adj < 0.05 ? "badge-accent" : "badge-muted"}`}
                >
                  {fmtP(item.p_adj)}
                </span>
              </td>
              {factScale !== "capped" && (
                <>
                  <td>{fmtOrDash(item.ratio_cadical)}</td>
                  <td>{fmtOrDash(item.ratio_kissat)}</td>
                  <td>
                    {item.ratio_diff == null || !item.ratio_ci95
                      ? "—"
                      : `${signed(item.ratio_diff)} [${signed(item.ratio_ci95[0])}, ${signed(item.ratio_ci95[1])}]`}
                  </td>
                </>
              )}
            </tr>
          ))}
        </Table>
        <details>
          <summary>
            {t(
              "Detailed within-solver families: CaDiCaL P1-A (m=8), P1-A′ (m=9), P1-C (path), W5 rule & Exploratory edges",
              "展開各求解器內部詳細統計表：CaDiCaL P1-A (m=8)、P1-A′ (m=9)、P1-C（路徑）、W5 規則與探索邊",
            )}
          </summary>
          <div className="details-body">
            <h3>{t("CaDiCaL Family P1-A · Conditional simple effects (M1, M2, M3; PAR2, m = 8)", "CaDiCaL Family P1-A · 條件簡單效應（M1、M2、M3；PAR2，m = 8）")}</h3>
            <PairedFamilyTable
              items={formal.families.p1_a.par2}
              deterministicIds={{
                both: formal.deterministic_contrast_impact.both_arms,
                one: formal.deterministic_contrast_impact.one_arm,
              }}
            />
            <h3>{t("CaDiCaL Family P1-A′ · Factorial effects & M2 reversals (PAR2, m = 9)", "CaDiCaL Family P1-A′ · 因子效應與 M2 反轉（PAR2，m = 9）")}</h3>
            <PairedFamilyTable items={formal.families.p1_a_prime.par2} />
            <h3>{t("Kissat Formal · Factorial reference (post hoc prior data, PAR2, m = 9)", "Kissat Formal · 因子效應參考（事後既有資料，PAR2，m = 9）")}</h3>
            <PairedFamilyTable items={formal.families.kissat_factorial_ref.par2} />
            <h3>{t("CaDiCaL Family P1-C · Path structure (M4, m = 2) & Frozen W5 rule on A", "CaDiCaL Family P1-C · 路徑結構（M4，m = 2）與 A 組凍結 W5 規則")}</h3>
            <PathFamilyTable items={formal.families.p1_c} n={100} />
            <p>
              {t(
                `Frozen W5 8-index rule on CaDiCaL A (pre-specified descriptive replication): Full Table 1 = ${formal.w5_rule_a.classes[0].n} (${formal.w5_rule_a.classes[0].pass8} pass 8, ${formal.w5_rule_a.classes[0].pass9} pass 9); Δe4-only = ${formal.w5_rule_a.classes[1].n} (${formal.w5_rule_a.classes[1].pass8} pass 8); counterexamples = ${formal.w5_rule_a.pass_but_deviate + formal.w5_rule_a.fail_but_conform}.`,
                `CaDiCaL A 組凍結 W5 八位元規則（預先指定描述性重現）：完整 Table 1 = ${formal.w5_rule_a.classes[0].n}（通過 8 位元 ${formal.w5_rule_a.classes[0].pass8}、通過 9 位元 ${formal.w5_rule_a.classes[0].pass9}）；僅 Δe4 偏離 = ${formal.w5_rule_a.classes[1].n}（通過 8 位元 ${formal.w5_rule_a.classes[1].pass8}）；反例數 = ${formal.w5_rule_a.pass_but_deviate + formal.w5_rule_a.fail_but_conform}。`,
              )}
            </p>
            <h3>{t("CaDiCaL Exploratory edges (not confirmatory, m = 4)", "CaDiCaL 探索邊（非確認性，m = 4）")}</h3>
            <PairedFamilyTable
              items={formal.families.exploratory_edges}
              deterministicIds={{
                both: formal.deterministic_contrast_impact.both_arms,
                one: formal.deterministic_contrast_impact.one_arm,
              }}
            />
            <p>{effectRuleNote(t)}</p>
          </div>
        </details>
      </Panel>

      {/* 3.3 Redundant Constraints */}
      <div className="section-head">
        <h2>
          {t(
            "3.3 Redundant Constraints · B → B+Cs9+Cs10 (Family P1-B / M5)",
            "3.3 零剪枝冗餘子句 · B → B+Cs9+Cs10（Family P1-B / M5）",
          )}
        </h2>
      </div>

      <div className="grid">
        <Chart
          title={t(
            "Mean PAR2 · Same-batch B, B+Cs9+Cs10 & full B+C reference",
            "平均 PAR2 · 同批次 B、B+Cs9+Cs10 與完整 B+C 參考",
          )}
          note={t(
            "Kissat uses the new Bridge batch (seeds 101–200) for B → B+Cs9+Cs10; Kissat Formal B+C is shown separately as a prior-batch reference and is never subtracted against Bridge B. CaDiCaL runs all three in one Formal batch (B+Cs9+Cs10 and B+C are D5 deterministic).",
            "Kissat 的 B → B+Cs9+Cs10 採同批新測的 Bridge 批次（seeds 101–200）；Kissat Formal B+C 僅作為既有批次參考，絕不與 Bridge B 跨批相減。CaDiCaL 三者皆在同批 Formal 中執行（其中 B+Cs9+Cs10 與 B+C 屬 D5 確定性軌跡）。",
          )}
          exportMeta={exportMeta("formal", "redundant-par2")}
          min={440}
          height={290}
          option={{
            grid: { top: 44, bottom: 52, left: 60, right: 20 },
            xAxis: cat([
              "B",
              "B+Cs9+Cs10",
              t("B+C (full ref)", "B+C（完整參考）"),
            ]),
            yAxis: axis("s"),
            tooltip: { trigger: "axis" },
            series: [
              {
                name: t("Kissat 4.0.4 (Bridge / Formal ref)", "Kissat 4.0.4（Bridge／Formal 參考）"),
                type: "bar",
                barMaxWidth: 32,
                itemStyle: { color: kissatColor },
                label: {
                  show: true,
                  position: "top",
                  color: css("text"),
                  formatter: (p: { value: number }) => fmt(p.value, 2),
                },
                data: [
                  formal.kissat_bridge["B"].par2_seconds,
                  formal.kissat_bridge["B+Cs9+Cs10"].par2_seconds,
                  {
                    value: formal.kissat["B+C"].par2_seconds,
                    itemStyle: {
                      color: "transparent",
                      borderColor: kissatColor,
                      borderWidth: 2,
                      borderType: "dashed",
                    },
                  },
                ],
              },
              {
                name: "CaDiCaL 2.2.1 (Formal)",
                type: "bar",
                barMaxWidth: 32,
                itemStyle: { color: cadicalColor },
                label: {
                  show: true,
                  position: "top",
                  color: css("text"),
                  formatter: (p: { value: number }) => fmt(p.value, 2),
                },
                data: [
                  formal.cadical["B"].par2_seconds,
                  formal.cadical["B+Cs9+Cs10"].par2_seconds,
                  formal.cadical["B+C"].par2_seconds,
                ],
              },
            ],
          }}
        />
        <ForestPlot
          title={t(
            "Redundant unit clauses · Paired ΔPAR2 & cross-solver contrast",
            "冗餘單位子句 · 同批配對 ΔPAR2 與跨求解器差",
          )}
          note={t(
            "Within-solver changes use same-batch paired seeds (never cross-batch). Cross-solver row uses independent Welch-t permutation. CaDiCaL b2 (B+Cs9+Cs10 → B+C) has both arms deterministic (D5).",
            "求解器內變化皆採同批配對種子（絕不跨批相減）；跨求解器列採獨立雙樣本 Welch-t 置換檢定。CaDiCaL b2（B+Cs9+Cs10 → B+C）雙側皆為 D5 確定性軌跡。",
          )}
          unit="ΔPAR2 (s)"
          left={195}
          exportMeta={exportMeta("formal", "redundant-forest")}
          rows={[
            {
              label: "Kissat Bridge · B → B+Cs9+Cs10",
              mean: kisRed.mean,
              ci95: kisRed.ci95,
              tone: effectTone(kisRed.label),
              detail: `${signed(kisRed.mean)} s [${signed(kisRed.ci95[0])}, ${signed(kisRed.ci95[1])}] · ${signedPct(kisRed.rel_delta)} · Holm p = ${fmtP(kisRed.p_adj_primary)}`,
            },
            {
              label: `CaDiCaL · B → B+Cs9+Cs10${d5Suffix(d5Arms("B", "B+Cs9+Cs10"))}`,
              mean: cadRed.mean,
              ci95: cadRed.ci95,
              tone: effectTone(cadRed.label),
              detail: `${signed(cadRed.mean)} s [${signed(cadRed.ci95[0])}, ${signed(cadRed.ci95[1])}] · ${signedPct(cadRed.rel_delta)} · Holm p = ${fmtP(cadRed.p_adj_primary)}`,
            },
            {
              label: `CaDiCaL · B+Cs9+Cs10 → B+C${d5Suffix(d5Arms("B+Cs9+Cs10", "B+C"))}`,
              mean: cadRedToFull.mean,
              ci95: cadRedToFull.ci95,
              tone: "accent",
              detail: `${signed(cadRedToFull.mean)} s [${signed(cadRedToFull.ci95[0])}, ${signed(cadRedToFull.ci95[1])}] · ${signedPct(cadRedToFull.rel_delta)} · ${
                d5Arms("B+Cs9+Cs10", "B+C") === 2
                  ? t("Both arms deterministic (D5)", "雙側皆確定性軌跡（D5）")
                  : t("One deterministic arm (D5)", "單側為確定性軌跡（D5）")
              }`,
            },
            {
              label: "Solver × (B → B+Cs9+Cs10)",
              mean: crossRed.diff,
              ci95: crossRed.ci95,
              tone: "accent",
              detail: `CaDiCaL − Kissat: ${signed(crossRed.diff)} s [${signed(crossRed.ci95[0])}, ${signed(crossRed.ci95[1])}] · Holm p = ${fmtP(crossRed.p_adj)} · ${t("Ratio Δ", "比值差")} ${signed(crossRed.ratio_diff ?? 0)}`,
            },
          ]}
        />
      </div>

      <Panel
        title={t("Redundant clause summary (same-batch contrasts only)", "冗餘子句統計摘要（僅限同批比較）")}
        note={t(
          "Four provably zero-pruning unit clauses (M1/M2 e8[31]=1, e9[31]=1) accelerate both solvers significantly: −53.5% in Kissat Bridge and −77.9% in CaDiCaL Formal. Notice the opposite marginal direction of adding the remaining 30 C conditions on top of B+Cs9+Cs10: CaDiCaL speeds up further to 0.674 s (−59.2%, D5 deterministic), whereas in Kissat ablation-bc it adds overhead (+24.0%).",
          "四條已證明零剪枝的單位子句（M1/M2 的 e8[31]=1、e9[31]=1）在兩求解器上皆顯著加速：Kissat Bridge 降 53.5%、CaDiCaL Formal 降 77.9%。在 B+Cs9+Cs10 之上再補其餘 30 條 C 條件時，CaDiCaL 進一步降至 0.674 秒（−59.2%，D5 確定性軌跡），與 Kissat 在 ablation-bc 中增加負荷（+24.0%）呈不同方向。",
        )}
      >
        <Table
          head={[
            t("Batch & contrast", "批次與比較"),
            t("Before → After PAR2 (s)", "前 → 後 PAR2（秒）"),
            t("Mean Δ (s) [95% CI]", "平均 Δ（秒）[95% CI]"),
            t("Relative Δ [95% CI]", "相對 Δ [95% CI]"),
            t("Holm p", "Holm p"),
            t("Label / Robustness", "分類／穩健性"),
          ]}
        >
          <tr>
            <th scope="row">Kissat Bridge (101–200) · B → B+Cs9+Cs10</th>
            <td>
              {fmt(formal.kissat_bridge["B"].par2_seconds)} →{" "}
              {fmt(formal.kissat_bridge["B+Cs9+Cs10"].par2_seconds)}
            </td>
            <td>
              {signed(kisRed.mean)} [{signed(kisRed.ci95[0])},{" "}
              {signed(kisRed.ci95[1])}]
            </td>
            <td>
              {signedPct(kisRed.rel_delta)} [
              {signedPct(kisRed.rel_ci95?.[0])},{" "}
              {signedPct(kisRed.rel_ci95?.[1])}]
            </td>
            <td>{fmtP(kisRed.p_adj_primary)}</td>
            <td>
              <EffectBadge label={kisRed.label} />{" "}
              <RobustnessBadge value={kisRed.robustness} />
            </td>
          </tr>
          <tr>
            <th scope="row">
              CaDiCaL Formal (101–200) · B → B+Cs9+Cs10{" "}
              <span className="badge badge-muted">D5×1</span>
            </th>
            <td>
              {fmt(formal.cadical["B"].par2_seconds)} →{" "}
              {fmt(formal.cadical["B+Cs9+Cs10"].par2_seconds)}
            </td>
            <td>
              {signed(cadRed.mean)} [{signed(cadRed.ci95[0])},{" "}
              {signed(cadRed.ci95[1])}]
            </td>
            <td>
              {signedPct(cadRed.rel_delta)} [
              {signedPct(cadRed.rel_ci95?.[0])},{" "}
              {signedPct(cadRed.rel_ci95?.[1])}]
            </td>
            <td>{fmtP(cadRed.p_adj_primary)}</td>
            <td>
              <EffectBadge label={cadRed.label} />{" "}
              <RobustnessBadge value={cadRed.robustness} />
            </td>
          </tr>
          <tr>
            <th scope="row">
              CaDiCaL Formal (101–200) · B+Cs9+Cs10 → B+C{" "}
              <span className="badge badge-warn">D5×2</span>
            </th>
            <td>
              {fmt(formal.cadical["B+Cs9+Cs10"].par2_seconds)} →{" "}
              {fmt(formal.cadical["B+C"].par2_seconds)}
            </td>
            <td>
              {signed(cadRedToFull.mean)} [{signed(cadRedToFull.ci95[0])},{" "}
              {signed(cadRedToFull.ci95[1])}]
            </td>
            <td>
              {signedPct(cadRedToFull.rel_delta)} [
              {signedPct(cadRedToFull.rel_ci95?.[0])},{" "}
              {signedPct(cadRedToFull.rel_ci95?.[1])}]
            </td>
            <td>{fmtP(cadRedToFull.p_adj_primary)}</td>
            <td>
              <EffectBadge label={cadRedToFull.label} />{" "}
              <RobustnessBadge value={cadRedToFull.robustness} />
            </td>
          </tr>
        </Table>
      </Panel>

      {/* 3.4 Solver Behavior & Seed Sensitivity */}
      <div className="section-head">
        <h2>
          {t(
            "3.4 Solver Behavior & Seed Sensitivity (Decision D5)",
            "3.4 求解器行為與種子敏感度（決議 D5）",
          )}
        </h2>
        <div className="tools">
          <div className="tools" role="group" aria-label={t("Behavior counter", "行為計數")}>
            {(["conflicts", "decisions", "propagations"] as const).map((f) => (
              <button
                key={f}
                aria-pressed={behaviorField === f}
                onClick={() => setBehaviorField(f)}
              >
                {fieldLabel(f)}
              </button>
            ))}
          </div>
          <Scale log={behaviorLog} set={setBehaviorLog} />
        </div>
      </div>

      <div className="grid">
        <Chart
          title={t(
            "CaDiCaL D5: Execution repetitions vs distinct observed trajectories",
            "CaDiCaL D5：執行重複次數 vs 相異觀測搜尋軌跡數",
          )}
          note={t(
            "Each Formal variant ran 100 seeds. B+C and B+Cs9+Cs10 produced only 1 distinct trajectory (identical conflicts, decisions, propagations and witness across all 100 runs); timing spread is wall-clock fluctuation only. Distinct conflict counts alone do not prove statistical independence.",
            "每個 Formal 變體皆執行 100 個 seeds。B+C 與 B+Cs9+Cs10 僅產生 1 條相異搜尋軌跡（100 次執行的衝突、決策、傳播與 witness 全數相同），耗時差異僅來自牆鐘波動。相異衝突數本身亦不足以證明統計獨立性。",
          )}
          exportMeta={exportMeta("formal", "d5-trajectories")}
          min={460}
          height={300}
          option={{
            grid: { top: 44, bottom: 56, left: 56, right: 20 },
            xAxis: cat(order9),
            yAxis: { ...axis(t("Count", "數量")), min: 0, max: 105 },
            tooltip: {
              trigger: "axis",
              formatter: (items: { dataIndex: number }[]) => {
                const name = order9[items[0].dataIndex];
                const ss = formal.cadical[name].seed_sensitivity;
                return (
                  `<strong>${name}</strong><br>` +
                  `${t("Execution repetitions", "執行重複次數")}: ${ss.runs}<br>` +
                  `${t("Distinct trajectories", "相異搜尋軌跡")}: ${ss.distinct_trajectories}<br>` +
                  `${t("Distinct witnesses / SAT", "相異 witness／SAT")}: ${ss.distinct_witnesses} / ${ss.sat_runs}<br>` +
                  `${t("Time min / med / max", "耗時 最小／中位／最大")}: ${fmt(ss.time_min)} / ${fmt(ss.time_median)} / ${fmt(ss.time_max)} s`
                );
              },
            },
            series: [
              {
                name: t("Execution repetitions", "執行重複次數"),
                type: "bar",
                barMaxWidth: 20,
                itemStyle: { color: css("border") },
                data: order9.map((k) => formal.cadical[k].seed_sensitivity.runs),
              },
              {
                name: t("Distinct trajectories", "相異搜尋軌跡"),
                type: "bar",
                barMaxWidth: 20,
                data: order9.map((k) => {
                  const ss = formal.cadical[k].seed_sensitivity;
                  return dot(
                    ss.distinct_trajectories,
                    ss.is_deterministic ? warnColor : cadicalColor,
                  );
                }),
              },
              {
                name: t("Distinct witnesses", "相異 witness"),
                type: "bar",
                barMaxWidth: 20,
                itemStyle: { color: kissatColor },
                data: order9.map(
                  (k) => formal.cadical[k].seed_sensitivity.distinct_witnesses,
                ),
              },
            ],
          }}
        />
        <Chart
          title={
            t("Median ", "中位數 · ") +
            fieldLabel(behaviorField) +
            " · Kissat vs CaDiCaL"
          }
          note={
            t(
              `Pooled median across all ${behaviorRuns} runs per configuration. TIMEOUT counts are censored at ${behaviorTimeout} s and do not measure intrinsic difficulty. Kissat B+Cs9+Cs10 is from the Bridge batch.`,
              `各配置全部 ${behaviorRuns} 次執行的彙總中位數。TIMEOUT 計數於 ${behaviorTimeout} 秒截尾，不可解讀為問題固有難度。Kissat 的 B+Cs9+Cs10 取自 Bridge 批次。`,
            ) + (behaviorLog ? " · log₁₀" : "")
          }
          exportMeta={exportMeta("formal", `behavior-${behaviorField}`)}
          min={460}
          height={300}
          option={{
            grid: { top: 44, bottom: 56, left: 68, right: 20 },
            xAxis: cat(order9),
            yAxis: {
              ...axis("", behaviorLog),
              axisLabel: {
                formatter: (v: number) => compactNum(v),
              },
            },
            tooltip: { trigger: "axis" },
            series: [
              {
                name: "Kissat 4.0.4",
                type: "bar",
                barMaxWidth: 20,
                itemStyle: { color: kissatColor },
                data: order9.map((k) =>
                  k === "B+Cs9+Cs10"
                    ? formal.kissat_bridge[k].solver_stats.all[behaviorField]
                        .median
                    : formal.kissat[k].solver_stats.all[behaviorField].median,
                ),
              },
              {
                name: "CaDiCaL 2.2.1",
                type: "bar",
                barMaxWidth: 20,
                itemStyle: { color: cadicalColor },
                data: order9.map(
                  (k) => formal.cadical[k].solver_stats.all[behaviorField].median,
                ),
              },
            ],
          }}
        />
      </div>

      <Panel
        title={t(
          "Seed sensitivity & resource monitor summary (Formal)",
          "種子敏感度與資源監測摘要（Formal）",
        )}
        note={t(
          `TIMEOUT counters are censored at ${behaviorTimeout} s and do not bound rerun difficulty. Peak RSS is a resource monitor only (CaDiCaL stdout MB vs Kissat process RSS). Individual runs are never paired by seed number across solvers.`,
          `TIMEOUT 計數於 ${behaviorTimeout} 秒停止時截尾，不代表重跑難度下界。Peak RSS 僅為資源監測指標（CaDiCaL 標準輸出 MB vs Kissat 程序 RSS）。不跨求解器比較相同 seed 編號的個別試次。`,
        )}
      >
        <Table
          head={[
            t("Variant", "變體"),
            t("CaDiCaL reps / distinct traj.", "CaDiCaL 重複／相異軌跡"),
            t("CaDiCaL distinct witnesses", "CaDiCaL 相異 witness"),
            t("CaDiCaL time SD (s)", "CaDiCaL 耗時標準差（秒）"),
            t("CaDiCaL med conflicts", "CaDiCaL 衝突中位"),
            t("Kissat med conflicts", "Kissat 衝突中位"),
            t("CaDiCaL peak RSS (MiB)", "CaDiCaL 峰值 RSS"),
            t("Kissat peak RSS (MiB)", "Kissat 峰值 RSS"),
            t("Trajectory status", "軌跡狀態"),
          ]}
        >
          {order9.map((name) => {
            const c = formal.cadical[name];
            const k =
              name === "B+Cs9+Cs10"
                ? formal.kissat_bridge[name]
                : formal.kissat[name];
            const ss = c.seed_sensitivity;
            return (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>
                  {ss.runs} / {ss.distinct_trajectories}
                </td>
                <td>
                  {ss.distinct_witnesses} / {ss.sat_runs}
                </td>
                <td>{fmtOrDash(ss.time_sd, 3)}</td>
                <td>
                  {compactNum(c.solver_stats.all.conflicts.median)} (
                  {c.solver_stats.all.conflicts.n})
                </td>
                <td>
                  {compactNum(k.solver_stats.all.conflicts.median)} (
                  {k.solver_stats.all.conflicts.n})
                </td>
                <td>{fmtOrDash(c.solver_stats.all.max_rss_bytes.peak_mib, 1)}</td>
                <td>{fmtOrDash(k.solver_stats.all.max_rss_bytes.peak_mib, 1)}</td>
                <td>
                  {ss.is_deterministic ? (
                    <span className="badge badge-warn">
                      {t("1 trajectory repeated 100× (wall-clock only)", "單一軌跡重複 100×（僅牆鐘波動）")}
                    </span>
                  ) : c.statuses.TIMEOUT === c.n ? (
                    <span className="badge badge-muted">
                      {t("100% censored at 300 s", "全數於 300 s 截尾")}
                    </span>
                  ) : (
                    <span className="badge badge-ok">
                      {t("Seed-varying search", "隨種子變化搜尋")}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </Table>
        <p className="meta-line">
          CaDiCaL {meta.cadical_formal.solver_version} (commit{" "}
          <code>{meta.cadical_formal.solver_commit.slice(0, 12)}</code>,{" "}
          {meta.cadical_formal.solver_compiler}, options{" "}
          <code>{meta.cadical_formal.solver_options.join(" ") || "default"}</code>) ·{" "}
          {meta.cadical_formal.environment.cpu} ·{" "}
          {meta.cadical_formal.environment.os}
        </p>
      </Panel>
    </>
  );
}

function CrossSolverPilot({ data }: { data: CrossSolverData }) {
  const { t } = useApp();
  const { pilot, meta, variant_order_8: order8, variant_order_9: order9 } = data;
  const kissatColor = css("accent");
  const cadicalColor = css("ok");
  const cadWins = order9.reduce((a, k) => a + pilot.cadical[k].successes, 0);
  const kisWins = order8.reduce((a, k) => a + pilot.kissat[k].successes, 0);
  const pilotSeeds = meta.cadical_pilot.seeds;
  const cadPilotRuns = order9.reduce((a, k) => a + pilot.cadical[k].n, 0);
  const kisPilotRuns = order8.reduce((a, k) => a + pilot.kissat[k].n, 0);
  return (
    <>
      <Panel
        title={t(
          "Pilot Gate · Seeds 1–5, 60 s timeout (strictly separated from Formal)",
          "Pilot 驗證閘門 · Seeds 1–5、60 秒時限（與 Formal 嚴格分離）",
        )}
      >
        <div className="stats">
          <div>
            <small>
              {t(
                `CaDiCaL Pilot (${order9.length} × ${meta.cadical_pilot.seeds.length})`,
                `CaDiCaL Pilot（${order9.length} × ${meta.cadical_pilot.seeds.length}）`,
              )}
            </small>
            <strong>
              {cadWins} / {cadPilotRuns}
            </strong>
          </div>
          <div>
            <small>
              {t(
                `Kissat Pilot (${order8.length} × ${meta.kissat_pilot.seeds.length})`,
                `Kissat Pilot（${order8.length} × ${meta.kissat_pilot.seeds.length}）`,
              )}
            </small>
            <strong>
              {kisWins} / {kisPilotRuns}
            </strong>
          </div>
          <div>
            <small>{t("Seeds", "種子範圍")}</small>
            <strong>
              {pilotSeeds[0]}–{pilotSeeds.at(-1)}
            </strong>
          </div>
          <div>
            <small>{t("Time limit", "時間上限")}</small>
            <strong>{meta.cadical_pilot.timeout_seconds} s</strong>
          </div>
        </div>
        <p>
          {t(
            "Pilot batches serve exclusively for pipeline verification and Decision D5 seed-sensitivity diagnostics before locking Formal options. Never pool Pilot runs with Formal statistics.",
            "Pilot 批次僅供管線驗收與鎖定 Formal 選項前的決議 D5 種子敏感度診斷使用，絕不與 Formal 統計混合。",
          )}
        </p>
      </Panel>

      <Chart
        title={t("Pilot Mean PAR2 (60 s timeout, 120 s penalty)", "Pilot 平均 PAR2（60 秒時限、120 秒罰分）")}
        note={t(
          "n = 5 seeds per configuration. Kissat Pilot tested the base 8 configurations; CaDiCaL Pilot also included B+Cs9+Cs10.",
          "每組 n = 5 個種子。Kissat Pilot 測試基礎 8 組；CaDiCaL Pilot 另含 B+Cs9+Cs10。",
        )}
        exportMeta={exportMeta("pilot", "par2")}
        min={460}
        height={290}
        option={{
          grid: { top: 44, bottom: 52, left: 60, right: 20 },
          xAxis: cat(order9),
          yAxis: axis("s"),
          tooltip: { trigger: "axis" },
          series: [
            {
              name: "Kissat 4.0.4 Pilot",
              type: "bar",
              barMaxWidth: 22,
              itemStyle: { color: kissatColor },
              data: order9.map((k) =>
                k in pilot.kissat ? pilot.kissat[k].par2_seconds : null,
              ),
            },
            {
              name: "CaDiCaL 2.2.1 Pilot",
              type: "bar",
              barMaxWidth: 22,
              itemStyle: { color: cadicalColor },
              data: order9.map((k) => pilot.cadical[k].par2_seconds),
            },
          ],
        }}
      />

      <Panel
        title={t("CaDiCaL Pilot · Decision D5 seed diagnostics", "CaDiCaL Pilot · 決議 D5 種子診斷表")}
        note={t(
          "B+C and B+Cs9+Cs10 repeated 1 identical trajectory (1,011 and 7,175 conflicts, identical witness SHA-256) across all 5 seeds; timed-out runs vary with wall clock.",
          "B+C 與 B+Cs9+Cs10 在全部 5 個 seeds 下重複單一軌跡（1,011 與 7,175 次衝突、相同 witness SHA-256）；逾時試次隨牆鐘浮動。",
        )}
      >
        <Table
          head={[
            t("Variant", "變體"),
            t("SAT / 5", "成功／5"),
            t("PAR2 (s)", "PAR2（秒）"),
            t("Distinct conflicts", "相異衝突數"),
            t("Distinct decisions", "相異決策數"),
            t("Distinct propagations", "相異傳播數"),
            t("Distinct witnesses / SAT", "相異 witness／SAT"),
          ]}
        >
          {order9.map((name) => {
            const v = pilot.cadical[name];
            const ss = v.seed_sensitivity;
            return (
              <tr key={name}>
                <th scope="row">
                  {name}{" "}
                  {ss.is_deterministic && (
                    <span className="badge badge-warn">D5</span>
                  )}
                </th>
                <td>{v.successes} / 5</td>
                <td>{fmt(v.par2_seconds)}</td>
                <td>{ss.distinct_conflicts}</td>
                <td>{ss.distinct_decisions}</td>
                <td>{ss.distinct_propagations}</td>
                <td>
                  {ss.distinct_witnesses} / {ss.sat_runs}
                </td>
              </tr>
            );
          })}
        </Table>
        <details>
          <summary>
            {t("Inspect all 45 CaDiCaL Pilot runs", "展開全部 45 筆 CaDiCaL Pilot 試次紀錄")}
          </summary>
          <div className="details-body">
            <Table
              head={[
                t("Variant", "變體"),
                t("Seed", "種子"),
                t("Status", "狀態"),
                t("Seconds", "秒數"),
                t("Conflicts", "衝突數"),
                t("Decisions", "決策數"),
                t("Propagations", "傳播數"),
                "Witness SHA-256",
              ]}
            >
              {pilot.seed_diagnostics.map((r) => (
                <tr key={`${r.variant}-${r.seed}`}>
                  <th scope="row">{r.variant}</th>
                  <td>{r.seed}</td>
                  <td>{r.status}</td>
                  <td>{fmt(r.seconds)}</td>
                  <td>{r.conflicts?.toLocaleString("en-US") ?? "—"}</td>
                  <td>{r.decisions?.toLocaleString("en-US") ?? "—"}</td>
                  <td>{r.propagations?.toLocaleString("en-US") ?? "—"}</td>
                  <td>
                    <code>{r.witness_sha256 ?? "—"}</code>
                  </td>
                </tr>
              ))}
            </Table>
          </div>
        </details>
        <p className="meta-line">
          CaDiCaL {meta.cadical_pilot.solver_version} ·{" "}
          {meta.cadical_pilot.environment.cpu} ·{" "}
          {meta.cadical_pilot.environment.os}
        </p>
      </Panel>
    </>
  );
}

function CrossSolverSources() {
  const { t } = useApp();
  return (
    <Panel title={t("Sources & reports (P1)", "資料來源與報告（P1）")}>
      <ul className="followup-sources">
        <li>
          <a href={sourceRoot + "experiments/followups-v2/cadical-formal/cross_solver_comparison.md"}>
            {t("Cross-solver comparison (Family P1-D)", "跨求解器比較報表（Family P1-D）")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "experiments/followups-v2/cadical-formal/report.md"}>
            {t("CaDiCaL Formal report", "CaDiCaL Formal 報表")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "experiments/followups-v2/cadical-pilot/report.md"}>
            {t("CaDiCaL Pilot report", "CaDiCaL Pilot 報表")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "experiments/followups-v2/kissat-bridge-101-200/report.md"}>
            {t("Kissat Bridge report", "Kissat Bridge 報表")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "followups/round2/FOLLOWUP_P1_CADICAL.md"}>
            {t("P1 Study Plan", "P1 專項計畫")}
          </a>
        </li>
        <li>
          <a href={sourceRoot + "followups/round2/FOLLOWUP_P1_SEED_DIAGNOSTIC.md"}>
            {t("Decision D5 Seed Diagnostic", "決議 D5 種子診斷紀錄")}
          </a>
        </li>
      </ul>
    </Panel>
  );
}
