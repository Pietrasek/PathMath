"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";
import { useMemo, useState } from "react";

type FormulaMode =
  | "solve_for_with_units"
  | "solve_for"
  | "convert_unit"
  | "evaluate_with_units"
  | "dimensional_check";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "PHY-001: Eₖ = ½mv² (v)",
    latex: "E_k = \\frac{1}{2} m v^2; E_k = 2\\,\\mathrm{kJ}; m = 500\\,\\mathrm{g}",
    operation: "solve_for_with_units:v",
    detailLevel: "detailed",
  },
  {
    label: "DIM-001: m/s + m (błąd)",
    latex: "10\\,\\mathrm{m/s} + 2\\,\\mathrm{m/s^2} \\cdot (3\\,\\mathrm{s})^2",
    operation: "evaluate_with_units",
    detailLevel: "standard",
  },
  {
    label: "100 km/h → m/s",
    latex: "100\\,\\mathrm{km/h} \\to \\mathrm{m/s}",
    operation: "convert_unit",
    detailLevel: "detailed",
  },
  {
    label: "20 °C → K",
    latex: "20^\\circ\\mathrm{C} \\to \\mathrm{K}",
    operation: "convert_unit",
    detailLevel: "detailed",
  },
  {
    label: "20 °C · 2 (błąd)",
    latex: "20^\\circ\\mathrm{C} \\cdot 2",
    operation: "evaluate_with_units",
    detailLevel: "standard",
  },
  {
    label: "T = 2π√(L/g) (wyznacz L)",
    latex: "T = 2\\pi \\sqrt{\\frac{L}{g}}",
    operation: "solve_for:L",
    detailLevel: "detailed",
  },
  {
    label: "F = m a (wymiary)",
    latex: "F = m a",
    operation: "dimensional_check",
    detailLevel: "detailed",
  },
];

interface FormulaUnitsViewProps {
  locale: ClientLocale;
}

export function FormulaUnitsView({ locale }: FormulaUnitsViewProps) {
  const [mode, setMode] = useState<FormulaMode>("solve_for_with_units");
  const [targetVar, setTargetVar] = useState("v");
  const [targetUnit, setTargetUnit] = useState("m/s");

  const activeOperation = useMemo(() => {
    if (mode === "solve_for_with_units") return `solve_for_with_units:${targetVar.trim() || "v"}`;
    if (mode === "solve_for") return `solve_for:${targetVar.trim() || "v"}`;
    if (mode === "convert_unit") return "convert_unit";
    return mode;
  }, [mode, targetVar]);

  const initialLatex = useMemo(() => {
    if (mode === "solve_for_with_units") {
      return "E_k = \\frac{1}{2} m v^2; E_k = 2\\,\\mathrm{kJ}; m = 500\\,\\mathrm{g}";
    }
    if (mode === "solve_for") {
      return "T = 2\\pi \\sqrt{\\frac{L}{g}}";
    }
    if (mode === "convert_unit") {
      return `100\\,\\mathrm{km/h} \\to \\mathrm{${targetUnit.trim() || "m/s"}}`;
    }
    if (mode === "dimensional_check") {
      return "F = m a";
    }
    return "10\\,\\mathrm{m/s} + 2\\,\\mathrm{m/s^2} \\cdot (3\\,\\mathrm{s})^2";
  }, [mode, targetUnit]);

  const operations = [
    { value: "solve_for_with_units:v", labelKey: "ui.op.solve_for_with_units" },
    { value: "solve_for:L", labelKey: "ui.op.solve_for" },
    { value: "convert_unit", labelKey: "ui.op.convert_unit" },
    { value: "evaluate_with_units", labelKey: "ui.op.evaluate_with_units" },
    { value: "dimensional_check", labelKey: "ui.op.dimensional_check" },
  ];

  const modeTabs: Array<{ id: FormulaMode; labelKey: string }> = [
    { id: "solve_for_with_units", labelKey: "ui.op.solve_for_with_units" },
    { id: "solve_for", labelKey: "ui.op.solve_for" },
    { id: "convert_unit", labelKey: "ui.op.convert_unit" },
    { id: "evaluate_with_units", labelKey: "ui.op.evaluate_with_units" },
    { id: "dimensional_check", labelKey: "ui.op.dimensional_check" },
  ];

  return (
    <div className="space-y-4">
      <div className="mx-auto max-w-5xl space-y-3 px-4 pt-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {modeTabs.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setMode(tab.id)}
                className={`rounded-[3px] border px-3 py-1.5 text-xs font-medium transition-colors ${
                  mode === tab.id
                    ? "border-[#4E9F6E] bg-[#16271E] text-[#9BC7AA]"
                    : "border-[#222A25] bg-[#111513] text-[#8E9B92] hover:border-[#313E36] hover:text-[#ECEEEB]"
                }`}
              >
                {translate(locale, tab.labelKey)}
              </button>
            ))}
          </div>
          <Link
            href={`/${locale}/physics/vector-operators`}
            className="font-mono text-xs text-[#9BC7AA] transition-colors hover:text-[#ECEEEB]"
          >
            {translate(locale, "ui.physics.link_to_vectors")} →
          </Link>
        </div>

        {(mode === "solve_for_with_units" || mode === "solve_for") && (
          <label className="inline-flex items-center gap-2 rounded-[4px] border border-[#222A25] bg-[#111513] px-3 py-1.5 text-xs text-[#8E9B92]">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
              {translate(locale, "ui.physics.target_var_label")}
            </span>
            <input
              type="text"
              value={targetVar}
              onChange={(e) => setTargetVar(e.target.value)}
              className="w-20 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-0.5 font-mono text-xs text-[#ECEEEB]"
            />
          </label>
        )}

        {mode === "convert_unit" && (
          <label className="inline-flex items-center gap-2 rounded-[4px] border border-[#222A25] bg-[#111513] px-3 py-1.5 text-xs text-[#8E9B92]">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
              {translate(locale, "ui.physics.target_unit_label")}
            </span>
            <input
              type="text"
              value={targetUnit}
              onChange={(e) => setTargetUnit(e.target.value)}
              className="w-24 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-0.5 font-mono text-xs text-[#ECEEEB]"
            />
          </label>
        )}
      </div>

      <SolverShell
        locale={locale}
        initialModule="physics_mechanics"
        initialOperation={activeOperation}
        initialLatex={initialLatex}
        pageHeadingKey="ui.page.physics_formula.heading"
        pageSubtitleKey="ui.page.physics_formula.subtitle"
        operations={operations}
        examples={EXAMPLES}
      />
    </div>
  );
}
