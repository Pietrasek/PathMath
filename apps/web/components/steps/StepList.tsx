"use client";

import { FallbackWarningBanner } from "@/components/layout/FallbackWarningBanner";
import { DimensionalErrorCard } from "@/components/physics/DimensionalErrorCard";
import { ExpandAllToggle } from "@/components/steps/ExpandAllToggle";
import { KatexMath } from "@/components/steps/KatexMath";
import { RichMathText } from "@/components/steps/RichMathText";
import { StepCard } from "@/components/steps/StepCard";
import { translate } from "@/lib/i18n";
import type { ClientLocale, DimensionVector, SolutionDocument, StepNode } from "@shared/generated";
import { useEffect, useMemo, useState } from "react";

const DIM_ENTRIES: Array<{ key: keyof DimensionVector; label: string }> = [
  { key: "L", label: "L" },
  { key: "M", label: "M" },
  { key: "T", label: "T" },
  { key: "I", label: "I" },
  { key: "Theta", label: "Θ" },
  { key: "N", label: "N" },
  { key: "J", label: "J" },
];

function collectIdsWithSubsteps(steps: StepNode[]): string[] {
  const ids: string[] = [];
  for (const step of steps) {
    const subs = step.substeps ?? [];
    if (subs.length > 0) {
      ids.push(step.step_id);
      ids.push(...collectIdsWithSubsteps(subs));
    }
  }
  return ids;
}

interface StepListProps {
  locale: ClientLocale;
  document: SolutionDocument | null;
}

/** Displays SolutionDocument steps as a calm proof notebook (Decision 2A). */
export function StepList({ locale, document }: StepListProps) {
  const expandableIds = useMemo(
    () => (document ? collectIdsWithSubsteps(document.steps ?? []) : []),
    [document],
  );

  const [expandedMap, setExpandedMap] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!document) {
      setExpandedMap({});
      return;
    }
    const defaultOpen = document.problem.detail_level === "detailed";
    const initial: Record<string, boolean> = {};
    for (const id of expandableIds) {
      initial[id] = defaultOpen;
    }
    setExpandedMap(initial);
  }, [document, expandableIds]);

  if (!document) {
    return (
      <div className="rounded-[4px] border border-dashed border-[#222A25] bg-[#0F1311] px-6 py-10 text-center text-sm text-[#5D6B62]">
        {translate(locale, "ui.steps.empty")}
      </div>
    );
  }

  const allExpanded =
    expandableIds.length > 0 && expandableIds.every((id) => Boolean(expandedMap[id]));

  const setAll = (value: boolean) => {
    const next: Record<string, boolean> = {};
    for (const id of expandableIds) {
      next[id] = value;
    }
    setExpandedMap(next);
  };

  const toggleStep = (stepId: string) => {
    setExpandedMap((prev) => ({ ...prev, [stepId]: !prev[stepId] }));
  };

  return (
    <section className="space-y-5" data-testid="step-list">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#222A25] pb-2.5">
        <div className="flex items-center gap-3">
          <h2 className="font-serif text-lg font-medium tracking-[-0.015em] text-[#ECEEEB]">
            {translate(locale, "ui.steps.heading")}
          </h2>
          {document.diagnostics.cache_hit && (
            <span className="rounded-[3px] border border-[#222A25] bg-[#161B18] px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#8E9B92]">
              {translate(locale, "ui.steps.cache_hit")}
            </span>
          )}
        </div>
        {expandableIds.length > 0 && (
          <ExpandAllToggle
            locale={locale}
            allExpanded={allExpanded}
            onExpandAll={() => setAll(true)}
            onCollapseSubsteps={() => setAll(false)}
          />
        )}
      </div>

      {document.status === "solved_with_fallback" && (
        <FallbackWarningBanner
          locale={locale}
          warningKey={document.diagnostics.fallback_warning_key}
        />
      )}

      {document.diagnostics.error &&
        (document.status === "dimensional_error" ? (
          <DimensionalErrorCard locale={locale} error={document.diagnostics.error} />
        ) : (
          <div
            role="alert"
            className="rounded-[4px] border border-[#3D2220] border-l-2 border-l-[#D97066] bg-[#1D1313] px-4 py-3 text-sm text-[#D97066]"
          >
            <RichMathText
              locale={locale}
              messageKey={document.diagnostics.error.message_key}
              params={document.diagnostics.error.message_params}
            />
          </div>
        ))}

      {(document.steps ?? []).length > 0 && (
        <div className="divide-y divide-[#1A211D]">
          {(document.steps ?? []).map((step) => (
            <StepCard
              key={step.step_id}
              locale={locale}
              step={step}
              isExpanded={Boolean(expandedMap[step.step_id])}
              onToggleExpand={() => toggleStep(step.step_id)}
              expandedMap={expandedMap}
              onToggleStep={toggleStep}
            />
          ))}
        </div>
      )}

      {document.result && (
        <div className="rounded-[4px] border border-[#222A25] border-l-2 border-l-[#4E9F6E] bg-[#101B15] px-5 py-4">
          <div className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#9BC7AA]">
            {translate(locale, "ui.steps.result_label")}
          </div>
          <div className="math-scroll-x mt-2.5 text-[1.35rem] text-[#ECEEEB]">
            <KatexMath latex={document.result.latex} displayMode />
          </div>
          {(document.result.unit ||
            document.result.numeric_approx ||
            document.result.dimension_vector) && (
            <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[#1D2D24] pt-3 font-mono text-xs text-[#9BC7AA]">
              {document.result.unit && (
                <span>
                  <span className="text-[#5D6B62]">
                    {translate(locale, "ui.physics.result_unit_label")}:{" "}
                  </span>
                  <span className="text-[#ECEEEB]">{document.result.unit}</span>
                </span>
              )}
              {document.result.numeric_approx && (
                <span>
                  <span className="text-[#5D6B62]">
                    {translate(locale, "ui.physics.result_approx_label")}:{" "}
                  </span>
                  <span className="text-[#ECEEEB]">≈ {document.result.numeric_approx}</span>
                </span>
              )}
              {document.result.dimension_vector && (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[#5D6B62]">
                    {translate(locale, "ui.physics.result_dim_label")}:
                  </span>
                  <div className="inline-flex overflow-hidden rounded-[3px] border border-[#222A25] bg-[#0B0D0C]">
                    {DIM_ENTRIES.map(({ key, label }) => {
                      const val = Number(document.result?.dimension_vector?.[key] ?? 0);
                      return (
                        <span
                          key={key}
                          className={`border-r border-[#222A25] px-2 py-0.5 text-[11px] last:border-r-0 ${
                            val !== 0 ? "bg-[#16271E] text-[#9BC7AA]" : "text-[#5D6B62]"
                          }`}
                        >
                          {label}:{val}
                        </span>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
