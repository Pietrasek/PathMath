"use client";

import { translate } from "@/lib/i18n";
import type { AssumptionItem, ClientLocale } from "@shared/generated";
import { Plus, X } from "lucide-react";
import { useState } from "react";

const QUICK_PRESETS: Array<{ label: string; item: AssumptionItem }> = [
  { label: "x ∈ ℝ", item: { symbol: "x", predicate: "in", value: "R", source: "user" } },
  { label: "a > 0", item: { symbol: "a", predicate: "gt", value: "0", source: "user" } },
  { label: "m > 0", item: { symbol: "m", predicate: "gt", value: "0", source: "physical_preset" } },
  { label: "t ≥ 0", item: { symbol: "t", predicate: "ge", value: "0", source: "physical_preset" } },
];

const PREDICATE_LABELS: Record<string, string> = {
  in: "∈",
  gt: ">",
  ge: "≥",
  lt: "<",
  le: "≤",
  ne: "≠",
  eq: "=",
};

interface AssumptionChipsProps {
  locale: ClientLocale;
  assumptions: AssumptionItem[];
  onChange: (next: AssumptionItem[]) => void;
}

export function AssumptionChips({ locale, assumptions, onChange }: AssumptionChipsProps) {
  const [symbol, setSymbol] = useState("");
  const [predicate, setPredicate] = useState<string>("gt");
  const [value, setValue] = useState("0");

  const addItem = (item: AssumptionItem) => {
    const exists = assumptions.some(
      (a) => a.symbol === item.symbol && a.predicate === item.predicate && a.value === item.value,
    );
    if (!exists) {
      onChange([...assumptions, item]);
    }
  };

  const removeAt = (idx: number) => {
    onChange(assumptions.filter((_, i) => i !== idx));
  };

  return (
    <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
          {translate(locale, "ui.assumptions.heading")}
        </span>
        {QUICK_PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => addItem(preset.item)}
            className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs text-slate-700 hover:border-blue-400 hover:bg-blue-50"
          >
            + {preset.label}
          </button>
        ))}
      </div>

      {assumptions.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {assumptions.map((a, idx) => (
            <span
              key={`${a.symbol}-${a.predicate}-${a.value}-${idx}`}
              className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-800"
            >
              {a.symbol} {PREDICATE_LABELS[a.predicate] ?? a.predicate} {a.value}
              <button
                type="button"
                aria-label={`remove ${a.symbol}`}
                onClick={() => removeAt(idx)}
                className="rounded-full p-0.5 hover:bg-blue-100"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-1.5">
        <input
          type="text"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          placeholder={translate(locale, "ui.assumptions.symbol_placeholder")}
          className="w-20 rounded-md border border-slate-300 px-2 py-1 text-xs"
        />
        <select
          value={predicate}
          onChange={(e) => setPredicate(e.target.value)}
          className="rounded-md border border-slate-300 px-1.5 py-1 text-xs"
        >
          <option value="gt">&gt;</option>
          <option value="ge">≥</option>
          <option value="lt">&lt;</option>
          <option value="le">≤</option>
          <option value="ne">≠</option>
          <option value="in">∈</option>
        </select>
        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={translate(locale, "ui.assumptions.value_placeholder")}
          className="w-20 rounded-md border border-slate-300 px-2 py-1 text-xs"
        />
        <button
          type="button"
          onClick={() => {
            if (!symbol.trim() || !value.trim()) return;
            addItem({
              symbol: symbol.trim(),
              predicate: predicate as AssumptionItem["predicate"],
              value: value.trim(),
              source: "user",
            });
            setSymbol("");
          }}
          className="inline-flex items-center gap-1 rounded-md bg-slate-800 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
        >
          <Plus className="h-3 w-3" />
          {translate(locale, "ui.assumptions.add")}
        </button>
      </div>
    </div>
  );
}
