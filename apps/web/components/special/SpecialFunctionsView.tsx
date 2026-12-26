"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

type SpecialFamily = "gamma" | "beta" | "bessel" | "erf" | "zeta";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Γ(−1/2)",
    latex: "\\Gamma(-\\frac{1}{2})",
    operation: "auto",
  },
  {
    label: "Γ(5)",
    latex: "\\Gamma(5)",
    operation: "auto",
  },
  {
    label: "GAM-001: ∫₀^∞ x³ e^{−ax} dx (a > 0)",
    latex: "\\int_{0}^{\\infty} x^3 e^{-a x}\\,dx",
    operation: "definite_integral",
  },
  {
    label: "B(3/2, 5/2)",
    latex: "B(\\frac{3}{2}, \\frac{5}{2})",
    operation: "auto",
  },
  {
    label: "J_{1/2}(x)",
    latex: "J_{\\frac{1}{2}}(x)",
    operation: "auto",
  },
  {
    label: "d/dx [x J_1(x)]",
    latex: "\\frac{d}{dx}(x J_{1}(x))",
    operation: "derivative",
  },
  {
    label: "∫₀^∞ e^{−x²} dx",
    latex: "\\int_{0}^{\\infty} e^{-x^2}\\,dx",
    operation: "definite_integral",
  },
  {
    label: "ζ(2)",
    latex: "\\zeta(2)",
    operation: "auto",
  },
  {
    label: "ζ(−1)",
    latex: "\\zeta(-1)",
    operation: "auto",
  },
  {
    label: "ζ(1) (pole)",
    latex: "\\zeta(1)",
    operation: "auto",
  },
];

interface SpecialFunctionsViewProps {
  locale: ClientLocale;
}

export function SpecialFunctionsView({ locale }: SpecialFunctionsViewProps) {
  const [family, setFamily] = useState<SpecialFamily>("gamma");
  const [argZ, setArgZ] = useState("-\\frac{1}{2}");
  const [argX, setArgX] = useState("\\frac{3}{2}");
  const [argY, setArgY] = useState("\\frac{5}{2}");
  const [argS, setArgS] = useState("2");
  const [besselKind, setBesselKind] = useState<"J" | "Y" | "I" | "K">("J");
  const [besselOrder, setBesselOrder] = useState("\\frac{1}{2}");
  const [erfVariant, setErfVariant] = useState<"erf" | "erfc">("erf");

  const builtLatex = useMemo(() => {
    if (family === "gamma") {
      return `\\Gamma(${argZ.trim() || "5"})`;
    }
    if (family === "beta") {
      return `B(${argX.trim() || "2"}, ${argY.trim() || "3"})`;
    }
    if (family === "bessel") {
      const nu = besselOrder.trim() || "\\frac{1}{2}";
      const x = argX.trim() || "x";
      return `${besselKind}_{${nu}}(${x})`;
    }
    if (family === "erf") {
      return `\\operatorname{${erfVariant}}(${argX.trim() || "0"})`;
    }
    return `\\zeta(${argS.trim() || "2"})`;
  }, [family, argZ, argX, argY, argS, besselKind, besselOrder, erfVariant]);

  const handleFamilyChange = (next: SpecialFamily) => {
    setFamily(next);
    if (next === "gamma") {
      setArgZ("-\\frac{1}{2}");
    } else if (next === "beta") {
      setArgX("\\frac{3}{2}");
      setArgY("\\frac{5}{2}");
    } else if (next === "bessel") {
      setBesselKind("J");
      setBesselOrder("\\frac{1}{2}");
      setArgX("x");
    } else if (next === "erf") {
      setErfVariant("erf");
      setArgX("0");
    } else if (next === "zeta") {
      setArgS("2");
    }
  };

  const families: Array<{ value: SpecialFamily; labelKey: string }> = [
    { value: "gamma", labelKey: "ui.special.family_gamma" },
    { value: "beta", labelKey: "ui.special.family_beta" },
    { value: "bessel", labelKey: "ui.special.family_bessel" },
    { value: "erf", labelKey: "ui.special.family_erf" },
    { value: "zeta", labelKey: "ui.special.family_zeta" },
  ];

  const operations = [
    { value: "auto", labelKey: "ui.op.auto" },
    { value: "evaluate", labelKey: "ui.op.evaluate" },
    { value: "definite_integral", labelKey: "ui.op.definite_integral" },
    { value: "derivative", labelKey: "ui.op.derivative" },
  ];

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-5 sm:px-6">
        <div className="space-y-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
          <div className="flex flex-wrap gap-1.5">
            {families.map((item) => {
              const active = family === item.value;
              return (
                <button
                  key={item.value}
                  type="button"
                  onClick={() => handleFamilyChange(item.value)}
                  className={`rounded-[3px] border px-2.5 py-1 font-medium transition-colors ${
                    active
                      ? "border-[#4E9F6E] bg-[#16271E] text-[#9BC7AA]"
                      : "border-[#222A25] bg-[#0B0D0C] text-[#8E9B92] hover:border-[#313E36] hover:text-[#ECEEEB]"
                  }`}
                >
                  {translate(locale, item.labelKey)}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-end gap-3">
            {family === "gamma" && (
              <label className="flex min-w-[160px] flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.special.arg_z_label")}
                </span>
                <input
                  type="text"
                  value={argZ}
                  onChange={(e) => setArgZ(e.target.value)}
                  className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            )}

            {family === "beta" && (
              <>
                <label className="flex min-w-[140px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.arg_x_label")}
                  </span>
                  <input
                    type="text"
                    value={argX}
                    onChange={(e) => setArgX(e.target.value)}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  />
                </label>
                <label className="flex min-w-[140px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.arg_y_label")}
                  </span>
                  <input
                    type="text"
                    value={argY}
                    onChange={(e) => setArgY(e.target.value)}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  />
                </label>
              </>
            )}

            {family === "bessel" && (
              <>
                <label className="flex min-w-[110px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.bessel_kind_label")}
                  </span>
                  <select
                    value={besselKind}
                    onChange={(e) => setBesselKind(e.target.value as "J" | "Y" | "I" | "K")}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  >
                    <option value="J">J</option>
                    <option value="Y">Y</option>
                    <option value="I">I</option>
                    <option value="K">K</option>
                  </select>
                </label>
                <label className="flex min-w-[120px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.bessel_order_label")}
                  </span>
                  <input
                    type="text"
                    value={besselOrder}
                    onChange={(e) => setBesselOrder(e.target.value)}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  />
                </label>
                <label className="flex min-w-[120px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.arg_x_label")}
                  </span>
                  <input
                    type="text"
                    value={argX}
                    onChange={(e) => setArgX(e.target.value)}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  />
                </label>
              </>
            )}

            {family === "erf" && (
              <>
                <label className="flex min-w-[110px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.erf_variant_label")}
                  </span>
                  <select
                    value={erfVariant}
                    onChange={(e) => setErfVariant(e.target.value as "erf" | "erfc")}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  >
                    <option value="erf">erf</option>
                    <option value="erfc">erfc</option>
                  </select>
                </label>
                <label className="flex min-w-[140px] flex-col gap-1 text-[#8E9B92]">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                    {translate(locale, "ui.special.arg_x_label")}
                  </span>
                  <input
                    type="text"
                    value={argX}
                    onChange={(e) => setArgX(e.target.value)}
                    className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                  />
                </label>
              </>
            )}

            {family === "zeta" && (
              <label className="flex min-w-[140px] flex-col gap-1 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.special.arg_s_label")}
                </span>
                <input
                  type="text"
                  value={argS}
                  onChange={(e) => setArgS(e.target.value)}
                  className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 font-mono text-[#ECEEEB]"
                />
              </label>
            )}
          </div>
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="special_functions"
        initialOperation="auto"
        initialLatex={builtLatex}
        pageHeadingKey="ui.page.special.heading"
        pageSubtitleKey="ui.page.special.subtitle"
        operations={operations}
        examples={EXAMPLES}
      />
    </div>
  );
}
