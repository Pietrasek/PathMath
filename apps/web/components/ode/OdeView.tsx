"use client";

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
  const [useIvp, setUseIvp] = useState(true);
  const [x0, setX0] = useState("0");
  const [y0, setY0] = useState("1");
  const [yp0, setYp0] = useState("0");

  const builtLatex = useMemo(() => {
    const eq = equation.trim() || "y' + y = 0";
    if (!useIvp) return eq;
    const xVal = x0.trim() || "0";
    const yVal = y0.trim() || "1";
    const ypVal = yp0.trim();
    if (ypVal !== "") {
      return `${eq}; y(${xVal}) = ${yVal}, y'(${xVal}) = ${ypVal}`;
    }
    return `${eq}; y(${xVal}) = ${yVal}`;
  }, [equation, useIvp, x0, y0, yp0]);

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-5 sm:px-6">
        <div className="space-y-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex min-w-[240px] flex-1 flex-col gap-1 text-[#8E9B92]">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                {translate(locale, "ui.ode.equation_label")}
              </span>
              <input
                type="text"
                value={equation}
                onChange={(e) => setEquation(e.target.value)}
                className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2.5 py-1.5 font-mono text-[#ECEEEB]"
              />
            </label>

            <label className="flex items-center gap-2 pb-1.5 text-[#B6C2BA]">
              <input
                type="checkbox"
                checked={useIvp}
                onChange={(e) => setUseIvp(e.target.checked)}
                className="accent-[#4E9F6E]"
              />
              <span>{translate(locale, "ui.ode.use_ivp")}</span>
            </label>
          </div>

          {useIvp && (
            <div className="flex flex-wrap items-end gap-3 border-t border-[#1C231F] pt-3">
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.ode.x0_label")}
                </span>
                <input
                  type="text"
                  value={x0}
                  onChange={(e) => setX0(e.target.value)}
                  className="w-20 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.ode.y0_label")}
                </span>
                <input
                  type="text"
                  value={y0}
                  onChange={(e) => setY0(e.target.value)}
                  className="w-24 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.ode.yp0_label")}
                </span>
                <input
                  type="text"
                  value={yp0}
                  onChange={(e) => setYp0(e.target.value)}
                  className="w-28 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            </div>
          )}
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="ode"
        initialOperation={useIvp ? "ode_ivp" : "ode"}
        initialLatex={builtLatex}
        pageHeadingKey="ui.page.ode.heading"
        pageSubtitleKey="ui.page.ode.subtitle"
        operations={[
          { value: "ode", labelKey: "ui.op.ode" },
          { value: "ode_ivp", labelKey: "ui.op.ode_ivp" },
        ]}
        examples={EXAMPLES}
      />
    </div>
  );
}
