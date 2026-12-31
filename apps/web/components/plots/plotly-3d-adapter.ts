import type { PlotlyFigure } from "@/components/plots/plotly-2d-adapter";
import {
  PLOTLY_BASE_CONFIG,
  PLOTLY_EMERALD_COLORSCALE,
  PLOTLY_LIGHT,
} from "@/components/plots/plotly-theme";
import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import type { PlotlyConfig, PlotlyLayout, PlotlyTrace } from "plotly.js-dist-min";

interface RawSeries3D {
  name_key?: string;
  name_params?: Record<string, string | number>;
  kind?: string;
  x?: Array<number | null> | number[][];
  y?: Array<number | null> | number[][];
  z?: Array<number | null> | Array<Array<number | null>>;
  u?: number[];
  v?: number[];
  w?: number[];
  labels?: string[];
  colorscale?: string;
  opacity?: number;
}

function buildQuiver2DTraces(series: RawSeries3D, label: string): PlotlyTrace[] {
  const xs = (series.x ?? []) as number[];
  const ys = (series.y ?? []) as number[];
  const us = series.u ?? [];
  const vs = series.v ?? [];
  if (xs.length === 0) return [];

  let maxMag = 0;
  for (let i = 0; i < xs.length; i += 1) {
    const mag = Math.hypot(us[i] ?? 0, vs[i] ?? 0);
    if (mag > maxMag) maxMag = mag;
  }
  const uniqueX = Array.from(new Set(xs)).sort((a, b) => a - b);
  const cellStep =
    uniqueX.length > 1 ? Math.max(uniqueX[1]! - uniqueX[0]!, 0.1) : 0.6;
  const scale = maxMag > 1e-9 ? (0.72 * cellStep) / maxMag : 1;

  const lineX: Array<number | null> = [];
  const lineY: Array<number | null> = [];
  const headX: number[] = [];
  const headY: number[] = [];
  for (let i = 0; i < xs.length; i += 1) {
    const x0 = xs[i] ?? 0;
    const y0 = ys[i] ?? 0;
    const dx = (us[i] ?? 0) * scale;
    const dy = (vs[i] ?? 0) * scale;
    lineX.push(x0, x0 + dx, null);
    lineY.push(y0, y0 + dy, null);
    headX.push(x0 + dx);
    headY.push(y0 + dy);
  }
  return [
    {
      type: "scatter",
      mode: "lines",
      name: label,
      x: lineX,
      y: lineY,
      connectgaps: false,
      line: { color: PLOTLY_LIGHT.primaryLine, width: 1.6 },
    },
    {
      type: "scatter",
      mode: "markers",
      name: label,
      x: headX,
      y: headY,
      marker: { size: 5, color: PLOTLY_LIGHT.primaryDark, symbol: "triangle-up" },
    },
  ];
}

function resolveColorscale(raw?: string): string | Array<[number, string]> {
  if (!raw || raw === "Viridis") {
    return PLOTLY_EMERALD_COLORSCALE;
  }
  return raw;
}

/** Pure adapter transforming declarative PlotSpec (3D/contour/vector fields) to Plotly.js. */
export function buildPlotly3DFigure(plot: PlotSpec, locale: ClientLocale): PlotlyFigure {
  const seriesList = (plot.series ?? []) as RawSeries3D[];
  const data: PlotlyTrace[] = [];

  for (const s of seriesList) {
    const label = s.name_key ? translate(locale, s.name_key, s.name_params ?? {}) : "";
    const colorscale = resolveColorscale(s.colorscale);
    if (s.kind === "surface") {
      data.push({
        type: "surface",
        name: label,
        x: s.x,
        y: s.y,
        z: s.z,
        colorscale,
        opacity: s.opacity ?? 0.92,
        showscale: true,
        colorbar: { tickfont: { color: PLOTLY_LIGHT.tickColor, size: 10 } },
      });
    } else if (s.kind === "contour") {
      data.push({
        type: "contour",
        name: label,
        x: s.x,
        y: s.y,
        z: s.z,
        colorscale,
        showscale: true,
        colorbar: { tickfont: { color: PLOTLY_LIGHT.tickColor, size: 10 } },
        contours: {
          coloring: "heatmap",
          showlabels: true,
          labelfont: { color: PLOTLY_LIGHT.titleColor, size: 10 },
        },
      });
    } else if (s.kind === "quiver_2d") {
      data.push(...buildQuiver2DTraces(s, label));
    } else if (s.kind === "cone_3d") {
      data.push({
        type: "cone",
        name: label,
        x: s.x,
        y: s.y,
        z: s.z,
        u: s.u,
        v: s.v,
        w: s.w,
        colorscale,
        sizemode: "scaled",
        sizeref: 0.6,
        anchor: "tail",
        showscale: true,
        colorbar: { tickfont: { color: PLOTLY_LIGHT.tickColor, size: 10 } },
      });
    } else if (s.kind === "markers_3d") {
      data.push({
        type: "scatter3d",
        mode: "markers+text",
        name: label,
        x: s.x,
        y: s.y,
        z: s.z,
        text: s.labels ?? [],
        textfont: { color: PLOTLY_LIGHT.titleColor },
        marker: { size: 6, color: PLOTLY_LIGHT.secondaryLine, symbol: "circle" },
      });
    } else if (s.kind === "markers_2d") {
      data.push({
        type: "scatter",
        mode: "markers+text",
        name: label,
        x: s.x,
        y: s.y,
        text: s.labels ?? [],
        textfont: { color: PLOTLY_LIGHT.titleColor },
        marker: { size: 8, color: PLOTLY_LIGHT.secondaryLine, symbol: "x" },
      });
    } else if (s.kind === "curve_3d") {
      data.push({
        type: "scatter3d",
        mode: "lines",
        name: label,
        x: s.x,
        y: s.y,
        z: s.z,
        line: { color: PLOTLY_LIGHT.secondaryLine, width: 4 },
      });
    } else if (s.kind === "curve_2d") {
      data.push({
        type: "scatter",
        mode: "lines",
        name: label,
        x: s.x,
        y: s.y,
        line: { color: PLOTLY_LIGHT.secondaryLine, width: 2.5 },
      });
    }
  }

  const axes = (plot.axes ?? {}) as {
    x_label?: string;
    y_label?: string;
    z_label?: string;
    x_range?: [number, number];
    y_range?: [number, number];
  };
  const title = translate(locale, plot.title_key, plot.title_params ?? {});
  const is3D = plot.type === "surface_3d" || plot.type === "vector_field_3d";

  const sceneAxisStyle = {
    backgroundcolor: PLOTLY_LIGHT.plotBg,
    gridcolor: PLOTLY_LIGHT.gridColor,
    zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
    linecolor: PLOTLY_LIGHT.zeroLineColor,
    tickfont: { color: PLOTLY_LIGHT.tickColor, size: 10 },
    titlefont: { color: PLOTLY_LIGHT.axisColor, size: 11 },
    showbackground: true,
  };

  const layout: PlotlyLayout = is3D
    ? {
        font: { family: PLOTLY_LIGHT.fontFamily, color: PLOTLY_LIGHT.axisColor },
        title: { text: title, font: { size: 13, color: PLOTLY_LIGHT.titleColor } },
        scene: {
          bgcolor: PLOTLY_LIGHT.paperBg,
          xaxis: { ...sceneAxisStyle, title: { text: axes.x_label ?? "x" } },
          yaxis: { ...sceneAxisStyle, title: { text: axes.y_label ?? "y" } },
          zaxis: { ...sceneAxisStyle, title: { text: axes.z_label ?? "z" } },
          aspectmode: "auto",
        },
        margin: { l: 12, r: 12, t: 44, b: 12 },
        paper_bgcolor: PLOTLY_LIGHT.paperBg,
        autosize: true,
        height: 420,
      }
    : {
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
        hovermode: "closest",
        paper_bgcolor: PLOTLY_LIGHT.paperBg,
        plot_bgcolor: PLOTLY_LIGHT.plotBg,
        autosize: true,
        height: 380,
      };

  const config: PlotlyConfig = { ...PLOTLY_BASE_CONFIG };

  return { data, layout, config };
}
