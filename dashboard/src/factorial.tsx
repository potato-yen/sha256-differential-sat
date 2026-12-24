import { useState } from "react";
import { Chart, cat, axis, dot } from "./chart";
import {
  useApp,
  type Summary,
  Load,
  masks,
  Panel,
  Tag,
  Table,
  fmt,
  pct,
  fields,
  color,
  css,
} from "./shared";
type Effect = {
  mean: number;
  ci95: number[];
  differences: number[];
  counts: Record<string, number>;
  rates: Record<string, number>;
};
type Contrast = {
  success_pp: Effect;
  par2_seconds: Effect;
  simple_factor?: string;
};
type Analysis = {
  seeds: number[];
  pairs: Record<string, Contrast>;
  factorial: Record<string, Contrast>;
  bootstrap: { seed: number; resamples: number };
};
const metrics = ["success_pp", "par2_seconds"] as const;

function interval(e: Effect, sign = 1) {
  return (
    fmt(sign * e.mean) +
    " [" +
    [...e.ci95]
      .map((x) => x * sign)
      .sort((a, b) => a - b)
      .map((x) => fmt(x))
      .join(", ") +
    "]"
  );
}
export function Pair() {
  const { phase, mask, go, t } = useApp(),
    [other, set] = useState(mask === "010" ? "000" : "010");
  const b = other === mask ? masks.find((x) => x !== mask)! : other;
  return (
    <Load<Analysis> paths={[phase + "/comparisons"]}>
      {(data) => (
        <PairDetails
          data={data}
          from={mask}
          b={b}
          title={t("Paired seed comparison", "種子配對比較")}
        >
          <div className="tools">
            <select
              aria-label="From"
              value={mask}
              onChange={(e) => go({ mask: e.target.value })}
            >
              {masks.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            →
            <select
              aria-label="To"
              value={b}
              onChange={(e) => set(e.target.value)}
            >
              {masks
                .filter((m) => m !== mask)
                .map((m) => (
                  <option key={m}>{m}</option>
                ))}
            </select>{" "}
            {b} − {mask}
          </div>
        </PairDetails>
      )}
    </Load>
  );
}
function PairDetails({
  data,
  from,
  b,
  title,
  children,
}: {
  data: Analysis;
  from: string;
  b: string;
  title: string;
  children?: React.ReactNode;
}) {
  const { t } = useApp(),
    names = [t("Δ Success (pp)", "Δ 成功率 (pp)"), "Δ PAR2 (s)"];
  const sign = from < b ? 1 : -1,
    p = data.pairs[[from, b].sort().join("-")];
  return (
    <>
      <Panel
        title={title}
        note={
          t(
            "Post-hoc exploratory paired bootstrap 95% CI. Seed variation on one instance per configuration only.",
            "事後探索性配對 bootstrap 95% 信賴區間，僅反映各配置單一實例的種子變異。",
          ) +
          " B = " +
          data.bootstrap.resamples +
          " · seed " +
          data.bootstrap.seed
        }
      >
        {children}
        <Table
          head={[
            "Δ",
            t("Mean [95% CI]", "平均 [95% 信賴區間]"),
            t("Improved", "改善"),
            t("Worsened", "惡化"),
            t("Tied", "持平"),
          ]}
        >
          {metrics.map((k, i) => (
            <tr key={k}>
              <td>{names[i]}</td>
              <td>{interval(p[k], sign)}</td>
              {(sign === 1
                ? ["improved", "worsened", "tied"]
                : ["worsened", "improved", "tied"]
              ).map((x) => (
                <td key={x}>
                  {p[k].counts[x]} ({pct(p[k].rates[x])})
                </td>
              ))}
            </tr>
          ))}
        </Table>
        {metrics.map(
          (k, i) =>
            p[k].counts.tied === data.seeds.length && (
              <p key={k}>
                {names[i]} · {data.seeds.length}/{data.seeds.length}{" "}
                {t("seeds unchanged", "個種子皆持平")}
              </p>
            ),
        )}
      </Panel>
      <div className="grid differences">
        {metrics.map(
          (k, i) =>
            p[k].counts.tied !== data.seeds.length && (
              <Chart
                key={k}
                title={names[i]}
                note={
                  b + " − " + from + " · n = " + data.seeds.length + " · seed"
                }
                option={{
                  xAxis: {
                    ...cat(data.seeds),
                    axisLabel: {
                      interval: "auto",
                      showMinLabel: true,
                      showMaxLabel: true,
                    },
                  },
                  yAxis: axis(i ? "s" : "pp"),
                  series: [
                    {
                      type: "bar",
                      data: p[k].differences.map((v) =>
                        dot(v * sign, css("accent")),
                      ),
                    },
                  ],
                }}
              />
            ),
        )}
      </div>
    </>
  );
}
const flip = (m: string, i: number) =>
  m.slice(0, i) + (m[i] === "0" ? "1" : "0") + m.slice(i + 1);
export function Factorial({ s }: { s: Summary }) {
  const { mask, go, t, phase } = useApp(),
    names = [t("Δ Success (pp)", "Δ 成功率 (pp)"), "Δ PAR2 (s)"],
    x = s.configs[mask];
  const [factor, set] = useState(0);
  const label = "ABC"[factor];
  const from = mask[factor] === "0" ? mask : flip(mask, factor);
  const fixed = (m: string) =>
    [..."ABC"]
      .flatMap((f, i) => (i === factor ? [] : [f + "=" + m[i]]))
      .join(", ");

  return (
    <>
      <Panel
        title={t("Constraint combinations", "約束組合")}
        note={t(
          "Toggle one factor. Changes below are relative to the selected configuration. Solver medians include censored observations.",
          "切換單一因子。下方變化以目前配置為基準。求解器中位數包含截尾觀測。",
        )}
      >
        <div className="tools">
          <Tag m={mask} />
          {[..."ABC"].map((a, i) => (
            <button
              key={a}
              aria-pressed={mask[i] === "1"}
              onClick={() => go({ mask: flip(mask, i) })}
            >
              {a} {mask[i] === "1" ? "✓" : "−"}
            </button>
          ))}{" "}
          {t("Success", "成功率")} {pct(x.collision_success_rate)} · PAR2{" "}
          {fmt(x.par2_seconds)} s · {t("Median", "中位數")}{" "}
          {fmt(x.median_seconds)} s
        </div>
        <code>
          {fields
            .map((f) => f + " " + (x.solver_all[f].median ?? "N/A"))
            .join(" · ")}
        </code>
        <Load<Analysis> paths={[phase + "/comparisons"]}>
          {(d) => (
            <Table head={["ABC", ...names]}>
              {[0, 1, 2].map((i) => {
                const m = flip(mask, i),
                  pair = d.pairs[[m, mask].sort().join("-")],
                  sign = mask < m ? 1 : -1;
                return (
                  <tr key={m}>
                    <td>
                      <Tag m={m} />
                    </td>
                    <td>{fmt(sign * pair.success_pp.mean)}</td>
                    <td>{fmt(sign * pair.par2_seconds.mean)}</td>
                  </tr>
                );
              })}
            </Table>
          )}
        </Load>
      </Panel>
      <Load<Analysis> paths={[phase + "/comparisons"]}>
        {(d) => (
          <>
            <div className="grid">
              {metrics.map((k, i) => (
                <Chart
                  key={k}
                  title={names[i]}
                  note={
                    t("Main and interaction effects", "主效應與交互作用") +
                    " · n = " +
                    d.seeds.length
                  }
                  option={{
                    grid: { left: 86 },
                    xAxis: axis(i ? "s" : "pp"),
                    yAxis: cat(Object.keys(d.factorial)),
                    series: [
                      {
                        type: "bar",
                        data: Object.values(d.factorial).map((x) => x[k].mean),
                      },
                    ],
                  }}
                />
              ))}
            </div>
            <Panel
              title={t("Factorial effects · 95% CI", "因子效應 · 95% 信賴區間")}
              note={t(
                "Post-hoc exploratory paired bootstrap. Differences of differences averaged over remaining factors.",
                "事後探索性配對 bootstrap。差中之差對其餘因子取平均。",
              )}
            >
              <Table head={["ABC", ...names]}>
                {Object.entries(d.factorial).map(([key, v]) => (
                  <tr key={key}>
                    <td>{key}</td>
                    {metrics.map((k) => (
                      <td key={k}>{interval(v[k])}</td>
                    ))}
                  </tr>
                ))}
              </Table>
            </Panel>
            <Panel
              title={t("Interaction profiles", "交互作用剖面")}
              note={t(
                "Each line holds the other two factors fixed. Select the horizontal factor.",
                "每條線固定其他兩個因子，選擇水平軸因子。",
              )}
            >
              <div className="tools">
                {[..."ABC"].map((x, i) => (
                  <button
                    key={x}
                    onClick={() => set(i)}
                    aria-pressed={factor === i}
                  >
                    {x}
                  </button>
                ))}
              </div>
            </Panel>
            <div className="grid">
              {metrics.map((k, i) => (
                <Chart
                  key={k}
                  title={i ? "PAR2 (s)" : t("Success (%)", "成功率 (%)")}
                  note={"n = " + s.seeds.length + " / ABC"}
                  option={{
                    grid: { top: 62 },
                    xAxis: cat([0, 1].map((v) => "ABC"[factor] + " = " + v)),
                    yAxis: axis(i ? "s" : "%"),
                    series: masks
                      .filter((m) => m[factor] === "0")
                      .map((m) => {
                        const pair = [m, flip(m, factor)];
                        return {
                          type: "line",
                          name: pair.join(" → "),
                          color: color(m),
                          data: pair.map((a) =>
                            dot(
                              i
                                ? s.configs[a].par2_seconds
                                : s.configs[a].collision_success_rate * 100,
                              color(a),
                            ),
                          ),
                        };
                      }),
                  }}
                />
              ))}
            </div>
            <Panel
              title={
                t("Simple effects of ", "加入因子 ") +
                label +
                t("", " 的簡單效應")
              }
              note={t(
                "Select a row to see paired changes with the other two factors fixed. Use the interaction profile controls above to change the factor.",
                "選取一列查看固定另兩個因子時的逐種子差異。可用上方交互作用剖面的按鈕切換因子。",
              )}
            >
              <Table head={[t("Fixed", "固定條件"), "ABC", ...names]}>
                {Object.entries(d.pairs)
                  .filter(([, v]) => v.simple_factor === label)
                  .map(([key, v]) => {
                    const [a, b] = key.split("-");
                    const select = () =>
                      go({ mask: mask[factor] === "0" ? a : b });
                    return (
                      <tr className="simple-effect" key={key} onClick={select}>
                        <td>
                          <button
                            aria-pressed={a === from}
                            onClick={(e) => {
                              e.stopPropagation();
                              select();
                            }}
                          >
                            {fixed(a)}
                          </button>
                        </td>
                        <td>
                          <Tag m={a} /> → <Tag m={b} />
                        </td>
                        {metrics.map((k) => (
                          <td key={k}>{fmt(v[k].mean)}</td>
                        ))}
                      </tr>
                    );
                  })}
              </Table>
            </Panel>
            <PairDetails
              data={d}
              from={from}
              b={flip(from, factor)}
              title={
                label +
                " · " +
                fixed(from) +
                " · " +
                from +
                " → " +
                flip(from, factor)
              }
            />
            <Panel
              title={t("Related extended studies", "相關延伸研究")}
              note={t(
                "Compare these Kissat 2³ factorial effects against CaDiCaL 2.2.1 (Family P1-D) or inspect pre-specified Group C ablations.",
                "將本頁 Kissat 2³ 因子效應與 CaDiCaL 2.2.1 並列比較（Family P1-D），或檢視預先指定 C 組消融實驗。",
              )}
            >
              <div className="tools">
                <a href="#cross-solver">
                  {t(
                    "Cross-Solver Factorial & Interactions (P1-D) →",
                    "跨求解器因子效應與交互作用（P1-D）→",
                  )}
                </a>
                <a href="#followups?plan=ablation">
                  {t("Constraint Ablation (P2) →", "約束消融分析（P2）→")}
                </a>
              </div>
            </Panel>
          </>
        )}
      </Load>
    </>
  );
}
