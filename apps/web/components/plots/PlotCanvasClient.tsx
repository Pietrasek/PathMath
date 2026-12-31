"use client";

import { buildPlotly2DFigure } from "@/components/plots/plotly-2d-adapter";
import { buildPlotly3DFigure } from "@/components/plots/plotly-3d-adapter";
import {
  buildPlotlyBodeRlcFigure,
  buildPlotlyWavefunction1dFigure,
} from "@/components/plots/plotly-physics-adapter";
import { buildPlotlySpectrumFigure } from "@/components/plots/plotly-spectrum-adapter";
import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import { useEffect, useRef } from "react";

interface PlotCanvasClientProps {
  plot: PlotSpec;
  locale: ClientLocale;
}

const THREE_D_TYPES = new Set([
  "surface_3d",
  "contour_2d",
  "vector_field_2d",
  "vector_field_3d",
]);

/** Client-only Plotly.js canvas with zoom/pan/hover and PNG/SVG export buttons. */
export function PlotCanvasClient({ plot, locale }: PlotCanvasClientProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const plotlyRef = useRef<typeof import("plotly.js-dist-min") | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    let cancelled = false;
    const figure =
      plot.type === "bode_rlc"
        ? buildPlotlyBodeRlcFigure(plot, locale)
        : plot.type === "wavefunction_1d"
          ? buildPlotlyWavefunction1dFigure(plot, locale)
          : plot.type === "spectrum_amp_phase"
            ? buildPlotlySpectrumFigure(plot, locale)
            : THREE_D_TYPES.has(plot.type)
              ? buildPlotly3DFigure(plot, locale)
              : buildPlotly2DFigure(plot, locale);

    void import("plotly.js-dist-min").then((Plotly) => {
      if (cancelled || !containerRef.current) return;
      plotlyRef.current = Plotly;
      void Plotly.newPlot(containerRef.current, figure.data, figure.layout, figure.config);
    });

    return () => {
      cancelled = true;
      if (plotlyRef.current && el) {
        plotlyRef.current.purge(el);
      }
    };
  }, [plot, locale]);

  const handleExport = (format: "png" | "svg") => {
    const el = containerRef.current;
    const Plotly = plotlyRef.current;
    if (!el || !Plotly) return;
    void Plotly.downloadImage(el, {
      format,
      filename: plot.plot_id,
      width: 960,
      height: 540,
    });
  };

  return (
    <div className="space-y-2 rounded-[12px] border border-[#E2E8E5] bg-white p-4 shadow-[0_1px_3px_rgba(55,68,76,0.05)]">
      <div className="flex flex-wrap items-center justify-end gap-2">
        <button
          type="button"
          onClick={() => handleExport("png")}
          className="rounded-full border border-[#E2E8E5] bg-[#F0F5F2] px-3 py-1 font-mono text-[11px] font-medium text-[#5E6E77] transition-colors hover:border-[#B8E6CD] hover:bg-[#E6F7EE] hover:text-[#007F3B]"
        >
          {translate(locale, "plots.export_png")}
        </button>
        <button
          type="button"
          onClick={() => handleExport("svg")}
          className="rounded-full border border-[#E2E8E5] bg-[#F0F5F2] px-3 py-1 font-mono text-[11px] font-medium text-[#5E6E77] transition-colors hover:border-[#B8E6CD] hover:bg-[#E6F7EE] hover:text-[#007F3B]"
        >
          {translate(locale, "plots.export_svg")}
        </button>
      </div>
      <div
        ref={containerRef}
        data-testid={`plot-canvas-${plot.plot_id}`}
        className="w-full min-h-[360px]"
      />
    </div>
  );
}
