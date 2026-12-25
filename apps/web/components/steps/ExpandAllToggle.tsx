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
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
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
