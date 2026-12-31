"use client";

import {
  formatInitialConditionsLatex,
  InitialConditionPills,
  type InitialConditionItem,
} from "@/components/ode/InitialConditionPills";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "y'' - 3y' + 2y = 0, y(0)=1, y'(0)=0",
    latex: "y'' - 3y' + 2y = 0; y(0) = 1, y'(0) = 0",
    operation: "ode_ivp",
  },
  {
    label: "y'' + 4y = 0 [complex]",
    latex: "y'' + 4y = 0",
    operation: "ode",
  },
  {
    label: "y'' - 2y' + y = e^x [resonance]",
    latex: "y'' - 2y' + y = e^x",
    operation: "ode",
  },
  {
    label: "y' + 2y = e^{-x} [linear 1st]",
    latex: "y' + 2y = e^{-x}",
    operation: "ode",
  },
  {
    label: "dy/dx = xy [separable]",
    latex: "\\frac{dy}{dx} = x y",
    operation: "ode",
  },
  {
    label: "(2xy + 1)dx + (x^2 + 2y)dy = 0 [exact]",
    latex: "(2xy + 1)dx + (x^2 + 2y)dy = 0",
    operation: "ode",
  },
  {
    label: "y' + y = xy^2 [Bernoulli]",
    latex: "y' + y = x y^2",
    operation: "ode",
  },
];

interface OdeViewProps {
  locale: ClientLocale;
}

export function OdeView({ locale }: OdeViewProps) {
  const [equation, setEquation] = useState("y'' - 3y' + 2y = 0");
  const [conditions, setConditions] = useState<InitialConditionItem[]>([
    { id: "ic-0-1", order: 0, at: "0", value: "1" },
    { id: "ic-1-2", order: 1, at: "0", value: "0" },
  ]);

  const icLatex = useMemo(() => formatInitialConditionsLatex(conditions), [conditions]);
  const hasIvp = icLatex.length > 0;

  const builtLatex = useMemo(() => {
    const eq = equation.trim() || "y' + y = 0";
    if (!icLatex) return eq;
    return `${eq}; ${icLatex}`;
  }, [equation, icLatex]);

  const composerTop = (
    <div className="space-y-3">
      <label className="flex flex-col gap-1.5 text-xs text-[#5E6E77]">
        <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
          {translate(locale, "ui.ode.equation_label")}
        </span>
        <input
          type="text"
          value={equation}
          onChange={(e) => setEquation(e.target.value)}
          className="rounded-[10px] border border-[#E2E8E5] bg-[#F7FAF8] px-3.5 py-2 font-mono text-sm text-[#2D3940] transition-colors focus:border-[#00A84E] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#00A84E]/15"
        />
      </label>

      <InitialConditionPills
        locale={locale}
        conditions={conditions}
        onChange={setConditions}
      />
    </div>
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="ode"
      initialOperation={hasIvp ? "ode_ivp" : "ode"}
      initialLatex={builtLatex}
      pageHeadingKey="ui.page.ode.heading"
      pageSubtitleKey="ui.page.ode.subtitle"
      composerTop={composerTop}
      operations={[
        { value: "ode", labelKey: "ui.op.ode" },
        { value: "ode_ivp", labelKey: "ui.op.ode_ivp" },
      ]}
      examples={EXAMPLES}
    />
  );
}
