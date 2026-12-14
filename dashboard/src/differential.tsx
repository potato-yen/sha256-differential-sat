import { Chart, cat, axis } from "./chart";
import { useRef, useState } from "react";
import {
  useApp,
  Load,
  Panel,
  Table,
  Tag,
  masks,
  fields,
  fmt,
  pct,
  css,
  color,
  download,
  type Run,
} from "./shared";
type Grid<T> = T[][];
type Path = { xor: Grid<string>; hw: Grid<number> };
type Collision = Path & {
  messages: string[][];
  working_state: string[];
  compression_output: string[];
  matches: Grid<boolean>;
  table1_words: number;
  conformity: number;
  group_c: string[];
  group_c_satisfied: number;
};
type Reference = Path & {
  pairs: Record<string, Collision>;
  group_c: { step: number; equation: string; bit: number }[];
  group_c_source: string;
};
type Records = Record<number, Collision>;
type Agg = {
  n: number;
  unique_pairs: number;
  duplicate_rate: number;
  pattern_count: number;
  match_rate: Grid<number | null>;
  hw_counts: Grid<Record<string, number>>;
  table1_counts: Record<string, number>;
  patterns: {
    delta_w: string[];
    seeds: number[];
    count: number;
    frequency: number;
    seconds: number[];
  }[];
};
type Cell = [number, number];
const cols = "Wabcdefgh";
const binary = (s: string) => parseInt(s, 16).toString(2).padStart(32, "0");
const modes = ["XOR", "HW", "Match", "Rate"] as const;
type Mode = (typeof modes)[number];
function Heat({
  title,
  mode,
  path,
  refPath,
  rate,
  cell,
  pick,
}: {
  title: string;
  mode: Mode;
  path?: Path;
  refPath: Reference;
  rate?: Agg["match_rate"];
  cell: Cell;
  pick: (v: Cell) => void;
}) {
  const { t, phase } = useApp(),
    svg = useRef<SVGSVGElement>(null);
  const [i, j] = cell;
  const word = path?.xor[i][j],
    value = rate?.[i][j];
  const legend = {
    XOR: t("Neutral = zero · purple = nonzero", "中性為零，紫色為非零"),
    HW: t(
      "Hamming weight · neutral → purple (0–32)",
      "漢明重量 · 中性 → 紫 (0–32)",
    ),
    Match: t("Teal = match · coral = mismatch", "青綠符合，珊瑚紅不符"),
    Rate: t(
      "Match rate · neutral → teal (0–100%)",
      "符合率 · 中性 → 青綠 (0–100%)",
    ),
  }[mode];
  function save(ext: string) {
    const el = svg.current!,
      name = phase + "-" + title + "-" + mode + "." + ext;
    const source = new XMLSerializer().serializeToString(el);
    if (ext === "svg") return download(name, source, "image/svg+xml");
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = 1520;
      c.height = 844;
      c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
      const a = document.createElement("a");
      a.href = c.toDataURL();
      a.download = name;
      a.click();
    };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(source);
  }
  return (
    <section>
      <div className="between">
        <h2>{title}</h2>
        <select
          className="export"
          value=""
          aria-label={"Export " + title}
          onChange={(e) => save(e.target.value)}
        >
          <option disabled value="">
            {t("Export", "匯出")}
          </option>
          <option value="svg">SVG</option>
          <option value="png">PNG</option>
        </select>
      </div>
      <p>{legend}</p>
      <div className="scroll">
        <svg
          className="heat"
          ref={svg}
          viewBox="0 0 760 422"
          width="760"
          height="422"
          fontFamily="monospace"
          fontSize="13"
          textAnchor="middle"
          fill={css("text")}
        >
          <rect width="760" height="422" fill={css("surface")} />
          <text x="16" y="22">
            Δ
          </text>
          {refPath.xor.map((row, x) => (
            <g key={x} transform={"translate(" + (36 + 40 * x) + " 0)"}>
              <text x="19" y="22">
                {x}
              </text>
              {row.map((target, y) => {
                const hex = path?.xor[x][y],
                  hw = path?.hw[x][y] || 0,
                  r = rate?.[x][y];
                const mark =
                  mode === "Rate"
                    ? r == null
                      ? "—"
                      : Math.round(100 * r) + "%"
                    : mode === "Match"
                      ? hex === target
                        ? "✓"
                        : "×"
                      : mode === "HW"
                        ? hw
                        : hw
                          ? "◆"
                          : "·";
                const fill =
                  mode === "Rate"
                    ? "ok"
                    : mode === "Match"
                      ? hex === target
                        ? "ok"
                        : "error"
                      : "accent";
                const opacity =
                  mode === "Rate"
                    ? (r ?? 0)
                    : mode === "HW"
                      ? hw / 32
                      : mode === "Match" || hw
                        ? 1
                        : 0;
                const selected = i === x && j === y;
                const desc =
                  "Δ" +
                  cols[y] +
                  x +
                  " · " +
                  (hex
                    ? hex + " · " + binary(hex) + " · HW " + hw
                    : pct(r ?? null));
                return (
                  <g
                    key={y}
                    transform={"translate(0 " + (32 + y * 40) + ")"}
                    role="button"
                    aria-label={desc}
                    tabIndex={0}
                    onClick={() => pick([x, y])}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        pick([x, y]);
                      }
                    }}
                  >
                    <title>{desc}</title>
                    {x === 0 && (
                      <text x="-20" y="24">
                        {cols[y]}
                      </text>
                    )}
                    <rect width="37" height="37" rx="4" fill={css("border")} />
                    <rect
                      width="37"
                      height="37"
                      rx="4"
                      fill={css(fill)}
                      fillOpacity={opacity}
                      stroke={selected ? css("text") : "none"}
                      strokeWidth="2"
                    />
                    <text
                      x="18"
                      y="23"
                      fill={css(opacity > 0.55 ? "canvas" : "text")}
                    >
                      {mark}
                    </text>
                  </g>
                );
              })}
            </g>
          ))}
          <text x="380" y="414">
            {title} · {mode} · Step 0–17
          </text>
        </svg>
      </div>
      <code>
        Δ{cols[j]}
        {i}　
        {word ? (
          <>
            {word} · HW {path!.hw[i][j]} ·{" "}
            {word === refPath.xor[i][j] ? "✓" : "×"}
            <br />
            {binary(word)}
            <br />
            Table 1　{refPath.xor[i][j]}
          </>
        ) : (
          pct(value ?? null)
        )}
      </code>
    </section>
  );
}
export function Differential() {
  const { phase, mask, go, t, seed } = useApp();
  const [tab, change] = useState(1),
    [mode, setMode] = useState<Mode>("Match"),
    [cell, pick] = useState<Cell>([4, 0]),
    [paper, source] = useState("");
  return (
    <>
      <div className="tools">
        {[
          t("Reference path", "文獻路徑"),
          t("Individual collision", "個別碰撞"),
          t("Aggregate", "聚合分析"),
        ].map((x, i) => (
          <button
            key={i}
            aria-pressed={tab === i}
            onClick={() => {
              change(i);
              source("");
            }}
          >
            {x}
          </button>
        ))}
      </div>
      <div className="tools">
        {tab !== 0 && (
          <>
            <Tag m={mask} />
            <select
              aria-label="ABC"
              value={mask}
              onChange={(e) => {
                go({ mask: e.target.value });
                source("");
              }}
            >
              {masks.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </>
        )}
        {tab !== 2 &&
          modes.slice(0, 3).map((m, i) => (
            <button
              key={m}
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
            >
              {
                [
                  t("Difference value", "差分值"),
                  t("Hamming weight", "漢明重量"),
                  t("Reference match", "文獻符合"),
                ][i]
              }
            </button>
          ))}
      </div>
      <Load<Reference> paths={["reference_path"]}>
        {(ref) => {
          const common = { refPath: ref, cell, pick, mode };
          const reference = <Heat title="Table 1" path={ref} {...common} />;
          if (tab === 0)
            return (
              <>
                <p>
                  Sanadhya & Sarkar (2008) ·{" "}
                  {t(
                    "XOR after each step · select a cell for exact bits",
                    "每步後的 XOR · 選取格子檢視位元",
                  )}
                </p>
                {reference}
              </>
            );
          const base = phase + "/" + mask + "/";
          if (tab === 2)
            return (
              <Aggregate
                {...common}
                open={(seed, m) => {
                  go({ seed, mask: m });
                  source("");
                  change(1);
                  window.scrollTo(0, 0);
                }}
              />
            );
          return (
            <Load<Records> paths={[base + "collisions"]}>
              {(records) => (
                <Load<Run[]> paths={[base + "runs"]}>
                  {(runs) => {
                    const r = runs.find((x) => x.seed === seed),
                      c = paper ? ref.pairs[paper] : records[seed];
                    return (
                      <>
                        <div className="tools">
                          <select
                            aria-label="Sample"
                            value={paper}
                            onChange={(e) => source(e.target.value)}
                          >
                            <option value="">{t("Experiment", "實驗")}</option>
                            <option value="3">Table 3</option>
                            <option value="4">Table 4</option>
                          </select>
                          {!paper && (
                            <label>
                              Seed{" "}
                              <select
                                value={seed}
                                onChange={(e) => go({ seed: +e.target.value })}
                              >
                                {runs.map((x) => (
                                  <option key={x.seed} value={x.seed}>
                                    {x.seed} · {x.status}
                                  </option>
                                ))}
                              </select>
                            </label>
                          )}
                        </div>
                        {!c ? (
                          <p>
                            {t(
                              "No verified on-time collision for this selection.",
                              "此選擇沒有時限內驗證成功的碰撞。",
                            )}{" "}
                            {r?.status}
                          </p>
                        ) : (
                          <>
                            <Panel
                              title={
                                paper
                                  ? "Sanadhya & Sarkar · Table " + paper
                                  : mask + " · seed " + seed
                              }
                              note={
                                paper
                                  ? t("Literature sample only", "僅供文獻對照")
                                  : fmt(r?.solver_seconds) +
                                    " s · " +
                                    fields
                                      .map((f) => f + " " + (r?.[f] ?? "N/A"))
                                      .join(" · ")
                              }
                            >
                              <code>
                                Table 1　{c.table1_words}/162 (
                                {pct(c.conformity)})　·　C　
                                {c.group_c_satisfied}/64
                              </code>
                              <details>
                                <summary>
                                  {t(
                                    "Message blocks & compression output",
                                    "訊息區塊與壓縮輸出",
                                  )}
                                </summary>
                                {[
                                  ...c.messages,
                                  c.working_state,
                                  c.compression_output,
                                ].map((w, i) => (
                                  <p key={i}>
                                    {
                                      [
                                        "M1",
                                        "M2",
                                        t("Working state", "工作狀態"),
                                        t("Compression output", "壓縮輸出"),
                                      ][i]
                                    }
                                    <br />
                                    <code>{w.join(" ")}</code>
                                  </p>
                                ))}
                              </details>
                            </Panel>
                            <div className="grid">
                              {reference}
                              <Heat
                                title={
                                  paper ? "Table " + paper : mask + " · " + seed
                                }
                                path={c}
                                {...common}
                              />
                            </div>
                            <Panel
                              title={t(
                                "Selected Table 2 conditions",
                                "選用的 Table 2 條件",
                              )}
                              note={t(
                                ref.group_c_source,
                                "Table 2 第 7 頁，僅限選定子集。詳見 docs/validation/table2_auxiliary_conditions.md",
                              )}
                            >
                              <Table
                                head={[
                                  "Step",
                                  t("Equation", "等式"),
                                  "Bit",
                                  "M1",
                                  "M2",
                                ]}
                              >
                                {ref.group_c.map((v, i) => (
                                  <tr key={i}>
                                    <td>{v.step}</td>
                                    <td>{v.equation}</td>
                                    <td>{v.bit}</td>
                                    {c.group_c.map((b, j) => (
                                      <td
                                        key={j}
                                        className={
                                          b[i] === "1" ? "ok" : "error"
                                        }
                                      >
                                        {b[i] === "1" ? "✓" : "×"}
                                      </td>
                                    ))}
                                  </tr>
                                ))}
                              </Table>
                            </Panel>
                          </>
                        )}
                      </>
                    );
                  }}
                </Load>
              )}
            </Load>
          );
        }}
      </Load>
    </>
  );
}
function Aggregate({
  refPath,
  cell,
  pick,
  open,
}: {
  refPath: Reference;
  cell: Cell;
  pick: (v: Cell) => void;
  open: (s: number, m: string) => void;
}) {
  const { phase, mask, t, go } = useApp(),
    [compare, set] = useState("011"),
    other = compare === mask ? masks.find((m) => m !== mask)! : compare,
    [selection, select] = useState({ mask, words: "" }),
    words = selection.mask === mask ? selection.words : "",
    [i, j] = cell;

  return (
    <>
      <p>
        {t(
          "Post-hoc exploratory · frequencies describe observed successes only. No inference of solution-space shares or logical implications.",
          "事後探索性分析 · 頻率僅描述成功樣本，不能推論解空間比例或邏輯蘊含。",
        )}
      </p>
      <label>
        {t("Compare with", "比較配置")}{" "}
        <select value={other} onChange={(e) => set(e.target.value)}>
          {masks
            .filter((m) => m !== mask)
            .map((m) => (
              <option key={m}>{m}</option>
            ))}
        </select>
      </label>
      <Load<Agg>
        paths={[mask, other].map((m) => phase + "/" + m + "/aggregate")}
      >
        {(a, b) => (
          <>
            <div className="grid">
              {[a, b].map((g, k) => {
                const m = k ? other : mask;
                return (
                  <div className="stack" key={m}>
                    <Panel title={m + " · n = " + g.n}>
                      <p>
                        {t("Distinct pairs", "互異訊息對")} {g.unique_pairs} ·{" "}
                        {t("Duplicates", "重複率")} {pct(g.duplicate_rate)} · ΔW{" "}
                        {t("patterns", "模式")} {g.pattern_count}
                      </p>
                      {g.n ? (
                        <>
                          <div className="tools">
                            {Object.entries(g.table1_counts).map(([w, n]) => (
                              <button
                                key={w}
                                aria-pressed={!k && words === w}
                                onClick={() => {
                                  if (k) {
                                    set(mask);
                                    go({ mask: m });
                                  }
                                  select({ mask: m, words: w });
                                }}
                              >
                                {w}/162 × {n}
                              </button>
                            ))}
                          </div>
                          <code>
                            Δ{cols[j]}
                            {i} · HW × n　
                            {Object.entries(g.hw_counts[i][j])
                              .map(([h, n]) => h + " × " + n)
                              .join(" / ")}
                          </code>
                        </>
                      ) : (
                        <p>{t("No successful collisions", "無成功碰撞")}</p>
                      )}
                    </Panel>
                    {g.n > 0 && (
                      <Heat
                        title={m + " · n = " + g.n}
                        mode="Rate"
                        refPath={refPath}
                        rate={g.match_rate}
                        cell={cell}
                        pick={pick}
                      />
                    )}
                  </div>
                );
              })}
            </div>
            {a.n > 0 && (
              <Load<Records> paths={[phase + "/" + mask + "/collisions"]}>
                {(records) => {
                  const points = a.patterns.flatMap((p, index) =>
                    p.seeds.flatMap((s, k) =>
                      words && records[s].table1_words !== +words
                        ? []
                        : [[index, p.seconds[k], s, records[s].table1_words]],
                    ),
                  );
                  return (
                    <>
                      <Chart
                        title={
                          mask +
                          " · " +
                          t(
                            "Successful runtime by ΔW pattern",
                            "各 ΔW 模式成功時間",
                          )
                        }
                        note={
                          "n = " +
                          points.length +
                          " · " +
                          t(
                            "Pattern rank by count, ties in first-seed order. Select a point to inspect.",
                            "橫軸按出現次數排序，同次數依首次種子排序。點選資料點查看碰撞。",
                          )
                        }
                        click={(v) => open(v[2], mask)}
                        option={{
                          xAxis: {
                            ...cat(a.patterns.map((_, i) => String(i + 1))),
                            axisLabel: { interval: "auto" },
                          },
                          yAxis: axis("s"),
                          tooltip: {
                            formatter: ({ value: v }: { value: number[] }) =>
                              "#" +
                              (v[0] + 1) +
                              " · seed " +
                              v[2] +
                              "<br/>" +
                              fmt(v[1]) +
                              " s · " +
                              v[3] +
                              "/162",
                          },
                          series: [
                            {
                              type: "scatter",
                              color: color(mask),
                              data: points,
                              symbolSize: 8,
                            },
                          ],
                        }}
                      />
                      <Panel
                        title={
                          mask + " · " + t("ΔW pattern ranking", "ΔW 模式排名")
                        }
                        note={t(
                          "Select a seed to inspect its collision. Frequencies use all successful samples. Filter changes visible rows only.",
                          "點選種子查看碰撞。頻率分母為所有成功樣本，篩選僅改變顯示列。",
                        )}
                      >
                        <div className="tools">
                          <button onClick={() => select({ mask, words: "" })}>
                            {t("All", "全部")}
                          </button>
                          {words && words + "/162"}
                        </div>
                        <Table
                          head={[
                            "#",
                            "n",
                            "%",
                            "Δ" + cols[j] + i,
                            "ΔW",
                            "Seed · s · Table 1",
                          ]}
                        >
                          {a.patterns.map((p, index) => {
                            const seeds = p.seeds.filter(
                              (s) =>
                                !words || records[s].table1_words === +words,
                            );
                            return seeds.length ? (
                              <tr key={index}>
                                <td>{index + 1}</td>
                                <td>{p.count}</td>
                                <td>{pct(p.frequency)}</td>
                                <td>
                                  {[
                                    ...new Set(
                                      seeds.map((s) => records[s].xor[i][j]),
                                    ),
                                  ].join(" ")}
                                </td>
                                <td>
                                  <details>
                                    <summary>W0–17</summary>
                                    {p.delta_w.map((v, i) => (
                                      <div key={i}>
                                        W{i} {v}
                                      </div>
                                    ))}
                                  </details>
                                </td>
                                <td>
                                  <div className="tools seeds">
                                    {seeds.map((s) => (
                                      <button
                                        key={s}
                                        onClick={() => open(s, mask)}
                                      >
                                        {s} ·{" "}
                                        {fmt(p.seconds[p.seeds.indexOf(s)])} ·{" "}
                                        {records[s].table1_words}
                                      </button>
                                    ))}
                                  </div>
                                </td>
                              </tr>
                            ) : null;
                          })}
                        </Table>
                      </Panel>
                    </>
                  );
                }}
              </Load>
            )}
          </>
        )}
      </Load>
    </>
  );
}
