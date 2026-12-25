"use client";

import { KatexMath } from "@/components/steps/KatexMath";
import { SubstepsAccordion } from "@/components/steps/SubstepsAccordion";
import { translate } from "@/lib/i18n";
import type { ClientLocale, StepNode } from "@shared/generated";
import { Check, CheckCircle2, Copy } from "lucide-react";
import { useState } from "react";

interface StepCardProps {
  locale: ClientLocale;
  step: StepNode;
  isExpanded: boolean;
  onToggleExpand: () => void;
  expandedMap: Record<string, boolean>;
  onToggleStep: (stepId: string) => void;
}

export function StepCard({
  locale,
  step,
  isExpanded,
  onToggleExpand,
  expandedMap,
  onToggleStep,
}: StepCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(step.equation_line_latex);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      setCopied(false);
    }
  };

  return (
    <article
      data-testid={`step-card-${step.step_id}`}
      className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-700">
            {step.index}
          </span>
          <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-800">
            {step.rule_id}
          </span>
          {step.verification.status === "passed" && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3 w-3" />
              {translate(locale, "ui.steps.verified_badge")}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => void handleCopy()}
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-800"
        >
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          <span>{translate(locale, copied ? "ui.steps.copied" : "ui.steps.copy_latex")}</span>
        </button>
      </div>

      <p className="mt-2 text-sm text-slate-700">
        {translate(locale, step.explanation_key, step.explanation_params)}
      </p>

      <div className="mt-3 overflow-x-auto rounded-md bg-slate-50 px-3 py-2 text-base">
        <KatexMath latex={step.equation_line_latex} displayMode />
      </div>

      <SubstepsAccordion
        locale={locale}
        substeps={step.substeps ?? []}
        isExpanded={isExpanded}
        onToggle={onToggleExpand}
        expandedMap={expandedMap}
        onToggleStep={onToggleStep}
      />
    </article>
  );
}
