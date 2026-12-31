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

/** Compact removable assumption pills with an inline quick-add bar. */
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
    <div className="space-y-2.5 rounded-[10px] border border-[#E2E8E5] bg-[#F7FAF8] p-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
          {translate(locale, "ui.assumptions.heading")}
        </span>
        {QUICK_PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => addItem(preset.item)}
            className="rounded-full border border-[#E2E8E5] bg-white px-2.5 py-0.5 font-mono text-[11px] text-[#5E6E77] transition-colors hover:border-[#00A84E] hover:bg-[#E6F7EE] hover:text-[#007F3B]"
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
              className="inline-flex items-center gap-1 rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#007F3B]"
            >
              {a.symbol} {PREDICATE_LABELS[a.predicate] ?? a.predicate} {a.value}
              <button
                type="button"
                aria-label={`remove ${a.symbol}`}
                onClick={() => removeAt(idx)}
                className="rounded-full p-0.5 text-[#5E6E77] transition-colors hover:bg-white hover:text-[#C8433E]"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-1.5">
        <div className="inline-flex items-stretch overflow-hidden rounded-[8px] border border-[#E2E8E5] bg-white focus-within:border-[#00A84E]">
          <input
            type="text"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            placeholder={translate(locale, "ui.assumptions.symbol_placeholder")}
            className="w-20 px-2.5 py-1.5 font-mono text-xs text-[#2D3940] placeholder:text-[#8A99A2] focus:outline-none"
          />
          <select
            value={predicate}
            onChange={(e) => setPredicate(e.target.value)}
            aria-label="Predicate"
            className="border-x border-[#E2E8E5] bg-[#F7FAF8] px-2 py-1.5 font-mono text-xs font-medium text-[#007F3B] focus:outline-none"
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
            className="w-16 px-2.5 py-1.5 font-mono text-xs text-[#2D3940] placeholder:text-[#8A99A2] focus:outline-none"
          />
        </div>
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
          className="inline-flex items-center gap-1 rounded-[8px] bg-[#00A84E] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#007F3B]"
        >
          <Plus className="h-3.5 w-3.5" />
          {translate(locale, "ui.assumptions.add")}
        </button>
      </div>
    </div>
  );
}
