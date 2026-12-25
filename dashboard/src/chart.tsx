import { useEffect, useRef, useState } from "react";
import * as ec from "echarts/core";
import {
  BarChart,
  LineChart,
  ScatterChart,
  BoxplotChart,
  HeatmapChart,
  CustomChart,
} from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
  MarkLineComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { css, download, useApp } from "./shared";
ec.use([
  BarChart,
  LineChart,
  ScatterChart,
  BoxplotChart,
  HeatmapChart,
  CustomChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
  MarkLineComponent,
  SVGRenderer,
]);
export const cat = (data: (string | number)[]) => ({
  type: "category",
  data,
  axisLabel: { interval: 0 },
});
export const axis = (name: string, log = false) => ({
  type: log ? "log" : "value",
  name,
  nameLocation: "middle",
  nameGap: 42,
  scale: log,
  splitLine: { lineStyle: { color: css("border") } },
});
// On a phone (viewport at most PHONE px, the CSS breakpoint for stacked
// tables) charts drop their desktop minimum width and are laid out to fit
// instead of scrolling sideways. Desktop windows never use this layout.
export const PHONE = 640;
type Obj = Record<string, any>;
const plain = (a: unknown): a is Obj =>
  !!a && typeof a === "object" && !Array.isArray(a);
let ruler: CanvasRenderingContext2D | null = null;
// Width of legend text as the browser draws it (11 px system-ui), so the row
// estimate also holds for Chinese labels.
const textWidth = (s: string) => {
  ruler ??= document.createElement("canvas").getContext("2d");
  if (!ruler) return s.length * 11;
  ruler.font = "11px system-ui";
  return ruler.measureText(s).width;
};
const DEFAULT_GRID = { left: 62, right: 24, top: 36, bottom: 58 };
// Rough width of a 10 px label: mono-like digits and ASCII take ~6 px.
const labelWidth = (s: unknown) => String(s).length * 6.2;
// Tighter margins, smaller axis text, rotated or thinned crowded category
// labels and wrapped legends, so a chart that fits a desktop card fits a
// phone. Arrays of axes or grids are left as they are.
function compactOption(option: Obj, width: number): Obj {
  const side = (v: unknown, cap: number) =>
    typeof v === "number" ? Math.min(Math.round(v * 0.7), cap) : v;
  const grid: Obj | null = plain(option.grid)
    ? { ...DEFAULT_GRID, ...option.grid }
    : !option.grid
      ? { ...DEFAULT_GRID }
      : null;
  if (grid) {
    grid.left = side(grid.left, 112);
    grid.right = side(grid.right, 14);
  }
  const plot =
    width -
    (typeof grid?.left === "number" ? grid.left : 44) -
    (typeof grid?.right === "number" ? grid.right : 14);
  const shrink = (a: unknown, horizontal: boolean) => {
    if (!plain(a) || !Object.keys(a).length) return a;
    const label: Obj = {
      ...a.axisLabel,
      fontSize: 10,
      hideOverlap: true,
      ...(typeof a.axisLabel?.lineHeight === "number"
        ? { lineHeight: Math.min(a.axisLabel.lineHeight, 12) }
        : {}),
    };
    const fixed =
      a.axisLabel?.interval !== undefined && a.axisLabel.interval !== 0;
    const data: unknown[] = a.type === "category" ? (a.data ?? []) : [];
    if (horizontal && data.length && !fixed) {
      const room = plot / data.length,
        widest = Math.max(...data.map(labelWidth));
      if (widest > room - 4) {
        if (room >= 14 && data.length <= 16) {
          label.rotate = 40;
          if (grid && typeof grid.bottom === "number")
            grid.bottom += Math.min(40, Math.round(widest * 0.64) - 8);
        } else label.interval = "auto";
      }
    }
    return {
      ...a,
      axisLabel: label,
      ...(a.nameGap
        ? { nameGap: Math.min(a.nameGap, horizontal ? 30 : 34) }
        : {}),
      nameTextStyle: { ...a.nameTextStyle, fontSize: 11 },
    };
  };
  // Wrap the legend onto as many lines as it needs instead of paging it, so
  // every series stays identifiable, and move the plot down to make room.
  const given: Obj = plain(option.legend) ? option.legend : {};
  const names: string[] = Array.isArray(given.data)
    ? given.data.map((d: unknown) => (plain(d) ? d.name : d))
    : (Array.isArray(option.series) ? option.series : [])
        .map((s: Obj) => s?.name)
        .filter((n: unknown) => typeof n === "string" && n);
  const legend: Obj = {
    ...given,
    type: "plain",
    left: 0,
    right: 0,
    itemGap: 8,
    itemWidth: 18,
    textStyle: { ...given.textStyle, fontSize: 11 },
  };
  if (given.show !== false && names.length) {
    let rows = 1,
      x = 0;
    for (const name of [...new Set(names)]) {
      // Icon (18 px; line and bar icons draw up to 24 px with the text gap),
      // text and item gap, plus 2 px so the estimate never falls short.
      const w = 18 + 6 + textWidth(String(name)) + 8 + 2;
      // The legend has 5 px padding on each side.
      if (x && x + w - 8 > width - 10) {
        rows += 1;
        x = 0;
      }
      x += w;
    }
    if (grid && typeof grid.top === "number")
      grid.top = Math.max(grid.top, rows * 22 + 16);
  }
  const xAxis = shrink(option.xAxis, true),
    yAxis = shrink(option.yAxis, false);
  return {
    ...option,
    ...(grid ? { grid } : {}),
    ...(option.xAxis ? { xAxis } : {}),
    ...(option.yAxis ? { yAxis } : {}),
    legend,
  };
}
// Theme colours and defaults around a chart option. `base` is the option as
// laid out (desktop or phone); the tooltip always comes from `option`.
const styled = (base: Obj, option: Obj) => {
  const style = {
    axisLabel: { color: css("muted") },
    nameTextStyle: { color: css("muted") },
    axisLine: { lineStyle: { color: css("border") } },
  };
  const axisStyle = (a: unknown) => ({
    ...style,
    ...(a as object),
    axisLabel: {
      ...style.axisLabel,
      ...(a as { axisLabel?: object }).axisLabel,
    },
    nameTextStyle: {
      ...style.nameTextStyle,
      ...(a as { nameTextStyle?: object }).nameTextStyle,
    },
  });
  return {
    animation: false,
    backgroundColor: css("surface"),
    textStyle: { color: css("text"), fontFamily: "system-ui" },
    color: [css("accent"), css("ok")],
    grid: { left: 62, right: 24, top: 36, bottom: 58 },

    ...base,
    tooltip: {
      confine: true,
      transitionDuration: 0,
      backgroundColor: css("canvas"),
      borderColor: css("border"),
      textStyle: { color: css("text"), fontSize: 12 },
      ...(option.tooltip as object),
    },
    xAxis: axisStyle(base.xAxis),
    yAxis: axisStyle(base.yAxis),
    legend: {
      top: 0,
      bottom: "auto",
      selectedMode: false,
      ...(base.legend as object),
      textStyle: { ...(base.legend as Obj)?.textStyle, color: css("text") },
    },
  };
};
// Exports taken on a phone use the desktop layout at this width (or the
// chart's minimum width, if larger), so a figure does not depend on the device.
const EXPORT_WIDTH = 720;
export const dot = (value: unknown, color: string) => ({
  value,
  itemStyle: { color },
});
export function Chart({
  title,
  note,
  option,
  height = 280,
  click,
  min = 0,
  data,
  exportMeta,
  keepMin = false,
}: {
  title: string;
  note: string;
  option: ec.EChartsCoreOption;
  height?: number;
  click?: (value: number[]) => void;
  min?: number;
  data?: unknown;
  exportMeta?: { prefix: string; meta: Record<string, unknown> };
  // Keep the minimum width on phones too and scroll sideways instead, for
  // charts with one column per seed that cannot be read when squeezed.
  keepMin?: boolean;
}) {
  const { theme, t, phase } = useApp();
  const ref = useRef<HTMLDivElement>(null),
    frame = useRef<HTMLDivElement>(null),
    chart = useRef<ec.EChartsType | null>(null),
    [width, setWidth] = useState(0),
    [phone, setPhone] = useState(
      () => matchMedia(`(max-width: ${PHONE}px)`).matches,
    );
  // The frame can be equally wide on a phone and in a two-column desktop
  // card, so follow the breakpoint itself, not only the frame width.
  useEffect(() => {
    const mq = matchMedia(`(max-width: ${PHONE}px)`),
      change = () => setPhone(mq.matches);
    change();
    mq.addEventListener("change", change);
    return () => mq.removeEventListener("change", change);
  }, []);
  const compact = width > 0 && phone,
    minWidth = compact && !keepMin ? 0 : min;
  useEffect(() => {
    const el = ref.current!,
      c = (chart.current = ec.init(
        el,
        { categoryAxis: {}, valueAxis: {} },
        { renderer: "svg" },
      ));
    let lastW = 0,
      lastH = 0;
    const ro = new ResizeObserver(() => {
      // Ignore zero widths (hidden or mid-layout) so a chart keeps its layout.
      const w = frame.current!.clientWidth;
      if (w) setWidth(w);
      const ew = el.clientWidth,
        eh = el.clientHeight;
      if (ew > 0 && eh > 0 && (ew !== lastW || eh !== lastH)) {
        lastW = ew;
        lastH = eh;
        c.resize();
      }
    });
    ro.observe(el);
    ro.observe(frame.current!);
    return () => {
      ro.disconnect();
      c.dispose();
    };
  }, []);
  useEffect(() => {
    const c = chart.current!;
    // A chart that keeps its minimum width lays out its labels for that width.
    const base = compact
      ? compactOption(option as Obj, Math.max(width, minWidth))
      : option;
    c.setOption(styled(base, option), true);
    c.off("click");
    if (click) c.on("click", (p) => click(p.value as number[]));
  }, [option, theme, click, compact, compact ? width : 0, minWidth]);
  // On a phone, render the desktop layout off screen for SVG and PNG exports.
  function exportSVG() {
    if (!compact) return chart.current!.renderToSVGString();
    // A detached element with an explicit size, not SSR mode: SSR registers
    // a global hook that adds metadata attributes to every chart's SVG.
    const c = ec.init(
      document.createElement("div"),
      { categoryAxis: {}, valueAxis: {} },
      { renderer: "svg", width: Math.max(min, EXPORT_WIDTH), height },
    );
    try {
      c.setOption(styled(option as Obj, option as Obj));
      return c.renderToSVGString();
    } finally {
      c.dispose();
    }
  }
  function save(ext: string) {
    const file = (exportMeta?.prefix ?? phase) + "-" + title + "." + ext;
    if (ext === "json")
      return download(
        file,
        JSON.stringify(
          {
            ...(exportMeta?.meta ?? { phase }),
            title,
            note,
            data: data ?? option.series,
            x: option.xAxis,
            y: option.yAxis,
          },
          null,
          2,
        ),
      );
    const svg = exportSVG();
    if (ext === "svg") return download(file, svg, "image/svg+xml");
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = img.width * 2;
      canvas.height = img.height * 2;
      canvas
        .getContext("2d")!
        .drawImage(img, 0, 0, canvas.width, canvas.height);
      const a = document.createElement("a");
      a.download = file;
      a.href = canvas.toDataURL();
      a.click();
    };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }
  return (
    <section>
      <div className="between">
        <h2>{title}</h2>
        <select
          className="export"
          aria-label={t("Export ", "匯出") + title}
          value=""
          onChange={(e) => save(e.target.value)}
        >
          <option disabled value="">
            {t("Export", "匯出")}
          </option>
          {["svg", "png", "json"].map((x) => (
            <option key={x} value={x}>
              {x.toUpperCase()}
            </option>
          ))}
        </select>
      </div>
      <p>{note}</p>
      {compact && minWidth > width && (
        <small className="scroll-hint">
          {t("Swipe sideways to see the whole chart", "左右滑動查看完整圖表")}
        </small>
      )}
      <div
        ref={frame}
        className={minWidth ? "scroll chart-scroll" : "chart-frame"}
        data-compact={compact || undefined}
      >
        <div
          role="img"
          aria-label={title + " · " + note}
          ref={ref}
          style={{ height, minWidth, overflow: "clip" }}
        />
      </div>
    </section>
  );
}
