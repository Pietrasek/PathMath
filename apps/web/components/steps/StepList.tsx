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

/** Displays SolutionDocument steps along an Origami Path leading to the Final Result card (2A). */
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
      <div className="rounded-[12px] border border-dashed border-[#D3DFD8] bg-white/70 px-6 py-10 text-center text-sm text-[#8A99A2]">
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
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2E8E5] pb-2.5">
        <div className="flex items-center gap-2.5">
          <h2 className="text-lg font-bold tracking-[-0.02em] text-[#2D3940]">
            {translate(locale, "ui.steps.heading")}
          </h2>
          {document.diagnostics.cache_hit && (
            <span className="rounded-full bg-[#F0F5F2] px-2.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wider text-[#5E6E77]">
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
            className="rounded-[10px] border border-[#F3CECC] border-l-[3px] border-l-[#C8433E] bg-[#FDF3F2] px-4 py-3 text-sm text-[#C8433E]"
          >
            <RichMathText
              locale={locale}
              messageKey={document.diagnostics.error.message_key}
              params={document.diagnostics.error.message_params}
            />
          </div>
        ))}

      {(document.steps ?? []).length > 0 && (
        <div className="rounded-[12px] border border-[#E2E8E5] bg-white px-5 py-2 shadow-[0_1px_3px_rgba(55,68,76,0.04)]">
          <div className="divide-y divide-[#EDF2EF]">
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
        </div>
      )}

      {document.result && (
        <div className="rounded-[12px] border border-[#CFEAD9] border-l-[3px] border-l-[#00A84E] bg-[#F3FBF6] px-5 py-4 shadow-[0_1px_3px_rgba(55,68,76,0.04)]">
          <div className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-[#007F3B]">
            {translate(locale, "ui.steps.result_label")}
          </div>
          <div className="math-scroll-x mt-2.5 text-[1.35rem] text-[#2D3940]">
            <KatexMath latex={document.result.latex} displayMode />
          </div>
          {(document.result.unit ||
            document.result.numeric_approx ||
            document.result.dimension_vector) && (
            <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[#DCECE2] pt-3 font-mono text-xs text-[#5E6E77]">
              {document.result.unit && (
                <span>
                  <span className="text-[#8A99A2]">
                    {translate(locale, "ui.physics.result_unit_label")}:{" "}
                  </span>
                  <span className="font-semibold text-[#2D3940]">{document.result.unit}</span>
                </span>
              )}
              {document.result.numeric_approx && (
                <span>
                  <span className="text-[#8A99A2]">
                    {translate(locale, "ui.physics.result_approx_label")}:{" "}
                  </span>
                  <span className="font-semibold text-[#2D3940]">
                    ≈ {document.result.numeric_approx}
                  </span>
                </span>
              )}
              {document.result.dimension_vector && (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[#8A99A2]">
                    {translate(locale, "ui.physics.result_dim_label")}:
                  </span>
                  <div className="inline-flex overflow-hidden rounded-[6px] border border-[#DCE8E1] bg-white">
                    {DIM_ENTRIES.map(({ key, label }) => {
                      const val = Number(document.result?.dimension_vector?.[key] ?? 0);
                      return (
                        <span
                          key={key}
                          className={`border-r border-[#EDF2EF] px-2 py-0.5 text-[11px] last:border-r-0 ${
                            val !== 0
                              ? "bg-[#E6F7EE] font-semibold text-[#007F3B]"
                              : "text-[#8A99A2]"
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
