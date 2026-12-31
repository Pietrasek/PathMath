"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import dynamic from "next/dynamic";

const PlotCanvasClient = dynamic(
  () => import("@/components/plots/PlotCanvasClient").then((mod) => mod.PlotCanvasClient),
  { ssr: false },
);

const SUPPORTED_PLOT_TYPES: ReadonlySet<PlotSpec["type"]> = new Set([
  "cartesian_2d",
  "cartesian_2d_area",
  "surface_3d",
  "contour_2d",
  "vector_field_2d",
  "vector_field_3d",
  "spectrum_amp_phase",
  "bode_rlc",
  "wavefunction_1d",
]);

interface PlotRendererProps {
  locale: ClientLocale;
  plots: PlotSpec[];
}

/** SSR-safe PlotSpec renderer backed by Plotly.js (Decision 4A). */
export function PlotRenderer({ locale, plots }: PlotRendererProps) {
  if (!plots || plots.length === 0) {
    return null;
  }

  return (
    <section className="space-y-4" aria-label={translate(locale, "plots.section_heading")}>
      {plots.map((plot) => (
        <div key={plot.plot_id}>
          {SUPPORTED_PLOT_TYPES.has(plot.type) ? (
            <PlotCanvasClient plot={plot} locale={locale} />
          ) : (
            <div className="rounded-[10px] border border-[#E2E8E5] bg-white p-3 text-xs text-[#5E6E77] shadow-[0_1px_3px_rgba(55,68,76,0.04)]">
              {translate(locale, plot.title_key, plot.title_params ?? {})}
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
