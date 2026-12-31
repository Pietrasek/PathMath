"use client";

import { KatexMath } from "@/components/steps/KatexMath";
import { RichMathText } from "@/components/steps/RichMathText";
import { SubstepsAccordion } from "@/components/steps/SubstepsAccordion";
import { translate } from "@/lib/i18n";
import type { ClientLocale, StepNode } from "@shared/generated";
import { Check, Copy } from "lucide-react";
import { useState } from "react";

interface StepCardProps {
  locale: ClientLocale;
  step: StepNode;
  isExpanded: boolean;
  onToggleExpand: () => void;
  expandedMap: Record<string, boolean>;
  onToggleStep: (stepId: string) => void;
}

/** Light "Origami Path" step node with emerald guiding line and RichMathText explanations. */
export function StepCard({
  locale,
  step,
  isExpanded,
  onToggleExpand,
  expandedMap,
  onToggleStep,
}: StepCardProps) {
  const [copied, setCopied] = useState(false);
  const isNested = step.level > 0;
  const paddedIndex = String(step.index).padStart(2, "0");
  const addedDomains = step.domain_conditions_added ?? [];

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
      className={`group/step relative border-l-2 transition-colors ${
        isNested
          ? "border-[#CFEAD9] py-2.5 pl-4 hover:border-[#00A84E]"
          : "border-[#DCE8E1] py-4 pl-5 hover:border-[#00A84E]"
      }`}
    >
      {/* Subtle path node marker along the leading vertical line */}
      {!isNested && (
        <span
          aria-hidden="true"
          className="absolute top-[22px] -left-[5px] h-2 w-2 rounded-full border-[1.5px] border-[#00A84E] bg-white transition-colors group-hover/step:bg-[#00A84E]"
        />
      )}

      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1.5">
        <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2.5 gap-y-1">
          <span className="shrink-0 font-mono text-xs font-semibold tabular-nums text-[#8A99A2]">
            {paddedIndex}
          </span>
          <p className="min-w-0 flex-1 text-sm leading-relaxed text-[#5E6E77]">
            <RichMathText
              locale={locale}
              messageKey={step.explanation_key}
              params={step.explanation_params}
            />
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <span className="rounded-full bg-[#F0F5F2] px-2 py-0.5 font-mono text-[10px] font-medium text-[#5E6E77]">
            {step.rule_id}
          </span>
          {step.verification.status === "passed" && (
            <span
              className="inline-flex items-center text-[#00A84E]"
              title={translate(locale, "ui.steps.verified_badge")}
            >
              <Check className="h-3.5 w-3.5" />
              <span className="sr-only">{translate(locale, "ui.steps.verified_badge")}</span>
            </span>
          )}
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1 rounded-[6px] px-1.5 py-0.5 font-mono text-[11px] text-[#8A99A2] transition-colors hover:bg-[#F0F5F2] hover:text-[#2D3940]"
          >
            {copied ? <Check className="h-3 w-3 text-[#00A84E]" /> : <Copy className="h-3 w-3" />}
            <span>{translate(locale, copied ? "ui.steps.copied" : "ui.steps.copy_latex")}</span>
          </button>
        </div>
      </div>

      <div
        className={`math-scroll-x mt-2.5 rounded-[8px] px-1 py-1 text-[#2D3940] ${
          isNested ? "text-[1.03rem]" : "text-[1.18rem]"
        }`}
      >
        <KatexMath latex={step.equation_line_latex} displayMode />
      </div>

      {addedDomains.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-[#5E6E77]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
            {translate(locale, "ui.page.domain_conditions")}:
          </span>
          {addedDomains.map((cond, idx) => (
            <span
              key={`${cond}-${idx}`}
              className="inline-flex items-center rounded-[6px] border border-[#F3DFBA] bg-[#FEF9EF] px-2 py-0.5 text-[#8F5312]"
            >
              <KatexMath latex={cond} className="inline-math" />
            </span>
          ))}
        </div>
      )}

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
