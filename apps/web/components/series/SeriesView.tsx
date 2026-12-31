"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { SegmentedPill } from "@/components/controls/SegmentedPill";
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

  const composerTop = (
    <div className="space-y-3">
      <SegmentedPill<"series_convergence" | "taylor" | "radius_of_convergence">
        value={mode}
        onChange={(val) => {
          setMode(val);
          if (val === "radius_of_convergence") {
            setLower("0");
            setTerm("\\frac{x^n}{n!}");
          } else if (val === "series_convergence") {
            setLower("1");
            setTerm("\\frac{1}{n^2}");
          }
        }}
        options={[
          { value: "series_convergence", label: translate(locale, "ui.op.series_convergence") },
          { value: "taylor", label: translate(locale, "ui.op.taylor") },
          { value: "radius_of_convergence", label: translate(locale, "ui.op.radius_of_convergence") },
        ]}
      />

      {mode === "taylor" ? (
        <div className="flex flex-wrap items-center gap-2.5">
          <PhysicalQuantityInput
            id="series-func"
            symbol="f"
            value={funcExpr}
            onValueChange={setFuncExpr}
          />
          <PhysicalQuantityInput
            id="series-var"
            symbol={translate(locale, "ui.series.var_label")}
            value={varName}
            onValueChange={setVarName}
          />
          <PhysicalQuantityInput
            id="series-center"
            symbol="x₀"
            value={center}
            onValueChange={setCenter}
          />
          <PhysicalQuantityInput
            id="series-order"
            symbol="N"
            value={order}
            onValueChange={setOrder}
          />
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2.5">
          <PhysicalQuantityInput
            id="series-index"
            symbol={translate(locale, "ui.series.index_label")}
            value={indexVar}
            onValueChange={setIndexVar}
          />
          <PhysicalQuantityInput
            id="series-lower"
            symbol="n₀"
            value={lower}
            onValueChange={setLower}
          />
          <PhysicalQuantityInput
            id="series-term"
            symbol="aₙ"
            value={term}
            onValueChange={setTerm}
          />
        </div>
      )}
    </div>
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="series"
      initialOperation={mode}
      initialLatex={builtLatex}
      pageHeadingKey="ui.page.series.heading"
      pageSubtitleKey="ui.page.series.subtitle"
      composerTop={composerTop}
      operations={[
        { value: "series_convergence", labelKey: "ui.op.series_convergence" },
        { value: "taylor", labelKey: "ui.op.taylor" },
        { value: "maclaurin", labelKey: "ui.op.maclaurin" },
        { value: "radius_of_convergence", labelKey: "ui.op.radius_of_convergence" },
      ]}
      examples={EXAMPLES}
    />
  );
}
