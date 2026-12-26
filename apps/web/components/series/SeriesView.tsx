"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Σ 1/n² [p-series]",
    latex: "\\sum_{n=1}^{\\infty} \\frac{1}{n^2}",
    operation: "series_convergence",
  },
  {
    label: "Σ (1/2)ⁿ [geometric]",
    latex: "\\sum_{n=0}^{\\infty} \\left(\\frac{1}{2}\\right)^n",
    operation: "series_convergence",
  },
  {
    label: "Σ (-1)ⁿ/n [Leibniz]",
    latex: "\\sum_{n=1}^{\\infty} \\frac{(-1)^n}{n}",
    operation: "series_convergence",
  },
  {
    label: "Σ n!/2ⁿ [d'Alembert]",
    latex: "\\sum_{n=1}^{\\infty} \\frac{n!}{2^n}",
    operation: "series_convergence",
  },
  {
    label: "Taylor eˣ at 0, N=4",
    latex: "\\operatorname{taylor}(e^x, x, 0, 4)",
    operation: "taylor",
  },
  {
    label: "Maclaurin sin(x), N=5",
    latex: "\\operatorname{maclaurin}(\\sin(x), x, 5)",
    operation: "maclaurin",
  },
  {
    label: "Radius Σ xⁿ/n!",
    latex: "\\sum_{n=0}^{\\infty} \\frac{x^n}{n!}",
    operation: "radius_of_convergence",
  },
];

interface SeriesViewProps {
  locale: ClientLocale;
}

export function SeriesView({ locale }: SeriesViewProps) {
  const [mode, setMode] = useState<"series_convergence" | "taylor" | "radius_of_convergence">(
    "taylor",
  );
  const [indexVar, setIndexVar] = useState("n");
  const [lower, setLower] = useState("1");
  const [term, setTerm] = useState("\\frac{1}{n^2}");
  const [funcExpr, setFuncExpr] = useState("\\sin(x)");
  const [varName, setVarName] = useState("x");
  const [center, setCenter] = useState("0");
  const [order, setOrder] = useState("5");

  const builtLatex = useMemo(() => {
    if (mode === "taylor") {
      const f = funcExpr.trim() || "e^x";
      const v = varName.trim() || "x";
      const x0 = center.trim() || "0";
      const n = Math.max(0, Math.min(12, Number.parseInt(order, 10) || 4));
      return `\\operatorname{taylor}(${f}, ${v}, ${x0}, ${n})`;
    }
    const idx = indexVar.trim() || "n";
    const lo = lower.trim() || "1";
    const a = term.trim() || "\\frac{1}{n^2}";
    return `\\sum_{${idx}=${lo}}^{\\infty} ${a}`;
  }, [mode, indexVar, lower, term, funcExpr, varName, center, order]);

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-5 sm:px-6">
        <div className="space-y-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
          <div className="flex w-fit flex-wrap overflow-hidden rounded-[4px] border border-[#222A25] bg-[#0B0D0C]">
            {(
              [
                ["series_convergence", "ui.op.series_convergence"],
                ["taylor", "ui.op.taylor"],
                ["radius_of_convergence", "ui.op.radius_of_convergence"],
              ] as const
            ).map(([val, key]) => (
              <button
                key={val}
                type="button"
                onClick={() => {
                  setMode(val);
                  if (val === "radius_of_convergence") {
                    setLower("0");
                    setTerm("\\frac{x^n}{n!}");
                  } else if (val === "series_convergence") {
                    setLower("1");
                    setTerm("\\frac{1}{n^2}");
                  }
                }}
                className={`px-3 py-1.5 font-medium transition-colors ${
                  mode === val
                    ? "bg-[#16271E] text-[#9BC7AA]"
                    : "text-[#8E9B92] hover:text-[#ECEEEB]"
                }`}
              >
                {translate(locale, key)}
              </button>
            ))}
          </div>

          {mode === "taylor" ? (
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.func_label")}
                </span>
                <input
                  type="text"
                  value={funcExpr}
                  onChange={(e) => setFuncExpr(e.target.value)}
                  className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.var_label")}
                </span>
                <input
                  type="text"
                  value={varName}
                  onChange={(e) => setVarName(e.target.value)}
                  className="w-16 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.center_label")}
                </span>
                <input
                  type="text"
                  value={center}
                  onChange={(e) => setCenter(e.target.value)}
                  className="w-20 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.order_label")}
                </span>
                <input
                  type="number"
                  min={0}
                  max={12}
                  value={order}
                  onChange={(e) => setOrder(e.target.value)}
                  className="w-20 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            </div>
          ) : (
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.index_label")}
                </span>
                <input
                  type="text"
                  value={indexVar}
                  onChange={(e) => setIndexVar(e.target.value)}
                  className="w-16 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.lower_label")}
                </span>
                <input
                  type="text"
                  value={lower}
                  onChange={(e) => setLower(e.target.value)}
                  className="w-20 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.series.term_label")}
                </span>
                <input
                  type="text"
                  value={term}
                  onChange={(e) => setTerm(e.target.value)}
                  className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            </div>
          )}
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="series"
        initialOperation={mode}
        initialLatex={builtLatex}
        pageHeadingKey="ui.page.series.heading"
        pageSubtitleKey="ui.page.series.subtitle"
        operations={[
          { value: "series_convergence", labelKey: "ui.op.series_convergence" },
          { value: "taylor", labelKey: "ui.op.taylor" },
          { value: "maclaurin", labelKey: "ui.op.maclaurin" },
          { value: "radius_of_convergence", labelKey: "ui.op.radius_of_convergence" },
        ]}
        examples={EXAMPLES}
      />
    </div>
  );
}
