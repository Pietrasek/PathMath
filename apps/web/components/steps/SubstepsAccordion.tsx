"use client";

import { StepCard } from "@/components/steps/StepCard";
import { translate } from "@/lib/i18n";
import type { ClientLocale, StepNode } from "@shared/generated";
import { ChevronDown, ChevronRight } from "lucide-react";

interface SubstepsAccordionProps {
  locale: ClientLocale;
  substeps: StepNode[];
  isExpanded: boolean;
  onToggle: () => void;
  expandedMap: Record<string, boolean>;
  onToggleStep: (stepId: string) => void;
}

export function SubstepsAccordion({
  locale,
  substeps,
  isExpanded,
  onToggle,
  expandedMap,
  onToggleStep,
}: SubstepsAccordionProps) {
  if (substeps.length === 0) {
    return null;
  }

  return (
    <div className="mt-2.5 pl-1">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={isExpanded}
        className="inline-flex items-center gap-1 font-mono text-[11px] text-[#9BC7AA] transition-colors hover:text-[#ECEEEB]"
      >
        {isExpanded ? (
          <ChevronDown className="h-3.5 w-3.5" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5" />
        )}
        <span>
          {translate(locale, "ui.steps.substeps_toggle", { count: substeps.length })}
        </span>
      </button>

      {isExpanded && (
        <div className="mt-2 ml-1.5 space-y-0.5" data-testid="substeps-content">
          {substeps.map((sub) => (
            <StepCard
              key={sub.step_id}
              locale={locale}
              step={sub}
              isExpanded={Boolean(expandedMap[sub.step_id])}
              onToggleExpand={() => onToggleStep(sub.step_id)}
              expandedMap={expandedMap}
              onToggleStep={onToggleStep}
            />
          ))}
        </div>
      )}
    </div>
  );
}
