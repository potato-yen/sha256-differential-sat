import { useState } from "react";
import { Chart, axis, cat, dot } from "./chart";
import {
  type Summary,
  type Run,
  useApp,
  fmt,
  pct,
  Tag,
  Table,
  Panel,
  group,
  masks,
  github,
  color,
  css,
  Runs,
  Picks,
  Scale,
  box,
} from "./shared";
import { Pair } from "./factorial";
type Props = { s: Summary };
function Rates({
  s,
  list,
  log = false,
}: {
  s: Summary;
  list: string[];
  log?: boolean;
}) {
  const { t } = useApp(),
    c = s.configs;
  const n = "n = " + s.seeds.length + " / " + t("configuration", "配置");
  return (
    <div className="grid">
      <Chart
        title={t("Collision success & path recovery", "碰撞成功率與路徑恢復率")}
        note={n + " · " + t("Both use all runs (%)", "分母皆為全部試次 (%)")}
        option={{
          xAxis: cat(list),
          yAxis: { ...axis("%"), max: 100 },
          series: [
            {
              name: t("Collision success", "碰撞成功"),
              type: "bar",
              barMaxWidth: 24,
              data: list.map((m) =>
                dot(100 * c[m].collision_success_rate, color(m)),
              ),
            },
            {
              name: t("Table 1 recovery", "Table 1 恢復"),
              type: "bar",
              barMaxWidth: 24,
              data: list.map((m) => ({
                value: 100 * c[m].reference_path_recovery_rate,
                itemStyle: {
                  color: "transparent",
                  borderColor: color(m),
                  borderWidth: 2,
                },
              })),
            },
          ],
          legend: {
            data: [
              {
                name: t("Collision success", "碰撞成功"),
                icon: "rect",
                itemStyle: { color: css("muted") },
              },
              {
                name: t("Table 1 recovery", "Table 1 恢復"),
                icon: "emptyRect",
                itemStyle: {
                  borderColor: css("muted"),
                  borderWidth: 2,
                  color: css("surface"),
                },
              },
            ],
          },
          tooltip: { trigger: "axis", confine: true },
        }}
      />
      <Chart
        title={t("Mean PAR2 cost", "平均 PAR2 成本")}
        note={
          n +
          " · " +
          t("Failure penalty", "失敗罰分") +
          " " +
          2 * s.timeout_seconds +
          " s" +
          (log ? " · log₁₀" : "")
        }
        option={{
          xAxis: cat(list),
          yAxis: axis("s", log),
          series: [
            {
              type: "bar",
              barMaxWidth: 36,
              label: {
                show: true,
                position: "top",
                color: css("text"),
                formatter: (p: { value: number }) => fmt(p.value, 1),
              },
              data: list.map((m) => dot(c[m].par2_seconds, color(m))),
            },
          ],
        }}
      />
    </div>
  );
}
export function Overview({ s }: Props) {
  const { t, go, phase } = useApp(),
    cfg = s.configs,
    groups = Object.values(cfg);
  const successes = groups.reduce((a, x) => a + x.successes, 0),
    total = groups.reduce((a, x) => a + x.n, 0);
  const sorted = [...masks].sort(
      (a, b) => cfg[a].par2_seconds - cfg[b].par2_seconds,
    ),
    low = sorted[0],
    high = sorted[7];
  const base = github + "/blob/main/docs/";
  return (
    <>
      <p>
        {t(
          "How do message, state and auxiliary constraints affect SAT collision search in 18-step SHA-256?",
          "訊息、狀態與輔助約束如何影響 18 步 SHA-256 的 SAT 碰撞搜尋？",
        )}
      </p>
      <div className="stats">
        {[
          [t("Experiment runs", "實驗次數"), total],
          [t("Verified on time", "時限內驗證成功"), successes],
          [t("Seeds per configuration", "各配置種子數"), s.seeds.length],
          [t("Time limit", "時間上限"), s.timeout_seconds + " s"],
        ].map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <Rates s={s} list={masks} />
      <Panel
        title={t("Configuration results", "各配置結果")}
        note={t(
          "On-time verified SAT only. Conformity and Group C use successful collisions. Median time excludes failures.",
          "僅計時限內驗證通過的 SAT。路徑與 C 符合率以成功碰撞為分母，中位數排除失敗。",
        )}
      >
        <Table
          head={[
            "ABC",
            t("Factors", "因子"),
            t("Success", "成功率"),
            t("Recovery", "恢復率"),
            t("Conformity", "路徑符合率"),
            t("Group C", "C 符合率"),
            "PAR2 (s)",
            t("Median (s)", "中位數 (s)"),
            "TIMEOUT %",
          ]}
        >
          {masks.map((m) => {
            const x = cfg[m];
            return (
              <tr key={m}>
                <td>
                  <button onClick={() => go({ page: "factorial", mask: m })}>
                    <Tag m={m} />
                  </button>
                </td>
                <td>{m === "000" ? t("Baseline", "基準") : group(m)}</td>
                <td>{pct(x.collision_success_rate)}</td>
                <td>{pct(x.reference_path_recovery_rate)}</td>
                <td>{pct(x.conditional_path_conformity)}</td>
                <td>{pct(x.group_c_rate)}</td>
                <td>{fmt(x.par2_seconds)}</td>
                <td>{fmt(x.median_seconds)}</td>
                <td>{pct(x.timeout_rate)}</td>
              </tr>
            );
          })}
        </Table>
      </Panel>
      <div className="grid">
        <Panel title={t("Observed results", "量測觀察")}>
          <p>
            {t(
              "Configurations with all seeds successful",
              "全部種子成功的配置",
            )}{" "}
            ·{" "}
            {masks.filter((m) => cfg[m].successes === cfg[m].n).join(", ") ||
              "—"}
          </p>
          <p>
            {t("Lowest and highest mean PAR2", "最低與最高平均 PAR2")} · {low} (
            {fmt(cfg[low].par2_seconds)} s) → {high} (
            {fmt(cfg[high].par2_seconds)} s). {t("Cost ratio", "成本比")}{" "}
            {fmt(cfg[high].par2_seconds / cfg[low].par2_seconds, 2)}×.{" "}
            {t(
              "Penalties are included. This ratio does not measure speedup or establish a search mechanism.",
              "包含失敗罰分，不能解讀為速度倍數或搜尋機制的證明。",
            )}
          </p>
        </Panel>
        <Panel title={t("Experimental design", "實驗設計")}>
          <p>
            {t(
              "Two distinct 512-bit blocks, shared standard IV, no padding, equal final states. Sanadhya & Sarkar (2008) Table 1 defines A (W0–17 XOR) and B (post-step a, e XOR). C uses only the selected Table 2 subset, 32 bit conditions per message.",
              "兩個相異 512 位元區塊，共用標準 IV，無填充，末狀態相等。Sanadhya & Sarkar (2008) Table 1 定義 A（W0–17 XOR）與 B（每步後 a、e XOR）。C 僅採用 Table 2 選定子集，每則訊息 32 項位元條件。",
            )}
          </p>
          <small>
            Kissat {s.solver_version} · {s.workers} workers · seeds {s.seeds[0]}
            –{s.seeds.at(-1)}
            <br />
            {s.environment.cpu} ·{" "}
            {fmt(s.environment.memory_limit_bytes / 2 ** 30, 1)} GiB ·{" "}
            {s.environment.os}
          </small>
        </Panel>
      </div>
      <Panel title={t("Scope & sources", "研究範圍與來源")}>
        <p>
          {t(
            "One CNF per configuration (cnf_sha256). Seeds vary solver randomness only. Findings apply only to this 18-step path, encoding and Kissat version, with no extrapolation to full SHA-256, other steps, paths or solvers. Absolute times reflect this environment and should not be compared directly across hardware, encodings or solver settings. Within-experiment relative effects may also depend on encoding, solver and concurrent load.",
            "每個配置只有單一 CNF（cnf_sha256），seed 只改變求解器隨機性。結論僅限本研究 18 步、同一文獻路徑、編碼與上述 Kissat 版本，不外推至完整 SHA-256、其他步數、路徑或求解器。絕對時間反映本環境成本，不宜直接與不同硬體、編碼或求解器設定比較。研究主要關注受控環境內的相對效應，仍可能受編碼、求解器及並行負載影響。",
          )}
        </p>
        <div className="tools">
          <a href={base + "proposal/Inforrmation_Security_Final_Proposal.pdf"}>
            {t("Proposal", "提案")}
          </a>
          {["2008-142", "23590", "paper5"].map((x, i) => (
            <a key={x} href={base + "references/" + x + ".pdf"}>
              {["Sanadhya & Sarkar", "Davydov et al.", "Alamgir et al."][i]}
            </a>
          ))}
          <a href={github + "/tree/main/docs/experiments/" + phase}>
            {t("Raw data", "原始資料")}
          </a>
        </div>
      </Panel>
      <Panel
        title={t("Extended studies (reported apart from Core Formal)", "延伸研究（與核心正式實驗分開報告）")}
        note={t(
          "Core Formal (Kissat 4.0.4, 800 runs, seeds 101–200) and Core Pilot (40 runs, seeds 1–5) remain strictly separated from the follow-up layers below.",
          "核心 Formal（Kissat 4.0.4、800 次、seeds 101–200）與核心 Pilot（40 次、seeds 1–5）與以下各補充研究層級嚴格分開統計。",
        )}
      >
        <div className="entry-links">
          <a className="entry-link" href="#cross-solver">
            <strong>{t("Round 2 · Cross-Solver Analysis (P1)", "第二輪 · 跨求解器分析（P1）")}</strong>
            <small>
              {t(
                "CaDiCaL 2.2.1 (900 formal + 45 pilot) vs Kissat 4.0.4 + Kissat Bridge (200) · Decision D5",
                "CaDiCaL 2.2.1（900 formal + 45 pilot）vs Kissat 4.0.4 + Kissat Bridge（200）· 決議 D5",
              )}
            </small>
          </a>
          <a className="entry-link" href="#followups?plan=ablation">
            <strong>{t("Round 2 · Constraint Ablation (P2)", "第二輪 · 約束消融實驗（P2）")}</strong>
            <small>
              {t(
                "Pre-specified B-background (800 runs) & A-background (400 runs) ablations, seeds 301–400",
                "預先指定 B 背景（800 次）與 A 背景（400 次）消融實驗，seeds 301–400",
              )}
            </small>
          </a>
          <a className="entry-link" href="#followups?plan=propagation">
            <strong>{t("Round 2 · Propagation Mechanism (P3)", "第二輪 · Level-0 傳播機制（P3）")}</strong>
            <small>
              {t(
                "Read-only Kissat probe: Pure BCP, preprocessing (+ complete sweeping) & 20-seed search",
                "唯讀 Kissat 探針：Pure BCP、初始預處理（含無上限 sweeping）與 20-seed 搜尋事件",
              )}
            </small>
          </a>
          <a className="entry-link" href="#followups">
            <strong>{t("Round 1 · Exploratory Trials", "第一輪 · 探索實驗")}</strong>
            <small>
              {t(
                "4 exploratory Kissat batches (7,100 runs, seeds 201–300): W5, B Decomposition, C Context, C Random",
                "4 個 Kissat 探索批次（7,100 次、seeds 201–300）：W5、B 拆解、C 背景、C 隨機對照",
              )}
            </small>
          </a>
        </div>
      </Panel>
    </>
  );
}
export function Performance({ s }: Props) {
  const [list, set] = useState(masks),
    [log, scale] = useState(false);
  const { t } = useApp();
  return (
    <>
      <div className="between">
        <Picks list={list} set={set} />
        <Scale log={log} set={scale} />
      </div>
      {!list.length ? (
        <p>{t("Select a configuration", "請選擇配置")}</p>
      ) : (
        <>
          <Rates s={s} list={list} log={log} />
          <div className="grid">
            {!list.some((m) => s.configs[m].successes) ? (
              <Panel title={t("Successful runtime", "成功求解時間")}>
                N/A · n = 0
              </Panel>
            ) : (
              <Chart
                title={t("Successful runtime", "成功求解時間")}
                note={
                  t(
                    "Min · Q1 · median · Q3 · max, inclusive quantiles.",
                    "最小值、Q1、中位數、Q3、最大值，含端點分位數。",
                  ) +
                  (log ? " log₁₀" : "") +
                  " n = " +
                  list.map((m) => m + " " + s.configs[m].successes).join(" / ")
                }
                option={{
                  xAxis: cat(list),
                  yAxis: axis("s", log),
                  series: [
                    {
                      type: "boxplot",
                      data: list.map((m) => ({
                        value: box(s.configs[m].success_seconds),
                        itemStyle: { color: color(m), borderColor: color(m) },
                      })),
                    },
                  ],
                }}
              />
            )}
            <Chart
              title={t("Cumulative success", "累積成功率")}
              note={
                "n = " +
                s.seeds.length +
                " / ABC · " +
                t("All runs", "全部試次") +
                (log ? " · log₁₀" : "")
              }
              option={{
                xAxis: {
                  ...axis("s", log),
                  min: log ? undefined : 0,
                  max: s.timeout_seconds,
                },
                yAxis: { ...axis("%"), max: 100 },
                grid: { top: 58 },
                series: list.map((m) => ({
                  type: "line",
                  name: m,
                  color: color(m),
                  step: "end",
                  showSymbol: false,
                  data: [
                    [
                      log
                        ? Math.min(
                            ...Object.values(s.configs).flatMap(
                              (x) => x.success_seconds,
                            ),
                          )
                        : 0,
                      0,
                    ],
                    ...s.configs[m].cumulative.map(([x, y]) => [x, y * 100]),
                    [
                      s.timeout_seconds,
                      s.configs[m].collision_success_rate * 100,
                    ],
                  ],
                })),
              }}
            />
          </div>
          <Runs>
            {(rows) => (
              <Runtime
                s={s}
                rows={rows.filter((r) => list.includes(r.config))}
                list={list}
                log={log}
              />
            )}
          </Runs>
          <Pair />
          <Panel
            title={t("Related extended studies", "相關延伸研究")}
            note={t(
              "Explore cross-solver replication and pre-specified constraint ablations (reported apart from Core Formal).",
              "前往查看跨求解器複現與預先指定約束消融實驗（與核心正式實驗分開報告）。",
            )}
          >
            <div className="tools">
              <a href="#cross-solver">
                {t("Cross-Solver Performance (P1) →", "跨求解器效能比較（P1）→")}
              </a>
              <a href="#followups?plan=ablation">
                {t("Constraint Ablation (P2) →", "約束消融分析（P2）→")}
              </a>
              <a href="#followups?plan=propagation">
                {t("Level-0 Propagation Probe (P3) →", "Level-0 傳播機制（P3）→")}
              </a>
            </div>
          </Panel>
        </>
      )}
    </>
  );
}
function Runtime({
  s,
  rows,
  list,
  log,
}: {
  s: Summary;
  rows: Run[];
  list: string[];
  log: boolean;
}) {
  const { t, go } = useApp(),
    [limit, set] = useState(s.timeout_seconds);
  const data = rows.map((r) => [
    s.seeds.indexOf(r.seed),
    list.indexOf(r.config),
    r.solver_seconds,
  ]);
  const point = (v: number[]) =>
    rows.find((r) => r.config === list[v[1]] && r.seed === s.seeds[v[0]])!;
  return (
    <>
      <div className="runtime">
        <Chart
          title={t("Runtime by seed", "各種子求解時間")}
          data={rows.map(({ config, seed, status, solver_seconds }) => ({
            config,
            seed,
            status,
            solver_seconds,
          }))}
          min={Math.max(320, s.seeds.length * 15)}
          keepMin
          height={155 + list.length * 32}
          note={
            "n = " +
            rows.length +
            " · SAT ▪ / TIMEOUT × · " +
            t("Elapsed seconds", "實際經過秒數") +
            (log ? " · log₁₀" : "")
          }
          click={(v) => go({ mask: list[v[1]], seed: s.seeds[v[0]] })}
          option={{
            grid: { top: 12, bottom: 92 },
            legend: { show: false },
            xAxis: {
              ...cat(s.seeds),
              axisLabel: {
                interval: s.seeds.length > 10 ? 4 : 0,
                showMaxLabel: true,
              },
            },
            yAxis: cat(list),
            tooltip: {
              appendTo: "body",
              confine: false,
              position: ([x, y]: number[], _: unknown, el: HTMLElement) => {
                const rect = document
                  .querySelector(".runtime [role=img]")!
                  .getBoundingClientRect();
                const left = Math.max(
                  8,
                  Math.min(
                    window.innerWidth - el.offsetWidth - 8,
                    rect.left + x + 12,
                  ),
                );
                return [left - rect.left, y + 14];
              },
              formatter: ({ value: v }: { value: number[] }) => {
                const r = point(v);
                return (
                  r.config +
                  " · seed " +
                  r.seed +
                  " · " +
                  r.status +
                  " · " +
                  fmt(r.solver_seconds) +
                  " s"
                );
              },
            },
            visualMap: {
              show: true,
              dimension: 2,
              text: [
                s.timeout_seconds + " s",
                log
                  ? fmt(Math.min(...rows.map((r) => r.solver_seconds)), 2) +
                    " s"
                  : "0 s",
              ],
              textStyle: { color: css("text") },
              orient: "horizontal",
              bottom: 0,
              left: "center",
              min: log
                ? Math.log10(Math.min(...rows.map((r) => r.solver_seconds)))
                : 0,
              max: log
                ? Math.log10(
                    Math.max(
                      s.timeout_seconds,
                      ...rows.map((r) => r.solver_seconds),
                    ),
                  )
                : Math.max(
                    s.timeout_seconds,
                    ...rows.map((r) => r.solver_seconds),
                  ),
              formatter: (x: number) => fmt(log ? 10 ** x : x, 1) + " s",
              inRange: { color: [css("border"), css("accent")] },
            },
            series: [
              {
                type: "heatmap",
                data: data.map((v, i) => ({
                  value: [v[0], v[1], log ? Math.log10(v[2]) : v[2]],
                  label: {
                    show: rows[i].censored,
                    formatter: "×",
                    color: css("canvas"),
                    fontWeight: "bold",
                  },
                })),
              },
            ],
          }}
        />
      </div>
      <Panel
        title={t("Timeout sensitivity", "時限敏感度")}
        note={t(
          "Post-hoc exploratory censoring of existing runs. No reruns. Late SAT remains excluded.",
          "事後探索性截尾分析，未重新實驗。排除 Late SAT。",
        )}
      >
        <label>
          {t("Threshold", "門檻")}{" "}
          <input
            type="range"
            min="0.1"
            step="0.1"
            max={s.timeout_seconds}
            value={limit}
            onChange={(e) => set(+e.target.value)}
          />{" "}
          <code>{limit} s</code>
        </label>
        <Table head={["ABC", "n", t("Success", "成功率"), "PAR2 (s)"]}>
          {list.map((m) => {
            const g = rows.filter((r) => r.config === m),
              ok = g.filter((r) => r.success && r.solver_seconds <= limit);
            return (
              <tr key={m}>
                <td>
                  <Tag m={m} />
                </td>
                <td>{g.length}</td>
                <td>{pct(ok.length / g.length)}</td>
                <td>
                  {fmt(
                    (ok.reduce((a, r) => a + r.solver_seconds, 0) +
                      2 * limit * (g.length - ok.length)) /
                      g.length,
                  )}
                </td>
              </tr>
            );
          })}
        </Table>
      </Panel>
    </>
  );
}
