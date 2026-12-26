"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale, DetailLevel } from "@shared/generated";

interface DetailLevelToggleProps {
  locale: ClientLocale;
  value: DetailLevel;
  onChange: (next: DetailLevel) => void;
}

export function DetailLevelToggle({ locale, value, onChange }: DetailLevelToggleProps) {
  return (
    <div className="inline-flex items-center rounded-[4px] border border-[#222A25] bg-[#0B0D0C] p-0.5 font-mono text-[11px]">
      {(["standard", "detailed"] as const).map((level) => {
        const active = value === level;
        const key =
          level === "standard" ? "ui.steps.detail_standard" : "ui.steps.detail_detailed";
        return (
          <button
            key={level}
            type="button"
            onClick={() => onChange(level)}
            className={`rounded-[3px] px-2.5 py-1 transition-colors ${
              active
                ? "bg-[#16271E] text-[#9BC7AA]"
                : "text-[#5D6B62] hover:text-[#ECEEEB]"
            }`}
          >
            {translate(locale, key)}
          </button>
        );
      })}
    </div>
  );
}
