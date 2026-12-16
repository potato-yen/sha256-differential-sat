import { useEffect, useRef } from "react";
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
}: {
  title: string;
  note: string;
  option: ec.EChartsCoreOption;
  height?: number;
  click?: (value: number[]) => void;
  min?: number;
  data?: unknown;
  exportMeta?: { prefix: string; meta: Record<string, unknown> };
}) {
  const { theme, t, phase } = useApp();
  const ref = useRef<HTMLDivElement>(null),
    chart = useRef<ec.EChartsType | null>(null);
  useEffect(() => {
    const el = ref.current!,
      c = (chart.current = ec.init(
        el,
        { categoryAxis: {}, valueAxis: {} },
        { renderer: "svg" },
      ));
    const ro = new ResizeObserver(() => c.resize());
    ro.observe(el);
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
    c.setOption(
      {
        animation: false,
        backgroundColor: css("surface"),
        textStyle: { color: css("text"), fontFamily: "system-ui" },
        color: [css("accent"), css("ok")],
        grid: { left: 62, right: 24, top: 36, bottom: 58 },

        ...option,
        tooltip: {
          confine: true,
          transitionDuration: 0,
          backgroundColor: css("canvas"),
          borderColor: css("border"),
          textStyle: { color: css("text"), fontSize: 12 },
          ...(option.tooltip as object),
        },
        xAxis: axisStyle(option.xAxis),
        yAxis: axisStyle(option.yAxis),
        legend: {
          top: 0,
          bottom: "auto",
          selectedMode: false,
          ...(option.legend as object),
          textStyle: { color: css("text") },
        },
      },
      true,
    );
    c.off("click");
    if (click) c.on("click", (p) => click(p.value as number[]));
  }, [option, theme, click]);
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
      <div className={min ? "scroll" : "chart-frame"}>
        <div
          role="img"
          aria-label={title + " · " + note}
          ref={ref}
          style={{ height, minWidth: min }}
        />
      </div>
    </section>
  );
}
