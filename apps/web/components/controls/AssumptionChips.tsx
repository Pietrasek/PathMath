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
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 font-mono text-[10px] uppercase tracking-[0.12em] text-[#5D6B62]">
          {translate(locale, "ui.assumptions.heading")}
        </span>
        {QUICK_PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => addItem(preset.item)}
            className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-0.5 font-mono text-[11px] text-[#8E9B92] transition-colors hover:border-[#313E36] hover:text-[#9BC7AA]"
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
              className="inline-flex items-center gap-1 rounded-[3px] border border-[#2A4A37] bg-[#16271E] px-2 py-0.5 font-mono text-[11px] text-[#9BC7AA]"
            >
              {a.symbol} {PREDICATE_LABELS[a.predicate] ?? a.predicate} {a.value}
              <button
                type="button"
                aria-label={`remove ${a.symbol}`}
                onClick={() => removeAt(idx)}
                className="rounded-[2px] p-0.5 text-[#8E9B92] hover:text-[#ECEEEB]"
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
          className="w-20 rounded-[4px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-xs text-[#ECEEEB] placeholder:text-[#5D6B62]"
        />
        <select
          value={predicate}
          onChange={(e) => setPredicate(e.target.value)}
          className="rounded-[4px] border border-[#222A25] bg-[#0B0D0C] px-1.5 py-1 font-mono text-xs text-[#ECEEEB]"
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
          className="w-20 rounded-[4px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-xs text-[#ECEEEB] placeholder:text-[#5D6B62]"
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
          className="inline-flex items-center gap-1 rounded-[4px] border border-[#222A25] bg-[#161B18] px-2.5 py-1 font-mono text-xs text-[#ECEEEB] transition-colors hover:border-[#313E36] hover:text-[#9BC7AA]"
        >
          <Plus className="h-3 w-3" />
          {translate(locale, "ui.assumptions.add")}
        </button>
      </div>
    </div>
  );
}
