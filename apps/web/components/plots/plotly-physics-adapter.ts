import type { PlotlyFigure } from "@/components/plots/plotly-2d-adapter";
import { PLOTLY_BASE_CONFIG, PLOTLY_LIGHT } from "@/components/plots/plotly-theme";
import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import type { PlotlyConfig, PlotlyLayout, PlotlyShape, PlotlyTrace } from "plotly.js-dist-min";

interface PhysicsSeries {
  name_key?: string;
  panel?: string;
  x?: Array<number | null>;
  y?: Array<number | null>;
}

/** Build dual log-frequency Bode subplots: magnitude [dB] and phase [°]. */
export function buildPlotlyBodeRlcFigure(plot: PlotSpec, locale: ClientLocale): PlotlyFigure {
  const seriesList = (plot.series ?? []) as PhysicsSeries[];
  const magSeries = seriesList.find((s) => s.panel === "magnitude") ?? seriesList[0];
  const phaseSeries = seriesList.find((s) => s.panel === "phase") ?? seriesList[1];

  const magLabel = magSeries?.name_key
    ? translate(locale, magSeries.name_key)
    : translate(locale, "plots.bode_rlc.magnitude");
  const phaseLabel = phaseSeries?.name_key
    ? translate(locale, phaseSeries.name_key)
    : translate(locale, "plots.bode_rlc.phase");

  const data: PlotlyTrace[] = [
    {
      type: "scatter",
      mode: "lines",
      name: magLabel,
      x: magSeries?.x ?? [],
      y: magSeries?.y ?? [],
      xaxis: "x",
      yaxis: "y",
      line: { color: PLOTLY_LIGHT.primaryLine, width: 2.3 },
      hovertemplate: "f=%{x:.3g} Hz, %{y:.2f} dB<extra>" + magLabel + "</extra>",
    },
    {
      type: "scatter",
      mode: "lines",
      name: phaseLabel,
      x: phaseSeries?.x ?? [],
      y: phaseSeries?.y ?? [],
      xaxis: "x2",
      yaxis: "y2",
      line: { color: PLOTLY_LIGHT.secondaryLine, width: 2.1 },
      hovertemplate: "f=%{x:.3g} Hz, %{y:.1f}°<extra>" + phaseLabel + "</extra>",
    },
  ];

  const axes = (plot.axes ?? {}) as {
    x_label?: string;
    mag_label?: string;
    phase_label?: string;
    f0?: number;
  };
  const title = translate(locale, plot.title_key, plot.title_params ?? {});

  const shapes: PlotlyShape[] = [];
  if (typeof axes.f0 === "number" && Number.isFinite(axes.f0) && axes.f0 > 0) {
    shapes.push({
      type: "line",
      x0: axes.f0,
      x1: axes.f0,
      y0: 0,
      y1: 1,
      xref: "x",
      yref: "paper",
      line: { color: PLOTLY_LIGHT.dangerLine, width: 1.4, dash: "dash" },
    });
  }

  const layout: PlotlyLayout = {
    font: { family: PLOTLY_LIGHT.fontFamily, color: PLOTLY_LIGHT.axisColor },
    title: { text: title, font: { size: 13, color: PLOTLY_LIGHT.titleColor } },
    xaxis: {
      type: "log",
      anchor: "y",
      showticklabels: false,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
    },
    yaxis: {
      title: { text: axes.mag_label ?? "|H(jω)| [dB]", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.56, 1.0],
      anchor: "x",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    xaxis2: {
      type: "log",
      title: { text: axes.x_label ?? "f [Hz]", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      anchor: "y2",
      matches: "x",
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    yaxis2: {
      title: { text: axes.phase_label ?? "∠H(jω) [°]", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.0, 0.42],
      anchor: "x2",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    shapes,
    margin: { l: 64, r: 24, t: 48, b: 54 },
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

/** Build dual 1D QM subplots: wavefunction ψ_n(x) and probability density |ψ_n(x)|². */
export function buildPlotlyWavefunction1dFigure(plot: PlotSpec, locale: ClientLocale): PlotlyFigure {
  const seriesList = (plot.series ?? []) as PhysicsSeries[];
  const psiSeries = seriesList.find((s) => s.panel === "psi") ?? seriesList[0];
  const probSeries = seriesList.find((s) => s.panel === "prob") ?? seriesList[1];

  const psiLabel = psiSeries?.name_key
    ? translate(locale, psiSeries.name_key)
    : translate(locale, "plots.wavefunction_1d.psi");
  const probLabel = probSeries?.name_key
    ? translate(locale, probSeries.name_key)
    : translate(locale, "plots.wavefunction_1d.prob");

  const data: PlotlyTrace[] = [
    {
      type: "scatter",
      mode: "lines",
      name: psiLabel,
      x: psiSeries?.x ?? [],
      y: psiSeries?.y ?? [],
      xaxis: "x",
      yaxis: "y",
      line: { color: PLOTLY_LIGHT.primaryLine, width: 2.3 },
      hovertemplate: "(%{x:.3f}, %{y:.4f})<extra>" + psiLabel + "</extra>",
    },
    {
      type: "scatter",
      mode: "lines",
      name: probLabel,
      x: probSeries?.x ?? [],
      y: probSeries?.y ?? [],
      xaxis: "x2",
      yaxis: "y2",
      fill: "tozeroy",
      fillcolor: PLOTLY_LIGHT.areaFill,
      line: { color: PLOTLY_LIGHT.primaryDark, width: 2.0 },
      hovertemplate: "(%{x:.3f}, %{y:.4f})<extra>" + probLabel + "</extra>",
    },
  ];

  const axes = (plot.axes ?? {}) as {
    x_label?: string;
    psi_label?: string;
    prob_label?: string;
    energy_label?: string;
    energy_ref?: number;
  };
  const title = translate(locale, plot.title_key, plot.title_params ?? {});
  const yRef = typeof axes.energy_ref === "number" ? axes.energy_ref : 0;

  const layout: PlotlyLayout = {
    font: { family: PLOTLY_LIGHT.fontFamily, color: PLOTLY_LIGHT.axisColor },
    title: { text: title, font: { size: 13, color: PLOTLY_LIGHT.titleColor } },
    xaxis: {
      anchor: "y",
      showticklabels: false,
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
    },
    yaxis: {
      title: { text: axes.psi_label ?? "ψ_n(x)", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.56, 1.0],
      anchor: "x",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    xaxis2: {
      title: { text: axes.x_label ?? "x", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      anchor: "y2",
      matches: "x",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    yaxis2: {
      title: { text: axes.prob_label ?? "|ψ_n(x)|²", font: { color: PLOTLY_LIGHT.axisColor, size: 12 } },
      domain: [0.0, 0.42],
      anchor: "x2",
      zeroline: true,
      zerolinecolor: PLOTLY_LIGHT.zeroLineColor,
      gridcolor: PLOTLY_LIGHT.gridColor,
      linecolor: PLOTLY_LIGHT.zeroLineColor,
      tickfont: { color: PLOTLY_LIGHT.tickColor, size: 11 },
    },
    shapes: [
      {
        type: "line",
        x0: 0,
        x1: 1,
        y0: yRef,
        y1: yRef,
        xref: "paper",
        yref: "y",
        line: { color: PLOTLY_LIGHT.secondaryLine, width: 1.2, dash: "dot" },
      },
    ],
    annotations: axes.energy_label
      ? [
          {
            xref: "paper",
            yref: "y",
            x: 0.99,
            y: yRef,
            text: axes.energy_label,
            showarrow: false,
            xanchor: "right",
            yanchor: "bottom",
            font: { size: 11, color: PLOTLY_LIGHT.secondaryLine, family: PLOTLY_LIGHT.monoFamily },
          },
        ]
      : [],
    margin: { l: 60, r: 24, t: 48, b: 54 },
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
