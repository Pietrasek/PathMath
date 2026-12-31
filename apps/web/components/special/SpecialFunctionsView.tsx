"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { SegmentedPill } from "@/components/controls/SegmentedPill";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

type SpecialFamily = "gamma" | "beta" | "bessel" | "erf" | "zeta";

const EXAMPLES: SolverExampleItem[] = [
  { label: "Γ(−1/2)", latex: "\\Gamma(-\\frac{1}{2})", operation: "auto" },
  { label: "Γ(5)", latex: "\\Gamma(5)", operation: "auto" },
  {
    label: "GAM-001: ∫₀^∞ x³ e^{−ax} dx (a > 0)",
    latex: "\\int_{0}^{\\infty} x^3 e^{-a x}\\,dx",
    operation: "definite_integral",
  },
  { label: "B(3/2, 5/2)", latex: "B(\\frac{3}{2}, \\frac{5}{2})", operation: "auto" },
  { label: "J_{1/2}(x)", latex: "J_{\\frac{1}{2}}(x)", operation: "auto" },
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
  { label: "ζ(2)", latex: "\\zeta(2)", operation: "auto" },
  { label: "ζ(−1)", latex: "\\zeta(-1)", operation: "auto" },
  { label: "ζ(1) (pole)", latex: "\\zeta(1)", operation: "auto" },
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
    if (family === "gamma") return `\\Gamma(${argZ.trim() || "5"})`;
    if (family === "beta") return `B(${argX.trim() || "2"}, ${argY.trim() || "3"})`;
    if (family === "bessel") {
      const nu = besselOrder.trim() || "\\frac{1}{2}";
      const x = argX.trim() || "x";
      return `${besselKind}_{${nu}}(${x})`;
    }
    if (family === "erf") return `\\operatorname{${erfVariant}}(${argX.trim() || "0"})`;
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

  const operations = [
    { value: "auto", labelKey: "ui.op.auto" },
    { value: "evaluate", labelKey: "ui.op.evaluate" },
    { value: "definite_integral", labelKey: "ui.op.definite_integral" },
    { value: "derivative", labelKey: "ui.op.derivative" },
  ];

  const composerTop = (
    <div className="space-y-3">
      <SegmentedPill<SpecialFamily>
        value={family}
        onChange={handleFamilyChange}
        options={[
          { value: "gamma", label: translate(locale, "ui.special.family_gamma") },
          { value: "beta", label: translate(locale, "ui.special.family_beta") },
          { value: "bessel", label: translate(locale, "ui.special.family_bessel") },
          { value: "erf", label: translate(locale, "ui.special.family_erf") },
          { value: "zeta", label: translate(locale, "ui.special.family_zeta") },
        ]}
      />

      <div className="flex flex-wrap items-center gap-2.5">
        {family === "gamma" && (
          <PhysicalQuantityInput id="sp-z" symbol="z" value={argZ} onValueChange={setArgZ} />
        )}

        {family === "beta" && (
          <>
            <PhysicalQuantityInput id="sp-x" symbol="x" value={argX} onValueChange={setArgX} />
            <PhysicalQuantityInput id="sp-y" symbol="y" value={argY} onValueChange={setArgY} />
          </>
        )}

        {family === "bessel" && (
          <>
            <SegmentedPill<"J" | "Y" | "I" | "K">
              size="sm"
              value={besselKind}
              onChange={setBesselKind}
              ariaLabel={translate(locale, "ui.special.bessel_kind_label")}
              options={[
                { value: "J", label: "J" },
                { value: "Y", label: "Y" },
                { value: "I", label: "I" },
                { value: "K", label: "K" },
              ]}
            />
            <PhysicalQuantityInput
              id="sp-nu"
              symbol="ν"
              value={besselOrder}
              onValueChange={setBesselOrder}
            />
            <PhysicalQuantityInput id="sp-bx" symbol="x" value={argX} onValueChange={setArgX} />
          </>
        )}

        {family === "erf" && (
          <>
            <SegmentedPill<"erf" | "erfc">
              size="sm"
              value={erfVariant}
              onChange={setErfVariant}
              ariaLabel={translate(locale, "ui.special.erf_variant_label")}
              options={[
                { value: "erf", label: "erf" },
                { value: "erfc", label: "erfc" },
              ]}
            />
            <PhysicalQuantityInput id="sp-ex" symbol="x" value={argX} onValueChange={setArgX} />
          </>
        )}

        {family === "zeta" && (
          <PhysicalQuantityInput id="sp-s" symbol="s" value={argS} onValueChange={setArgS} />
        )}
      </div>
    </div>
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="special_functions"
      initialOperation="auto"
      initialLatex={builtLatex}
      pageHeadingKey="ui.page.special.heading"
      pageSubtitleKey="ui.page.special.subtitle"
      composerTop={composerTop}
      operations={operations}
      examples={EXAMPLES}
    />
  );
}
