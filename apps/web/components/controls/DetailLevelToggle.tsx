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
    <div className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-100 p-0.5">
      {(["standard", "detailed"] as const).map((level) => {
        const active = value === level;
        const key =
          level === "standard" ? "ui.steps.detail_standard" : "ui.steps.detail_detailed";
        return (
          <button
            key={level}
            type="button"
            onClick={() => onChange(level)}
            className={`rounded-md px-3 py-1 text-xs font-medium transition ${
              active
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {translate(locale, key)}
          </button>
        );
      })}
    </div>
  );
}
