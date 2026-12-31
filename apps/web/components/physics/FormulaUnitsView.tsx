"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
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

  const composerTop = (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {modeTabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setMode(tab.id)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                mode === tab.id
                  ? "border-[#B8E6CD] bg-[#E6F7EE] text-[#007F3B]"
                  : "border-[#E2E8E5] bg-[#F7FAF8] text-[#5E6E77] hover:border-[#C6D3CB] hover:text-[#2D3940]"
              }`}
            >
              {translate(locale, tab.labelKey)}
            </button>
          ))}
        </div>
        <Link
          href={`/${locale}/physics/vector-operators`}
          className="text-xs font-medium text-[#007F3B] transition-colors hover:underline"
        >
          {translate(locale, "ui.physics.link_to_vectors")} →
        </Link>
      </div>

      {(mode === "solve_for_with_units" || mode === "solve_for") && (
        <PhysicalQuantityInput
          id="formula-target-var"
          symbol={translate(locale, "ui.physics.target_var_label")}
          value={targetVar}
          onValueChange={setTargetVar}
        />
      )}

      {mode === "convert_unit" && (
        <PhysicalQuantityInput
          id="formula-target-unit"
          symbol={translate(locale, "ui.physics.target_unit_label")}
          value={targetUnit}
          onValueChange={setTargetUnit}
        />
      )}
    </div>
  );

  return (
    <div>
      <PhysicsSubnav locale={locale} active="formula-units" />
      <SolverShell
        locale={locale}
        initialModule="physics_mechanics"
        initialOperation={activeOperation}
        initialLatex={initialLatex}
        pageHeadingKey="ui.page.physics_formula.heading"
        pageSubtitleKey="ui.page.physics_formula.subtitle"
        composerTop={composerTop}
        operations={operations}
        examples={EXAMPLES}
      />
    </div>
  );
}
