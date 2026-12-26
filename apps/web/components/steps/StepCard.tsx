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

/** Proof-notebook style step entry with hairline leading rule and inline KaTeX explanations. */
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
      className={`group/step border-l transition-colors ${
        isNested
          ? "border-[#2A4A37] py-2.5 pl-4 hover:border-[#4E9F6E]"
          : "border-[#222A25] py-4 pl-5 hover:border-[#4E9F6E]"
      }`}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2.5 gap-y-1">
          <span className="shrink-0 font-mono text-xs tabular-nums text-[#5D6B62]">
            {paddedIndex}
          </span>
          <p className="min-w-0 flex-1 text-sm leading-relaxed text-[#B6C2BA]">
            <RichMathText
              locale={locale}
              messageKey={step.explanation_key}
              params={step.explanation_params}
            />
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <span className="font-mono text-[11px] text-[#5D6B62]">{step.rule_id}</span>
          {step.verification.status === "passed" && (
            <span
              className="inline-flex items-center gap-1 font-mono text-[11px] text-[#4E9F6E]"
              title={translate(locale, "ui.steps.verified_badge")}
            >
              <Check className="h-3 w-3" />
              <span className="sr-only">{translate(locale, "ui.steps.verified_badge")}</span>
            </span>
          )}
          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1 rounded-[3px] px-1.5 py-0.5 font-mono text-[11px] text-[#5D6B62] opacity-80 transition-colors hover:bg-[#161B18] hover:text-[#ECEEEB] group-hover/step:opacity-100"
          >
            {copied ? <Check className="h-3 w-3 text-[#4E9F6E]" /> : <Copy className="h-3 w-3" />}
            <span>{translate(locale, copied ? "ui.steps.copied" : "ui.steps.copy_latex")}</span>
          </button>
        </div>
      </div>

      <div
        className={`math-scroll-x mt-2.5 py-1 text-[#ECEEEB] ${
          isNested ? "text-[1.05rem]" : "text-[1.18rem]"
        }`}
      >
        <KatexMath latex={step.equation_line_latex} displayMode />
      </div>

      {addedDomains.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#8E9B92]">
          <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
            {translate(locale, "ui.page.domain_conditions")}:
          </span>
          {addedDomains.map((cond, idx) => (
            <span
              key={`${cond}-${idx}`}
              className="inline-flex items-center rounded-[3px] border border-[#222A25] bg-[#111513] px-1.5 py-0.5 text-[#D4A359]"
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
