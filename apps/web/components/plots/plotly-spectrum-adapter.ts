import type { PlotlyFigure } from "@/components/plots/plotly-2d-adapter";
import { PLOTLY_BASE_CONFIG, PLOTLY_LIGHT } from "@/components/plots/plotly-theme";
import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import type { PlotlyConfig, PlotlyLayout, PlotlyTrace } from "plotly.js-dist-min";

interface SpectrumSeries {
  name_key?: string;
  panel?: "amplitude" | "phase";
  x?: Array<number | null>;
  y?: Array<number | null>;
}

/** Build two synchronized vertical subplots: |F(ω)| (amplitude) and arg F(ω) (phase). */
export function buildPlotlySpectrumFigure(plot: PlotSpec, locale: ClientLocale): PlotlyFigure {
  const seriesList = (plot.series ?? []) as SpectrumSeries[];
  const ampSeries = seriesList.find((s) => s.panel === "amplitude") ?? seriesList[0];
  const phaseSeries = seriesList.find((s) => s.panel === "phase") ?? seriesList[1];

  const ampLabel = ampSeries?.name_key
    ? translate(locale, ampSeries.name_key)
    : translate(locale, "plots.series.amplitude");
  const phaseLabel = phaseSeries?.name_key
    ? translate(locale, phaseSeries.name_key)
    : translate(locale, "plots.series.phase");

  const data: PlotlyTrace[] = [
    {
      type: "scatter",
      mode: "lines",
      name: ampLabel,
      x: ampSeries?.x ?? [],
      y: ampSeries?.y ?? [],
      xaxis: "x",
      yaxis: "y",
      connectgaps: false,
      line: { color: PLOTLY_LIGHT.primaryLine, width: 2.25 },
      hovertemplate: "(%{x:.3f}, %{y:.3f})<extra>" + ampLabel + "</extra>",
    },
    {
      type: "scatter",
      mode: "lines",
      name: phaseLabel,
      x: phaseSeries?.x ?? [],
      y: phaseSeries?.y ?? [],
      xaxis: "x2",
      yaxis: "y2",
      connectgaps: false,
      line: { color: PLOTLY_LIGHT.tertiaryLine, width: 2.0 },
      hovertemplate: "(%{x:.3f}, %{y:.3f} rad)<extra>" + phaseLabel + "</extra>",
    },
  ];

  const axes = (plot.axes ?? {}) as {
    x_label?: string;
    amp_label?: string;
    phase_label?: string;
    x_range?: [number, number];
    phase_range?: [number, number];
  };

  const title = translate(locale, plot.title_key, plot.title_params ?? {});
  const layout: PlotlyLayout = {
    font: { family: PLOTLY_LIGHT.fontFamily, color: PLOTLY_LIGHT.axisColor },
    title: { text: title, font: { size: 13, color: PLOTLY_LIGHT.titleColor } },
    xaxis: {
      anchor: "y",
      showticklabels: false,
      ...(axes.x_range ? { range: axes.x_range } : {}),
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
    },
    yaxis: {
      title: { text: axes.amp_label ?? "|F|", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.56, 1.0],
      anchor: "x",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    xaxis2: {
      title: { text: axes.x_label ?? "ω [rad/s]", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      anchor: "y2",
      matches: "x",
      ...(axes.x_range ? { range: axes.x_range } : {}),
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    yaxis2: {
      title: { text: axes.phase_label ?? "arg(F) [rad]", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.0, 0.42],
      anchor: "x2",
      ...(axes.phase_range ? { range: axes.phase_range } : { range: [-3.4, 3.4] }),
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    margin: { l: 58, r: 24, t: 48, b: 52 },
    legend: { orientation: "h", y: -0.18, font: { color: PLOTLY_LIGHT.legendColor, size: 11 } },
    hovermode: "x unified",
    paper_bgcolor: PLOTLY_LIGHT.paperBg,
    plot_bgcolor: PLOTLY_LIGHT.plotBg,
    autosize: true,
    height: 460,
  };

  const config: PlotlyConfig = { ...PLOTLY_BASE_CONFIG };

  return { data, layout, config };
}
