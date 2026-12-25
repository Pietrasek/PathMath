"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale, PlotSpec } from "@shared/generated";
import dynamic from "next/dynamic";

const PlotCanvasClient = dynamic(
  () => import("@/components/plots/PlotCanvasClient").then((mod) => mod.PlotCanvasClient),
  { ssr: false },
);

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
    <section className="space-y-3" aria-label={translate(locale, "plots.section_heading")}>
      {plots.map((plot) => (
        <div key={plot.plot_id}>
          {plot.type === "cartesian_2d" ||
          plot.type === "cartesian_2d_area" ||
          plot.type === "surface_3d" ||
          plot.type === "contour_2d" ||
          plot.type === "vector_field_2d" ||
          plot.type === "vector_field_3d" ? (
            <PlotCanvasClient plot={plot} locale={locale} />
          ) : (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              {translate(locale, plot.title_key, plot.title_params ?? {})}
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
