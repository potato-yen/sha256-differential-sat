import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  PanelsTopLeft,
  ChartNoAxesCombined,
  GitFork,
  Grid3X3,
  Activity,
  Database,
  Menu,
  Sun,
  Moon,
  Layers,
  ExternalLink,
} from "lucide-react";
import {
  Context,
  github,
  Load,
  masks,
  type Summary,
  type Route,
} from "./shared";
import { Overview, Performance } from "./performance";
import { Factorial } from "./factorial";
import { Differential } from "./differential";
import { Solver, DataExplorer } from "./records";
import "./style.css";

const pages = [
  ["overview", "Overview", "研究總覽", PanelsTopLeft, Overview],
  ["performance", "Performance", "求解效能", ChartNoAxesCombined, Performance],
  ["factorial", "Factorial Analysis", "因子分析", GitFork, Factorial],
  ["differential", "Differential Explorer", "差分探索", Grid3X3, Differential],
  ["solver", "Solver Behavior", "求解器行為", Activity, Solver],
  ["data", "Data Explorer", "資料探索", Database, DataExplorer],
] as const;
function route(): Route {
  const [id, query] = location.hash.slice(1).split("?"),
    p = new URLSearchParams(query);
  const phase = p.get("phase") === "pilot" ? "pilot" : "formal",
    m = p.get("config") || "";
  const seed = Number(p.get("seed")),
    start = phase === "formal" ? 101 : 1;
  return {
    page: id,
    phase,
    mask: masks.includes(m) ? m : "000",
    seed:
      Number.isInteger(seed) &&
      seed >= start &&
      seed < start + (phase === "formal" ? 100 : 5)
        ? seed
        : start,
  };
}
function App() {
  const [r, set] = useState(route),
    [zh, lang] = useState(localStorage.lang === "zh"),
    [theme, change] = useState(
      localStorage.theme === "light" ? "light" : "dark",
    ),
    [open, show] = useState(false);
  const t = (a: string, b: string) => (zh ? b : a);
  document.documentElement.dataset.theme = theme;
  document.documentElement.lang = zh ? "zh-Hant" : "en";
  useEffect(() => {
    const update = () => {
      set(route());
      show(false);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const url = (v: Partial<Route>) => {
    const a = { ...r, ...v };
    return (
      "#" +
      (a.page || "overview") +
      "?phase=" +
      a.phase +
      "&config=" +
      a.mask +
      "&seed=" +
      a.seed
    );
  };
  const go = (v: Partial<Route>) => {
    location.hash = url(v);
  };
  const [id, en, cn, , Page] = pages.find((p) => p[0] === r.page) || pages[0];
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [id]);
  return (
    <Context.Provider value={{ ...r, t, go, theme }}>
      <aside className={open ? "open" : ""}>
        <div className="brand">
          <Layers size={30} />
          <div>
            SHA-256<small>Differential SAT</small>
          </div>
        </div>
        <nav>
          <small>{t("RESEARCH", "研究分析")}</small>
          {pages.map(([key, a, b, Icon]) => (
            <a
              key={key}
              href={url({ page: key })}
              aria-current={id === key ? "page" : undefined}
              onClick={() => show(false)}
            >
              <Icon size={18} />
              {t(a, b)}
            </a>
          ))}
        </nav>
        <footer>
          SHA-256 / 18 {t("steps", "步")}
          <br />
          {t("Standard IV · No padding", "標準 IV · 無填充")}
        </footer>
      </aside>
      <main>
        <header>
          <button
            className="menu"
            aria-label={t("Menu", "選單")}
            onClick={() => show(!open)}
          >
            <Menu />
          </button>
          <span className="crumb">Differential SAT　/　{t(en, cn)}</span>
          <div className="switch">
            {["formal", "pilot"].map((p) => (
              <button
                key={p}
                aria-pressed={p === r.phase}
                onClick={() => go({ phase: p })}
              >
                {p === "formal" ? "Formal" : "Pilot"}
              </button>
            ))}
          </div>
          <button
            onClick={() => {
              localStorage.lang = zh ? "en" : "zh";
              lang(!zh);
            }}
          >
            {zh ? "EN" : "繁中"}
          </button>
          <button
            aria-label={t("Theme", "主題")}
            onClick={() =>
              change((localStorage.theme = theme === "dark" ? "light" : "dark"))
            }
          >
            {theme === "dark" ? <Sun /> : <Moon />}
          </button>
          <a href={github} aria-label="GitHub">
            GitHub <ExternalLink size={14} />
          </a>
        </header>
        <article>
          <h1>{t(en, cn)}</h1>
          <Load<Summary> paths={[r.phase + "/summary"]}>
            {(s) => <Page key={r.phase} s={s} />}
          </Load>
        </article>
      </main>
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
