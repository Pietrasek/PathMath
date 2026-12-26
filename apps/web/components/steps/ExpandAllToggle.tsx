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
      className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#222A25] bg-[#111513] px-3 py-1 font-mono text-[11px] text-[#9BC7AA] transition-colors hover:border-[#313E36] hover:bg-[#161B18] hover:text-[#ECEEEB]"
    >
      {allExpanded ? (
        <>
          <ChevronsDownUp className="h-3.5 w-3.5" />
          <span>{translate(locale, "ui.steps.collapse_substeps")}</span>
        </>
      ) : (
        <>
          <ChevronsUpDown className="h-3.5 w-3.5" />
          <span>{translate(locale, "ui.steps.expand_all")}</span>
        </>
      )}
    </button>
  );
}
