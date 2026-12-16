import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
export const masks = ["000", "001", "010", "011", "100", "101", "110", "111"];
export const github = "https://github.com/potato-yen/sha256-differential-sat";
export const group = (m: string) =>
  [..."ABC"].filter((_, i) => m[i] === "1").join("+") || "Baseline";
export const fmt = (x: number | null | undefined, n = 3) =>
  x == null ? "N/A" : x.toFixed(n);
export const pct = (x: number | null) =>
  x == null ? "N/A" : +(100 * x).toFixed(2) + "%";
export const css = (key: string) =>
  getComputedStyle(document.documentElement)
    .getPropertyValue("--" + key)
    .trim();
export const color = (m: string) => css("c" + m);
export const fields = ["conflicts", "decisions", "propagations"] as const;
/** Min, Q1, median, Q3 and max of an ascending sample, with inclusive quantiles. */
export function box(xs: number[]) {
  if (!xs.length) return "-";
  const q = (p: number) => {
    const i = p * (xs.length - 1),
      a = Math.floor(i);
    return xs[a] + (xs[Math.ceil(i)] - xs[a]) * (i - a);
  };
  return [q(0), q(0.25), q(0.5), q(0.75), q(1)];
}
export type Run = {
  config: string;
  seed: number;
  status: string;
  solver_seconds: number;
  par2_seconds: number;
  success: boolean;
  censored: boolean;
  table1_match: string | null;
  group_c_match: string | null;
  table1_words: number | null;
  cnf_sha256: string;
} & Record<(typeof fields)[number], number | null>;
export type Stats = Record<
  string,
  { n: number; median: number | null; peak_mib?: number }
>;
export type Config = {
  n: number;
  successes: number;
  timeout_rate: number;
  collision_success_rate: number;
  reference_path_recovery_rate: number;
  conditional_path_conformity: number | null;
  group_c_rate: number | null;
  par2_seconds: number;
  median_seconds: number | null;
  success_seconds: number[];
  cumulative: number[][];
  solver_all: Stats;
  solver_by_status: Record<string, Stats>;
};
export type Summary = {
  phase: string;
  configs: Record<string, Config>;
  seeds: number[];
  timeout_seconds: number;
  workers: number;
  solver_version: string;
  environment: { cpu: string; os: string; memory_limit_bytes: number };
};
export type Route = { page: string; phase: string; mask: string; seed: number };
export type Translate = (en: string, zh: string) => string;
export const Context = createContext(
  {} as Route & {
    t: Translate;
    theme: string;
    go: (v: Partial<Route>) => void;
  },
);
export const useApp = () => useContext(Context);
const cache = new Map<string, unknown>();
async function read(name: string) {
  if (!cache.has(name)) {
    const r = await fetch(import.meta.env.BASE_URL + "data/" + name + ".json");
    if (!r.ok) throw Error();
    cache.set(name, await r.json());
  }
  return cache.get(name);
}
export function Load<T>({
  paths,
  children,
}: {
  paths: string[];
  children: (...data: T[]) => ReactNode;
}) {
  const { t } = useApp(),
    key = paths.join("|");
  const [state, set] = useState<{ key: string; data?: T[] }>();
  const [retry, bump] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all(key.split("|").map(read))
      .then((data) => live && set({ key, data: data as T[] }))
      .catch(() => live && set({ key }));
    return () => {
      live = false;
    };
  }, [key, retry]);
  if (state?.key !== key)
    return <p role="status">{t("Loading measurements…", "載入量測資料中…")}</p>;
  if (!state.data)
    return (
      <p role="alert">
        {t("Unable to load data.", "無法載入資料。")}{" "}
        <button
          onClick={() => {
            set(undefined);
            bump(retry + 1);
          }}
        >
          {t("Retry", "重試")}
        </button>
      </p>
    );
  return children(...state.data);
}
export function Runs({ children }: { children: (rows: Run[]) => ReactNode }) {
  const { phase } = useApp();
  return (
    <Load<Run[]> paths={masks.map((m) => phase + "/" + m + "/runs")}>
      {(...all) => children(all.flat())}
    </Load>
  );
}
export function Tag({ m }: { m: string }) {
  return (
    <span className="tag">
      <i style={{ background: "var(--c" + m + ")" }} />
      {m}
    </span>
  );
}
export function Picks({
  list,
  set,
}: {
  list: string[];
  set: (v: string[]) => void;
}) {
  const { t } = useApp();
  const allSelected = list.length === masks.length;
  return (
    <div className="tools picks">
      <button
        aria-pressed={allSelected}
        onClick={() => set(allSelected ? [] : masks)}
      >
        {t("All", "全部")}
      </button>
      {masks.map((m) => (
        <button
          key={m}
          aria-pressed={list.includes(m)}
          onClick={() =>
            set(
              masks.filter((x) =>
                x === m ? !list.includes(x) : list.includes(x),
              ),
            )
          }
        >
          <Tag m={m} />
        </button>
      ))}
    </div>
  );
}
export function Panel({
  title,
  note,
  children,
}: {
  title: string;
  note?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section>
      <h2>{title}</h2>
      {note && <p>{note}</p>}
      {children}
    </section>
  );
}
export function Table({
  head,
  children,
}: {
  head: string[];
  children: ReactNode;
}) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.map((x, i) => (
              <th key={i}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}
export function download(
  name: string,
  data: string,
  type = "application/json",
) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([data], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
export function Scale({
  log,
  set,
}: {
  log: boolean;
  set: (v: boolean) => void;
}) {
  const { t } = useApp();
  return (
    <div className="tools">
      {[t("Linear", "線性"), t("Log₁₀", "對數₁₀")].map((s, i) => (
        <button key={s} aria-pressed={log === !!i} onClick={() => set(!!i)}>
          {s}
        </button>
      ))}
    </div>
  );
}
