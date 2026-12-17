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
// Below this frame width (a phone in portrait) charts drop their desktop
// minimum width and are laid out to fit instead of scrolling sideways.
export const COMPACT = 430;
type Obj = Record<string, any>;
const one = (a: unknown): Obj => (a && !Array.isArray(a) ? (a as Obj) : {});
const DEFAULT_GRID = { left: 62, right: 24, top: 36, bottom: 58 };
// Tighter margins, smaller axis text, rotated crowded category labels and
// scrollable legends, so a chart that fits a desktop card fits a phone.
function compactOption(option: Obj, width: number): Obj {
  const grid = { ...DEFAULT_GRID, ...one(option.grid) };
  const extra = { bottom: 0 };
  const shrink = (a: Obj, horizontal: boolean) => {
    if (!a || Array.isArray(a) || !Object.keys(a).length) return a;
    const label: Obj = { ...a.axisLabel, fontSize: 10 };
    const n = a.type === "category" ? (a.data?.length ?? 0) : 0;
    if (horizontal && n) {
      const room = (width - 40) / n;
      if (n > 16 && room < 14) label.interval = "auto";
      if (room < 46 && n <= 16) {
        label.rotate = 40;
        extra.bottom = 24;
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
  const xAxis = shrink(one(option.xAxis), true);
  const yAxis = shrink(one(option.yAxis), false);
  const side = (v: unknown, cap: number) =>
    typeof v === "number" ? Math.min(Math.round(v * 0.7), cap) : v;
  return {
    ...option,
    grid: {
      ...grid,
      left: side(grid.left, 112),
      right: side(grid.right, 14),
      bottom:
        typeof grid.bottom === "number"
          ? grid.bottom + extra.bottom
          : grid.bottom,
    },
    ...(option.xAxis ? { xAxis } : {}),
    ...(option.yAxis ? { yAxis } : {}),
    legend: {
      type: "scroll",
      itemGap: 8,
      ...option.legend,
      textStyle: { fontSize: 11 },
    },
  };
}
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
    [width, setWidth] = useState(0);
  const compact = width > 0 && width < COMPACT,
    minWidth = compact && !keepMin ? 0 : min;
  useEffect(() => {
    const el = ref.current!,
      c = (chart.current = ec.init(
        el,
        { categoryAxis: {}, valueAxis: {} },
        { renderer: "svg" },
      ));
    const ro = new ResizeObserver(() => {
      // Ignore zero widths (hidden or mid-layout) so a chart keeps its layout.
      const w = frame.current!.clientWidth;
      if (w) setWidth(w);
      c.resize();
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
    });
    const base = compact ? compactOption(option as Obj, width) : option;
    c.setOption(
      {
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
      },
      true,
    );
    c.off("click");
    if (click) c.on("click", (p) => click(p.value as number[]));
  }, [option, theme, click, compact, compact ? width : 0]);
  function save(ext: string) {
    const svg = chart.current!.renderToSVGString(),
      file = (exportMeta?.prefix ?? phase) + "-" + title + "." + ext;
    if (ext === "svg") return download(file, svg, "image/svg+xml");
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
      <div ref={frame} className={minWidth ? "scroll" : "chart-frame"}>
        <div
          role="img"
          aria-label={title + " · " + note}
          ref={ref}
          style={{ height, minWidth }}
        />
      </div>
    </section>
  );
}
