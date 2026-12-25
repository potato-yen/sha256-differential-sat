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
  FlaskConical,
  ArrowLeftRight,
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
import {
  Followups,
  followupRoute,
  followupUrl,
  type FollowupRoute,
} from "./followups";
import {
  CrossSolver,
  crossSolverRoute,
  crossSolverUrl,
  type CrossSolverRoute,
} from "./cross_solver";
import "./style.css";

const pages = [
  ["overview", "Overview", "研究總覽", PanelsTopLeft, Overview],
  ["performance", "Performance", "求解效能", ChartNoAxesCombined, Performance],
  ["factorial", "Factorial Analysis", "因子分析", GitFork, Factorial],
  ["differential", "Differential Explorer", "差分探索", Grid3X3, Differential],
  ["solver", "Solver Behavior", "求解器行為", Activity, Solver],
  ["data", "Data Explorer", "資料探索", Database, DataExplorer],
] as const;

function route(hash = location.hash): Route {
  const [id, query] = hash.slice(1).split("?"),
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

function followupScrollKey(followup: FollowupRoute) {
  if (followup.view === "batch") return followup.plan;
  if (followup.view === "ablation") return "ablation-" + followup.sub;
  return followup.view;
}

function App() {
  const [locationState, setLocation] = useState(() => {
      const followup = followupRoute(location.hash);
      const cross = crossSolverRoute(location.hash);
      return {
        research: followup || cross ? route("") : route(),
        followup,
        cross,
      };
    }),
    [zh, lang] = useState(localStorage.lang === "zh"),
    [theme, change] = useState(
      localStorage.theme === "light" ? "light" : "dark",
    ),
    [open, show] = useState(false);
  const { research: r, followup, cross } = locationState;
  const t = (a: string, b: string) => (zh ? b : a);
  document.documentElement.dataset.theme = theme;
  document.documentElement.lang = zh ? "zh-Hant" : "en";
  useEffect(() => {
    const update = () => {
      const nextFollowup = followupRoute(location.hash);
      const nextCross = crossSolverRoute(location.hash);
      if (nextFollowup) {
        const hash = followupUrl(nextFollowup);
        if (location.hash !== hash)
          history.replaceState(history.state, "", hash);
      } else if (nextCross) {
        const hash = crossSolverUrl(nextCross);
        if (location.hash !== hash)
          history.replaceState(history.state, "", hash);
      }
      setLocation((previous) => ({
        research: nextFollowup || nextCross ? previous.research : route(),
        followup: nextFollowup,
        cross: nextCross,
      }));
      show(false);
    };
    update();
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
  const label = cross
    ? t("Cross-Solver Analysis", "跨求解器分析")
    : followup
      ? t("Follow-up Studies", "補充延伸研究")
      : t(en, cn);
  const navigateFollowup = (next: FollowupRoute) => {
    location.hash = followupUrl(next);
  };
  const navigateCross = (next: CrossSolverRoute) => {
    location.hash = crossSolverUrl(next);
  };
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [
    id,
    cross ? "cross-" + cross.phase : "",
    followup ? followupScrollKey(followup) : "",
  ]);

  const headerBadge = cross
    ? t(
        `Round 2 · P1 · ${cross.phase === "pilot" ? "Pilot (1–5)" : "Formal (101–200)"}`,
        `第二輪 · P1 · ${cross.phase === "pilot" ? "Pilot（1–5）" : "Formal（101–200）"}`,
      )
    : followup
      ? followup.view === "ablation"
        ? t(
            "Round 2 · P2 Pre-specified · seeds 301–400",
            "第二輪 · P2 預先指定 · seeds 301–400",
          )
        : followup.view === "propagation"
          ? t("Round 2 · P3 Mechanism Probe", "第二輪 · P3 機制探針")
          : followup.view === "batch"
            ? t(
                "Round 1 · Exploratory · seeds 201–300",
                "第一輪 · 探索實驗 · seeds 201–300",
              )
            : t(
                "Round 1 (201–300) · Round 2 (P2–P3)",
                "第一輪（201–300）· 第二輪（P2–P3）",
              )
      : null;

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") show(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <Context.Provider value={{ ...r, t, go, theme }}>
      {open && (
        <div
          className="backdrop"
          aria-hidden="true"
          onClick={() => show(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <div className="brand">
          <Layers size={30} />
          <div>
            SHA-256<small>Differential SAT</small>
          </div>
        </div>
        <nav>
          <small>{t("CORE EXPERIMENT", "核心實驗")}</small>
          {pages.map(([key, a, b, Icon]) => (
            <a
              key={key}
              href={url({ page: key })}
              aria-current={
                !followup && !cross && id === key ? "page" : undefined
              }
              onClick={() => show(false)}
            >
              <Icon size={18} />
              {t(a, b)}
            </a>
          ))}
          <small className="nav-section">
            {t("EXTENDED STUDIES", "延伸研究")}
          </small>
          <a
            href={crossSolverUrl({ phase: "formal" })}
            aria-current={cross ? "page" : undefined}
            onClick={() => show(false)}
          >
            <ArrowLeftRight size={18} />
            {t("Cross-Solver Analysis", "跨求解器分析")}
          </a>
          <a
            href={followupUrl({ view: "overview" })}
            aria-current={followup ? "page" : undefined}
            onClick={() => show(false)}
          >
            <FlaskConical size={18} />
            {t("Follow-up Studies", "補充延伸研究")}
          </a>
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
          <span className="crumb">Differential SAT　/　{label}</span>
          {headerBadge ? (
            <span className="followup-header">{headerBadge}</span>
          ) : (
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
          )}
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
        <article className={followup || cross ? "followups" : undefined}>
          <h1>{label}</h1>
          {cross ? (
            <CrossSolver route={cross} navigate={navigateCross} />
          ) : followup ? (
            <Followups route={followup} navigate={navigateFollowup} />
          ) : (
            <Load<Summary> paths={[r.phase + "/summary"]}>
              {(s) => <Page key={r.phase} s={s} />}
            </Load>
          )}
        </article>
      </main>
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
