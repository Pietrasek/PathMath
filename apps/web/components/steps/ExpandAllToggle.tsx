"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { ChevronsDownUp, ChevronsUpDown } from "lucide-react";

interface ExpandAllToggleProps {
  locale: ClientLocale;
  allExpanded: boolean;
  onExpandAll: () => void;
  onCollapseSubsteps: () => void;
}

/** Single-click Expand all steps / Collapse substeps control (Decision 2A). */
export function ExpandAllToggle({
  locale,
  allExpanded,
  onExpandAll,
  onCollapseSubsteps,
}: ExpandAllToggleProps) {
  return (
    <button
      type="button"
      data-testid="expand-all-toggle"
      onClick={allExpanded ? onCollapseSubsteps : onExpandAll}
      className="inline-flex items-center gap-1.5 rounded-full border border-[#E2E8E5] bg-white px-3 py-1 text-xs font-medium text-[#37444C] shadow-[0_1px_2px_rgba(55,68,76,0.04)] transition-colors hover:border-[#00A84E] hover:bg-[#F3FBF6] hover:text-[#007F3B]"
    >
      {allExpanded ? (
        <>
          <ChevronsDownUp className="h-3.5 w-3.5 text-[#007F3B]" />
          <span>{translate(locale, "ui.steps.collapse_substeps")}</span>
        </>
      ) : (
        <>
          <ChevronsUpDown className="h-3.5 w-3.5 text-[#007F3B]" />
          <span>{translate(locale, "ui.steps.expand_all")}</span>
        </>
      )}
    </button>
  );
}
