"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "∫₀¹ 2x e^(x²) dx [u-sub]",
    latex: "\\int_{0}^{1} 2x e^{x^2} \\, dx",
    operation: "definite_integral",
  },
  {
    label: "∫₀¹ x e^x dx [IBP]",
    latex: "\\int_{0}^{1} x e^{x} \\, dx",
    operation: "definite_integral",
  },
  {
    label: "∫ e^x sin(x) dx [cyclic]",
    latex: "\\int e^{x} \\sin(x) \\, dx",
    operation: "indefinite_integral",
  },
  {
    label: "∫ 1/(x²-1) dx [partial frac]",
    latex: "\\int \\frac{1}{x^2 - 1} \\, dx",
    operation: "indefinite_integral",
  },
  {
    label: "∫ √(1-x²) dx [trig sub]",
    latex: "\\int \\sqrt{1 - x^2} \\, dx",
    operation: "indefinite_integral",
  },
  {
    label: "∫₀^∞ e^(-x) dx [improper]",
    latex: "\\int_{0}^{\\infty} e^{-x} \\, dx",
    operation: "definite_integral",
  },
  {
    label: "∫₀¹ e^(-x²) dx [fallback 3A]",
    latex: "\\int_{0}^{1} e^{-x^2} \\, dx",
    operation: "definite_integral",
  },
];

interface IntegralsViewProps {
  locale: ClientLocale;
}

export function IntegralsView({ locale }: IntegralsViewProps) {
  const [kind, setKind] = useState<"definite_integral" | "indefinite_integral">(
    "definite_integral",
  );
  const [lower, setLower] = useState("0");
  const [upper, setUpper] = useState("1");
  const [variable, setVariable] = useState("x");
  const [integrand, setIntegrand] = useState("2x e^{x^2}");

  const builtLatex = useMemo(() => {
    const v = variable.trim() || "x";
    const body = integrand.trim() || "x";
    if (kind === "definite_integral") {
      const a = lower.trim() || "0";
      const b = upper.trim() || "1";
      return `\\int_{${a}}^{${b}} ${body} \\, d${v}`;
    }
    return `\\int ${body} \\, d${v}`;
  }, [kind, lower, upper, variable, integrand]);

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-5 sm:px-6">
        <div className="flex flex-wrap items-end gap-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
          <div className="flex overflow-hidden rounded-[4px] border border-[#222A25] bg-[#0B0D0C]">
            <button
              type="button"
              onClick={() => setKind("indefinite_integral")}
              className={`px-3 py-1.5 font-medium transition-colors ${
                kind === "indefinite_integral"
                  ? "bg-[#16271E] text-[#9BC7AA]"
                  : "text-[#8E9B92] hover:text-[#ECEEEB]"
              }`}
            >
              {translate(locale, "ui.op.indefinite_integral")}
            </button>
            <button
              type="button"
              onClick={() => setKind("definite_integral")}
              className={`px-3 py-1.5 font-medium transition-colors ${
                kind === "definite_integral"
                  ? "bg-[#16271E] text-[#9BC7AA]"
                  : "text-[#8E9B92] hover:text-[#ECEEEB]"
              }`}
            >
              {translate(locale, "ui.op.definite_integral")}
            </button>
          </div>

          <label className="flex flex-col gap-1 text-[#8E9B92]">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
              {translate(locale, "ui.integrals.variable")}
            </span>
            <input
              type="text"
              value={variable}
              onChange={(e) => setVariable(e.target.value)}
              className="w-16 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
            />
          </label>

          {kind === "definite_integral" && (
            <>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.integrals.lower_bound")}
                </span>
                <input
                  type="text"
                  value={lower}
                  onChange={(e) => setLower(e.target.value)}
                  className="w-24 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.integrals.upper_bound")}
                </span>
                <input
                  type="text"
                  value={upper}
                  onChange={(e) => setUpper(e.target.value)}
                  className="w-24 rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            </>
          )}

          <label className="flex min-w-[180px] flex-1 flex-col gap-1 text-[#8E9B92]">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
              f({variable.trim() || "x"})
            </span>
            <input
              type="text"
              value={integrand}
              onChange={(e) => setIntegrand(e.target.value)}
              className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
            />
          </label>
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="calculus_1d"
        initialOperation={kind}
        initialLatex={builtLatex}
        pageHeadingKey="ui.page.integrals.heading"
        pageSubtitleKey="ui.page.integrals.subtitle"
        operations={[
          { value: "definite_integral", labelKey: "ui.op.definite_integral" },
          { value: "indefinite_integral", labelKey: "ui.op.indefinite_integral" },
        ]}
        examples={EXAMPLES}
      />
    </div>
  );
}
