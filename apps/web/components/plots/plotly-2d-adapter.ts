import {
  PLOTLY_BASE_CONFIG,
  PLOTLY_LIGHT,
  PLOTLY_LINE_PALETTE,
} from "@/components/plots/plotly-theme";
import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import type {
  PlotlyAnnotation,
  PlotlyConfig,
  PlotlyLayout,
  PlotlyShape,
  PlotlyTrace,
} from "plotly.js-dist-min";

export interface PlotlyFigure {
  data: PlotlyTrace[];
  layout: PlotlyLayout;
  config: PlotlyConfig;
}

interface RawSeries {
  name_key?: string;
  name_params?: Record<string, string | number>;
  kind?: string;
  dash?: "solid" | "dash" | "dot" | "dashdot";
  fill?: "none" | "tozeroy" | "tonexty";
  x?: Array<number | null>;
  y?: Array<number | null>;
}

interface RawAnnotation {
  kind?: string;
  x?: number;
  label?: string;
  label_key?: string;
}

/** Pure adapter transforming declarative PlotSpec (2D) to Plotly.js figure payload. */
export function buildPlotly2DFigure(plot: PlotSpec, locale: ClientLocale): PlotlyFigure {
  const seriesList = (plot.series ?? []) as RawSeries[];
  const data: PlotlyTrace[] = [];

  let colorIdx = 0;
  for (const s of seriesList) {
    const label = s.name_key ? translate(locale, s.name_key, s.name_params ?? {}) : "";
    const isArea = s.kind === "area" || s.fill === "tozeroy";
    if (isArea) {
      data.push({
        type: "scatter",
        mode: "lines",
        name: label,
        x: s.x ?? [],
        y: s.y ?? [],
        fill: "tozeroy",
        fillcolor: PLOTLY_LIGHT.areaFill,
        connectgaps: false,
        line: {
          color: PLOTLY_LIGHT.areaBorder,
          width: 1,
        },
        hovertemplate: "(%{x:.3f}, %{y:.3f})<extra>" + label + "</extra>",
      });
    } else {
      const color =
        PLOTLY_LINE_PALETTE[colorIdx % PLOTLY_LINE_PALETTE.length] ?? PLOTLY_LIGHT.primaryLine;
      colorIdx += 1;
      data.push({
        type: "scatter",
        mode: "lines",
        name: label,
        x: s.x ?? [],
        y: s.y ?? [],
        connectgaps: false,
        line: {
          color,
          width: 2.25,
          dash: s.dash ?? "solid",
        },
        hovertemplate: "(%{x:.3f}, %{y:.3f})<extra>" + label + "</extra>",
      });
    }
  }

  const shapes: PlotlyShape[] = [];
  const annotations: PlotlyAnnotation[] = [];
  const rawAnnotations = (plot.annotations ?? []) as RawAnnotation[];

  for (const ann of rawAnnotations) {
    if (typeof ann.x !== "number" || !Number.isFinite(ann.x)) {
      continue;
    }
    if (ann.kind === "vertical_asymptote") {
      shapes.push({
        type: "line",
        x0: ann.x,
        x1: ann.x,
        y0: 0,
        y1: 1,
        yref: "paper",
        line: { color: PLOTLY_LIGHT.dangerLine, width: 1.4, dash: "dash" },
      });
      const text = ann.label_key ? translate(locale, ann.label_key) : (ann.label ?? "asymptote");
      annotations.push({
        x: ann.x,
        y: 0.98,
        yref: "paper",
        text,
        showarrow: false,
        font: { size: 10, color: PLOTLY_LIGHT.dangerLine, family: PLOTLY_LIGHT.monoFamily },
        xanchor: "left",
        yanchor: "top",
      });
    } else if (ann.kind === "bound_marker") {
      shapes.push({
        type: "line",
        x0: ann.x,
        x1: ann.x,
        y0: 0,
        y1: 1,
        yref: "paper",
        line: { color: PLOTLY_LIGHT.secondaryLine, width: 1.1, dash: "dot" },
      });
      if (ann.label) {
        annotations.push({
          x: ann.x,
          y: 0.04,
          yref: "paper",
          text: `${ann.label}=${ann.x}`,
          showarrow: false,
          font: { size: 10, color: PLOTLY_LIGHT.secondaryLine, family: PLOTLY_LIGHT.monoFamily },
          xanchor: "center",
          yanchor: "bottom",
          bgcolor: "rgba(255, 255, 255, 0.9)",
          borderpad: 2,
        });
      }
    }
  }

  const axes = (plot.axes ?? {}) as {
    x_label?: string;
    y_label?: string;
    x_range?: [number, number];
    y_range?: [number, number];
  };

  const title = translate(locale, plot.title_key, plot.title_params ?? {});
  const layout: PlotlyLayout = {
    font: { family: PLOTLY_LIGHT.fontFamily, color: PLOTLY_LIGHT.axisColor },
    title: { text: title, font: { size: 13, color: PLOTLY_LIGHT.titleColor } },
    xaxis: {
      title: { text: axes.x_label ?? "x", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      ...(axes.x_range ? { range: axes.x_range } : {}),
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    yaxis: {
      title: { text: axes.y_label ?? "y", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      ...(axes.y_range ? { range: axes.y_range } : {}),
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    margin: { l: 52, r: 24, t: 44, b: 48 },
    legend: { orientation: "h", y: -0.2, font: { color: PLOTLY_LIGHT.legendColor, size: 11 } },
    hovermode: "closest",
    paper_bgcolor: PLOTLY_LIGHT.paperBg,
    plot_bgcolor: PLOTLY_LIGHT.plotBg,
    shapes,
    annotations,
    autosize: true,
    height: 360,
  };

  const config: PlotlyConfig = { ...PLOTLY_BASE_CONFIG };

  return { data, layout, config };
}
