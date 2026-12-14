import { useEffect, useState, useRef } from "react";
import { Chart, axis, cat } from "./chart";
import {
  useApp,
  Tag,
  masks,
  fields,
  fmt,
  download,
  type Run,
  type Summary,
  Panel,
  Table,
  Picks,
  Scale,
  Runs,
  css,
  color,
} from "./shared";
function Detail({ row, close }: { row: Run; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const { t, go } = useApp();
  useEffect(() => {
    ref.current!.showModal();
  }, []);
  return (
    <dialog ref={ref} onClose={close}>
      <div className="between">
        <h2>
          <Tag m={row.config} /> · Seed {row.seed}
        </h2>
        <button onClick={close}>{t("Close", "關閉")}</button>
      </div>
      {row.success && (
        <button
          onClick={() =>
            go({ page: "differential", mask: row.config, seed: row.seed })
          }
        >
          {t("Inspect collision", "檢視碰撞")} →
        </button>
      )}
      <dl>
        {Object.entries(row).map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{String(v ?? "N/A")}</dd>
          </div>
        ))}
      </dl>
    </dialog>
  );
}
const quantities = [...fields, "propagations / decision"] as const;
type Quantity = (typeof quantities)[number];
function metric(r: Run, key: Quantity) {
  return key === "propagations / decision"
    ? r.decisions && r.propagations != null
      ? r.propagations / r.decisions
      : null
    : r[key];
}
export function Solver({ s }: { s: Summary }) {
  const { t, go } = useApp();
  const [list, set] = useState(masks),
    [log, scale] = useState(false),
    [detail, show] = useState<Run>(),
    [field, choose] = useState<Quantity>(fields[0]);
  const label = (v: Quantity) =>
    t(
      v,
      {
        conflicts: "衝突數",
        decisions: "決策數",
        propagations: "傳播數",
        "propagations / decision": "每次決策傳播數",
      }[v],
    );
  const warning = t(
    "TIMEOUT counts are censored work accumulated at stopping. They establish neither intrinsic difficulty nor a lower bound for reruns. Associations do not demonstrate mechanisms.",
    "TIMEOUT 數值是停止時累積的截尾搜尋量，無法推論固有難度或重跑所需工作量的下限。關聯無法證明機制。",
  );
  return (
    <>
      <p>{warning}</p>
      <Picks list={list} set={set} />
      <div className="between">
        <div className="tools">
          {quantities.map((k) => (
            <button
              key={k}
              onClick={() => choose(k)}
              aria-pressed={field === k}
            >
              {label(k)}
            </button>
          ))}
        </div>
        <Scale log={log} set={scale} />
      </div>
      {!list.length ? (
        <p>{t("Select a configuration", "請選擇配置")}</p>
      ) : (
        <Runs>
          {(all) => {
            const rows = all.filter(
              (r) => list.includes(r.config) && metric(r, field) != null,
            );
            const statuses = [...new Set(rows.map((r) => r.status))];
            const note =
              "n = " +
              rows.length +
              " · " +
              (log ? "log₁₀ · " : "") +
              t("Click a point for the record", "點選資料點檢視紀錄");
            return (
              <>
                <div className="grid">
                  {[false, true].map((time) => (
                    <Chart
                      key={String(time)}
                      title={
                        time
                          ? t("Runtime vs. ", "求解時間與 ") + label(field)
                          : label(field) + " · " + t("distribution", "分布")
                      }
                      note={note}
                      data={rows.map((r) => ({
                        config: r.config,
                        seed: r.seed,
                        status: r.status,
                        solver_seconds: r.solver_seconds,
                        [field]: metric(r, field),
                      }))}
                      height={360}
                      click={(v) => {
                        const row = rows[v[2]];
                        go({ mask: row.config, seed: row.seed });
                        show(row);
                      }}
                      option={{
                        grid: { left: 68, right: 26, top: 42, bottom: 58 },
                        xAxis: time ? axis("s", log) : cat(list),
                        yAxis: {
                          ...axis("", log),
                          axisLabel: {
                            formatter: (v: number) =>
                              Intl.NumberFormat("en", {
                                notation: "compact",
                                maximumFractionDigits: 1,
                              }).format(v),
                          },
                        },
                        tooltip: {
                          confine: true,
                          formatter: ({ value: v }: { value: number[] }) => {
                            const r = rows[v[2]];
                            return [
                              r.config + " · seed " + r.seed + " · " + r.status,
                              fmt(r.solver_seconds) + " s",
                              field +
                                " " +
                                fmt(
                                  metric(r, field),
                                  field === quantities[3] ? 3 : 0,
                                ),
                            ].join("<br/>");
                          },
                        },
                        series: statuses.map((status) => ({
                          type: "scatter",
                          name: status,
                          symbol: status === "TIMEOUT" ? "triangle" : "circle",
                          symbolSize: status === "TIMEOUT" ? 9 : 7,
                          itemStyle: {
                            color: css(status === "TIMEOUT" ? "error" : "ok"),
                            opacity: 0.72,
                          },
                          data: rows.flatMap((r, i) =>
                            r.status !== status
                              ? []
                              : [
                                  {
                                    value: [
                                      time
                                        ? r.solver_seconds
                                        : list.indexOf(r.config),
                                      metric(r, field),
                                      i,
                                    ],
                                    itemStyle: {
                                      color: color(r.config),
                                      borderColor: css(
                                        r.censored ? "error" : "ok",
                                      ),
                                      borderWidth: 1,
                                    },
                                  },
                                ],
                          ),
                        })),
                      }}
                    />
                  ))}
                </div>
                <Panel
                  title={t(
                    "Solver medians by status",
                    "依狀態分層的求解器中位數",
                  )}
                  note={t(
                    "All reproduces the pooled report including timeouts. Parentheses show available counts.",
                    "全部沿用原報告口徑，包含逾時。括號為有效筆數。",
                  )}
                >
                  <Table
                    head={[
                      "ABC",
                      t("Sample", "樣本"),
                      ...fields,
                      "Peak RSS (MiB)",
                    ]}
                  >
                    {list.flatMap((m) => {
                      const c = s.configs[m];
                      return ["All", "SAT", "TIMEOUT"].map((key) => {
                        const stats =
                          key === "All"
                            ? c.solver_all
                            : c.solver_by_status[key];
                        return (
                          <tr key={m + key}>
                            <td>
                              <Tag m={m} />
                            </td>
                            <td>{key === "All" ? t("All", "全部") : key}</td>
                            {fields.map((f) => (
                              <td key={f}>
                                {stats[f].median ?? "N/A"} ({stats[f].n})
                              </td>
                            ))}
                            <td>{fmt(stats.max_rss_bytes.peak_mib, 2)}</td>
                          </tr>
                        );
                      });
                    })}
                  </Table>
                </Panel>
              </>
            );
          }}
        </Runs>
      )}
      {detail && <Detail row={detail} close={() => show(undefined)} />}
    </>
  );
}
function exportRows(rows: Run[], phase: string, format: string) {
  if (format === "json")
    return download(phase + ".json", JSON.stringify(rows, null, 2));
  const escape = (v: unknown) =>
    '"' + String(v ?? "").replaceAll('"', '""') + '"';
  const keys = Object.keys(rows[0]) as (keyof Run)[];
  download(
    phase + ".csv",
    [
      keys.join(","),
      ...rows.map((r) => keys.map((k) => escape(r[k])).join(",")),
    ].join("\r\n"),
    "text/csv;charset=utf-8",
  );
}
export function DataExplorer() {
  return <Runs>{(rows) => <Records rows={rows} />}</Runs>;
}
function Records({ rows }: { rows: Run[] }) {
  const { phase, go, t, mask, seed } = useApp();
  const [filters, set] = useState<Record<string, string>>({}),
    [page, jump] = useState(0),
    [sort, order] = useState<keyof Run>("config"),
    [desc, reverse] = useState(false),
    [detail, show] = useState<Run>();
  function update(k: string, v: string) {
    set({ ...filters, [k]: v });
    jump(0);
  }
  const match = (k: string, v: unknown) =>
    !filters[k] || filters[k] === String(v ?? "N/A");
  const visible = rows
    .filter(
      (r) =>
        match("config", r.config) &&
        match("seed", r.seed) &&
        match("status", r.status) &&
        match("table1_match", r.table1_match) &&
        match("group_c_match", r.group_c_match) &&
        (!filters.min || r.solver_seconds >= +filters.min) &&
        (!filters.max || r.solver_seconds <= +filters.max),
    )
    .sort((a, b) => {
      const x = a[sort],
        y = b[sort];
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      return (desc ? -1 : 1) * (x > y ? 1 : x < y ? -1 : 0);
    });
  const size = 20,
    last = Math.max(0, Math.ceil(visible.length / size) - 1);
  const current = rows.find((x) => x.config === mask && x.seed === seed);
  function inspect(r: Run) {
    show(r);
    go({ mask: r.config, seed: r.seed });
  }
  return (
    <>
      <Panel
        title={t("Run filters", "試次篩選")}
        note={t(
          "Time filters use elapsed solver seconds. Export includes all matching rows. Raw diagnostic text is excluded.",
          "時間以實際求解秒數篩選。匯出包含全部符合試次，排除診斷原文。",
        )}
      >
        <div className="tools">
          {["config", "status", "table1_match", "group_c_match"].map((k, i) => (
            <label key={k}>
              {["ABC", t("Status", "狀態"), "Table 1", "Group C"][i]}{" "}
              <select
                value={filters[k] || ""}
                onChange={(e) => update(k, e.target.value)}
              >
                <option value="">{t("All", "全部")}</option>
                {[
                  ...new Set(
                    rows.map((r) => String(r[k as keyof Run] ?? "N/A")),
                  ),
                ].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
          ))}
          {["seed", "min", "max"].map((k, i) => (
            <label key={k}>
              {["Seed", t("Min s", "最短秒數"), t("Max s", "最長秒數")][i]}{" "}
              <input
                type="number"
                min="0"
                step={i ? "any" : 1}
                value={filters[k] || ""}
                onChange={(e) => update(k, e.target.value)}
              />
            </label>
          ))}
          <button
            onClick={() => {
              set({});
              jump(0);
            }}
          >
            {t("Reset", "重設")}
          </button>
        </div>
      </Panel>
      <section>
        <div className="between">
          <h2>
            {visible.length} / {rows.length} {t("runs", "筆試次")}
          </h2>
          <div className="tools">
            {current && (
              <button onClick={() => inspect(current)}>
                {t("Selected", "已選")} {mask} · {seed}
              </button>
            )}
            {["csv", "json"].map((x) => (
              <button
                key={x}
                disabled={!visible.length}
                onClick={() => exportRows(visible, phase, x)}
              >
                {x.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
        {!visible.length ? (
          <p>{t("No matching records", "沒有符合的紀錄")}</p>
        ) : (
          <>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    {(
                      [
                        "config",
                        "seed",
                        "status",
                        "solver_seconds",
                        "par2_seconds",
                        "table1_words",
                        "group_c_match",
                        ...fields,
                      ] as const
                    ).map((k) => (
                      <th key={k}>
                        <button
                          onClick={() => {
                            order(k);
                            reverse(k === sort && !desc);
                            jump(0);
                          }}
                        >
                          {k} {k === sort ? (desc ? "↓" : "↑") : ""}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {visible.slice(page * size, (page + 1) * size).map((r) => (
                    <tr key={r.config + r.seed}>
                      <td>
                        <button onClick={() => inspect(r)}>
                          <Tag m={r.config} />
                        </button>
                      </td>
                      <td>{r.seed}</td>
                      <td className={r.success ? "ok" : "error"}>
                        {r.censored ? "▲" : "●"} {r.status}
                      </td>
                      <td>{fmt(r.solver_seconds)}</td>
                      <td>{fmt(r.par2_seconds)}</td>
                      <td>{r.table1_words ?? "N/A"}</td>
                      <td>{r.group_c_match ?? "N/A"}</td>
                      {fields.map((k) => (
                        <td key={k}>{r[k] ?? "N/A"}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="tools">
              <button disabled={!page} onClick={() => jump(page - 1)}>
                ←
              </button>
              {page + 1} / {last + 1}
              <button disabled={page === last} onClick={() => jump(page + 1)}>
                →
              </button>
            </div>
          </>
        )}
      </section>
      {detail && <Detail row={detail} close={() => show(undefined)} />}
    </>
  );
}
