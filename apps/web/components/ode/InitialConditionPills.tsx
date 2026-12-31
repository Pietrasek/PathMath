"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { Plus, X } from "lucide-react";

export interface InitialConditionItem {
  id: string;
  order: 0 | 1 | 2;
  at: string;
  value: string;
}

const ORDER_LABEL: Record<0 | 1 | 2, string> = {
  0: "y",
  1: "y'",
  2: "y''",
};

interface InitialConditionPillsProps {
  locale: ClientLocale;
  conditions: InitialConditionItem[];
  onChange: (next: InitialConditionItem[]) => void;
  maxConditions?: number;
}

/** Format ODE initial conditions into canonical semicolon-delimited LaTeX string. */
export function formatInitialConditionsLatex(conditions: InitialConditionItem[]): string {
  return conditions
    .filter((c) => c.at.trim() !== "" && c.value.trim() !== "")
    .map((c) => `${ORDER_LABEL[c.order]}(${c.at.trim()}) = ${c.value.trim()}`)
    .join(", ");
}

/** Natural inline math pills: y( [0] ) = [1] with one-click + Add condition (y', y''). */
export function InitialConditionPills({
  locale,
  conditions,
  onChange,
  maxConditions = 3,
}: InitialConditionPillsProps) {
  const update = (id: string, patch: Partial<Pick<InitialConditionItem, "at" | "value">>) => {
    onChange(conditions.map((c) => (c.id === id ? { ...c, ...patch } : c)));
  };

  const remove = (id: string) => {
    onChange(conditions.filter((c) => c.id !== id));
  };

  const addNext = () => {
    if (conditions.length >= maxConditions) return;
    const usedOrders = new Set(conditions.map((c) => c.order));
    const nextOrder: 0 | 1 | 2 = !usedOrders.has(0) ? 0 : !usedOrders.has(1) ? 1 : 2;
    const defaultAt = conditions[0]?.at ?? "0";
    onChange([
      ...conditions,
      {
        id: `ic-${nextOrder}-${conditions.length + 1}`,
        order: nextOrder,
        at: defaultAt,
        value: "0",
      },
    ]);
  };

  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="ode-ic-pills">
      <span className="mr-0.5 text-[11px] font-medium uppercase tracking-wider text-[#8A99A2]">
        {translate(locale, "ui.ode.conditions_label")}
      </span>

      {conditions.map((cond) => (
        <div
          key={cond.id}
          data-testid={`ic-pill-${cond.order}`}
          className="inline-flex items-center gap-1 rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-2.5 py-1 font-mono text-xs text-[#2D3940] shadow-[0_1px_2px_rgba(55,68,76,0.03)]"
        >
          <span className="font-semibold text-[#007F3B]">{ORDER_LABEL[cond.order]}(</span>
          <input
            type="text"
            value={cond.at}
            aria-label={`${ORDER_LABEL[cond.order]} x0`}
            onChange={(e) => update(cond.id, { at: e.target.value })}
            className="w-8 rounded-[4px] border border-[#CFEAD9] bg-white px-1 py-0.5 text-center font-mono text-xs text-[#2D3940] focus:border-[#00A84E] focus:outline-none"
          />
          <span className="font-semibold text-[#007F3B]">) =</span>
          <input
            type="text"
            value={cond.value}
            aria-label={`${ORDER_LABEL[cond.order]} value`}
            onChange={(e) => update(cond.id, { value: e.target.value })}
            className="w-10 rounded-[4px] border border-[#CFEAD9] bg-white px-1 py-0.5 text-center font-mono text-xs text-[#2D3940] focus:border-[#00A84E] focus:outline-none"
          />
          <button
            type="button"
            aria-label={`${translate(locale, "ui.ode.remove_condition")} ${ORDER_LABEL[cond.order]}`}
            onClick={() => remove(cond.id)}
            className="ml-0.5 rounded-full p-0.5 text-[#5E6E77] transition-colors hover:bg-white hover:text-[#C8433E]"
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      ))}

      {conditions.length < maxConditions && (
        <button
          type="button"
          data-testid="ode-add-ic-btn"
          onClick={addNext}
          className="inline-flex items-center gap-1 rounded-full border border-dashed border-[#C6D3CB] bg-white px-3 py-1.5 text-xs font-medium text-[#5E6E77] transition-colors hover:border-[#00A84E] hover:bg-[#F3FBF6] hover:text-[#007F3B]"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>{translate(locale, "ui.ode.add_condition").replace(/^\+\s*/, "")}</span>
        </button>
      )}
    </div>
  );
}
