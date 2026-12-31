"use client";

import { SegmentedPill } from "@/components/controls/SegmentedPill";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

type IntegralTab = "indefinite" | "definite" | "improper";

const QUICK_BOUNDS = [
  { label: "0", latex: "0" },
  { label: "1", latex: "1" },
  { label: "π", latex: "\\pi" },
  { label: "∞", latex: "\\infty" },
  { label: "−∞", latex: "-\\infty" },
];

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
  const [tab, setTab] = useState<IntegralTab>("definite");
  const [lower, setLower] = useState("0");
  const [upper, setUpper] = useState("1");
  const [variable, setVariable] = useState("x");
  const [integrand, setIntegrand] = useState("2x e^{x^2}");
  const [activeBound, setActiveBound] = useState<"lower" | "upper">("upper");

  const apiOperation = tab === "indefinite" ? "indefinite_integral" : "definite_integral";

  const handleTabChange = (next: IntegralTab) => {
    setTab(next);
    if (next === "improper") {
      setLower("0");
      setUpper("\\infty");
      setIntegrand("e^{-x}");
    } else if (next === "definite" && upper === "\\infty") {
      setLower("0");
      setUpper("1");
      setIntegrand("2x e^{x^2}");
    }
  };

  const builtLatex = useMemo(() => {
    const v = variable.trim() || "x";
    const body = integrand.trim() || "x";
    if (tab !== "indefinite") {
      const a = lower.trim() || "0";
      const b = upper.trim() || "1";
      return `\\int_{${a}}^{${b}} ${body} \\, d${v}`;
    }
    return `\\int ${body} \\, d${v}`;
  }, [tab, lower, upper, variable, integrand]);

  const composerTop = (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SegmentedPill<IntegralTab>
          value={tab}
          onChange={handleTabChange}
          ariaLabel={translate(locale, "ui.page.operation_label")}
          options={[
            { value: "indefinite", label: translate(locale, "ui.op.indefinite_integral") },
            { value: "definite", label: translate(locale, "ui.op.definite_integral") },
            { value: "improper", label: translate(locale, "ui.integrals.improper_tab") },
          ]}
        />

        <div className="flex flex-wrap items-center gap-2 text-xs text-[#5E6E77]">
          <span className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1">
            <span>{translate(locale, "ui.integrals.variable")}</span>
            <input
              type="text"
              value={variable}
              aria-label={translate(locale, "ui.integrals.variable")}
              onChange={(e) => setVariable(e.target.value)}
              className="w-8 rounded-[4px] border border-[#E2E8E5] bg-white px-1 py-0.5 text-center font-mono text-xs text-[#2D3940] focus:border-[#00A84E] focus:outline-none"
            />
          </span>

          {tab !== "indefinite" && (
            <div className="inline-flex flex-wrap items-center gap-1.5 rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1">
              <span>{translate(locale, "ui.integrals.from_label")}</span>
              <input
                type="text"
                value={lower}
                aria-label={translate(locale, "ui.integrals.lower_bound")}
                onFocus={() => setActiveBound("lower")}
                onChange={(e) => setLower(e.target.value)}
                className="w-16 rounded-[4px] border border-[#E2E8E5] bg-white px-1.5 py-0.5 text-center font-mono text-xs text-[#2D3940] focus:border-[#00A84E] focus:outline-none"
              />
              <span>{translate(locale, "ui.integrals.to_label")}</span>
              <input
                type="text"
                value={upper}
                aria-label={translate(locale, "ui.integrals.upper_bound")}
                onFocus={() => setActiveBound("upper")}
                onChange={(e) => setUpper(e.target.value)}
                className="w-16 rounded-[4px] border border-[#E2E8E5] bg-white px-1.5 py-0.5 text-center font-mono text-xs text-[#2D3940] focus:border-[#00A84E] focus:outline-none"
              />
            </div>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="inline-flex min-w-[220px] flex-1 items-stretch overflow-hidden rounded-[10px] border border-[#E2E8E5] bg-white focus-within:border-[#00A84E] focus-within:ring-2 focus-within:ring-[#00A84E]/15">
          <span className="flex shrink-0 items-center border-r border-[#E2E8E5] bg-[#F0F5F2] px-3 font-mono text-xs font-semibold text-[#37444C]">
            f({variable.trim() || "x"})
          </span>
          <input
            type="text"
            value={integrand}
            aria-label={`f(${variable.trim() || "x"})`}
            onChange={(e) => setIntegrand(e.target.value)}
            className="flex-1 bg-white px-3 py-1.5 font-mono text-sm text-[#2D3940] focus:outline-none"
          />
        </div>

        {tab !== "indefinite" && (
          <div className="flex flex-wrap items-center gap-1">
            {QUICK_BOUNDS.map((b) => (
              <button
                key={b.label}
                type="button"
                onClick={() => (activeBound === "lower" ? setLower(b.latex) : setUpper(b.latex))}
                className="rounded-full border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1 font-mono text-[11px] font-medium text-[#5E6E77] transition-colors hover:border-[#00A84E] hover:bg-[#E6F7EE] hover:text-[#007F3B]"
              >
                {b.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="calculus_1d"
      initialOperation={apiOperation}
      initialLatex={builtLatex}
      pageHeadingKey="ui.page.integrals.heading"
      pageSubtitleKey="ui.page.integrals.subtitle"
      composerTop={composerTop}
      operations={[
        { value: "definite_integral", labelKey: "ui.op.definite_integral" },
        { value: "indefinite_integral", labelKey: "ui.op.indefinite_integral" },
      ]}
      examples={EXAMPLES}
    />
  );
}
