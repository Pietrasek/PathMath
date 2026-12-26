"use client";

import { FallbackWarningBanner } from "@/components/layout/FallbackWarningBanner";
import { DimensionalErrorCard } from "@/components/physics/DimensionalErrorCard";
import { ExpandAllToggle } from "@/components/steps/ExpandAllToggle";
import { KatexMath } from "@/components/steps/KatexMath";
import { StepCard } from "@/components/steps/StepCard";
import { translate } from "@/lib/i18n";
import type { ClientLocale, DimensionVector, SolutionDocument, StepNode } from "@shared/generated";
import { useEffect, useMemo, useState } from "react";

function formatDimVectorBadge(dv: DimensionVector): string {
  const parts: string[] = [];
  const entries: Array<[string, number]> = [
    ["L", Number(dv.L ?? 0)],
    ["M", Number(dv.M ?? 0)],
    ["T", Number(dv.T ?? 0)],
    ["I", Number(dv.I ?? 0)],
    ["Θ", Number(dv.Theta ?? 0)],
    ["N", Number(dv.N ?? 0)],
    ["J", Number(dv.J ?? 0)],
  ];
  for (const [label, exp] of entries) {
    if (exp !== 0) {
      parts.push(`${label}^${exp}`);
    }
  }
  return parts.length > 0 ? `[${parts.join(" ")}]` : "[1]";
}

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

/** Displays SolutionDocument steps with default collapse in standard and expand in detailed (2A). */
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
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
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
    <section className="space-y-4" data-testid="step-list">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-lg font-semibold text-slate-900">
            {translate(locale, "ui.steps.heading")}
          </h2>
          {document.diagnostics.cache_hit && (
            <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-medium text-slate-700">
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
            className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
          >
            {translate(
              locale,
              document.diagnostics.error.message_key,
              document.diagnostics.error.message_params,
            )}
          </div>
        ))}

      {(document.steps ?? []).length > 0 && (
        <div className="space-y-3">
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
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
            {translate(locale, "ui.steps.result_label")}
          </div>
          <div className="mt-2 overflow-x-auto text-xl">
            <KatexMath latex={document.result.latex} displayMode />
          </div>
          {(document.result.unit ||
            document.result.numeric_approx ||
            document.result.dimension_vector) && (
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              {document.result.unit && (
                <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-emerald-900">
                  {translate(locale, "ui.physics.result_unit_label")}: {document.result.unit}
                </span>
              )}
              {document.result.numeric_approx && (
                <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono text-emerald-900">
                  {translate(locale, "ui.physics.result_approx_label")}: ≈{" "}
                  {document.result.numeric_approx}
                </span>
              )}
              {document.result.dimension_vector && (
                <span className="rounded-full bg-sky-100 px-2.5 py-0.5 font-mono text-sky-900">
                  {translate(locale, "ui.physics.result_dim_label")}:{" "}
                  {formatDimVectorBadge(document.result.dimension_vector)}
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
