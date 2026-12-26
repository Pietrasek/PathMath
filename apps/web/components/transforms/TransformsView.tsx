"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type {
  ClientLocale,
  ConventionProfile,
  FourierConvention,
  ZTransformConvention,
} from "@shared/generated";
import { useMemo, useState } from "react";

type TransformFamily = "fourier" | "laplace" | "laplace_ode" | "z";
type Direction = "forward" | "inverse";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "F{e^{−2|t|}}",
    latex: "\\mathcal{F}\\{e^{-2 |t|}\\}",
    operation: "fourier",
  },
  {
    label: "F{e^{−t²}}",
    latex: "\\mathcal{F}\\{e^{-t^2}\\}",
    operation: "fourier",
  },
  {
    label: "F{rect(t)}",
    latex: "\\mathcal{F}\\{\\operatorname{rect}(t)\\}",
    operation: "fourier",
  },
  {
    label: "F⁻¹{4/(4 + ω²)}",
    latex: "\\mathcal{F}^{-1}\\left\\{\\frac{4}{4 + \\omega^2}\\right\\}",
    operation: "inv_fourier",
  },
  {
    label: "L{e^{−2t} sin(3t)}",
    latex: "\\mathcal{L}\\{e^{-2 t} \\sin(3 t)\\}",
    operation: "laplace",
  },
  {
    label: "L⁻¹{(2s+3)/((s+1)(s+2))}",
    latex: "\\mathcal{L}^{-1}\\left\\{\\frac{2s + 3}{(s + 1)(s + 2)}\\right\\}",
    operation: "inv_laplace",
  },
  {
    label: "L⁻¹{1/(s²+2s+5)}",
    latex: "\\mathcal{L}^{-1}\\left\\{\\frac{1}{s^2 + 2s + 5}\\right\\}",
    operation: "inv_laplace",
  },
  {
    label: "ODE: y''+3y'+2y=0",
    latex: "y'' + 3y' + 2y = 0; y(0) = 1; y'(0) = 0",
    operation: "laplace_ode",
  },
  {
    label: "Z{aⁿ u(n)}",
    latex: "\\mathcal{Z}\\{a^n u(n)\\}",
    operation: "z",
  },
  {
    label: "Z⁻¹{z/((z−1)(z−0.5))}",
    latex: "\\mathcal{Z}^{-1}\\left\\{\\frac{z}{(z - 1)(z - 0.5)}\\right\\}",
    operation: "inv_z",
  },
];

interface TransformsViewProps {
  locale: ClientLocale;
}

export function TransformsView({ locale }: TransformsViewProps) {
  const [family, setFamily] = useState<TransformFamily>("fourier");
  const [direction, setDirection] = useState<Direction>("forward");
  const [fourierConv, setFourierConv] = useState<FourierConvention>("physics_angular");
  const [zConv, setZConv] = useState<ZTransformConvention>("unilateral");

  const activeOperation = useMemo(() => {
    if (family === "laplace_ode") return "laplace_ode";
    if (family === "fourier") return direction === "forward" ? "fourier" : "inv_fourier";
    if (family === "laplace") return direction === "forward" ? "laplace" : "inv_laplace";
    return direction === "forward" ? "z" : "inv_z";
  }, [family, direction]);

  const initialLatex = useMemo(() => {
    if (family === "fourier") {
      return direction === "forward"
        ? "\\mathcal{F}\\{e^{-2 |t|}\\}"
        : fourierConv === "engineering_freq"
          ? "\\mathcal{F}^{-1}\\left\\{\\frac{4}{4 + 4\\pi^2 f^2}\\right\\}"
          : "\\mathcal{F}^{-1}\\left\\{\\frac{4}{4 + \\omega^2}\\right\\}";
    }
    if (family === "laplace") {
      return direction === "forward"
        ? "\\mathcal{L}\\{e^{-2 t} \\sin(3 t)\\}"
        : "\\mathcal{L}^{-1}\\left\\{\\frac{2s + 3}{(s + 1)(s + 2)}\\right\\}";
    }
    if (family === "laplace_ode") {
      return "y'' + 3y' + 2y = 0; y(0) = 1; y'(0) = 0";
    }
    return direction === "forward"
      ? "\\mathcal{Z}\\{a^n u(n)\\}"
      : "\\mathcal{Z}^{-1}\\left\\{\\frac{z}{(z - 1)(z - 0.5)}\\right\\}";
  }, [family, direction, fourierConv]);

  const conventionsOverride = useMemo<Partial<ConventionProfile>>(
    () => ({ fourier: fourierConv, z_transform: zConv }),
    [fourierConv, zConv],
  );

  const operations = [
    { value: "fourier", labelKey: "ui.op.fourier" },
    { value: "inv_fourier", labelKey: "ui.op.inv_fourier" },
    { value: "laplace", labelKey: "ui.op.laplace" },
    { value: "inv_laplace", labelKey: "ui.op.inv_laplace" },
    { value: "laplace_ode", labelKey: "ui.op.laplace_ode" },
    { value: "z", labelKey: "ui.op.z" },
    { value: "inv_z", labelKey: "ui.op.inv_z" },
  ];

  const families: Array<{ value: TransformFamily; labelKey: string }> = [
    { value: "fourier", labelKey: "ui.transforms.family_fourier" },
    { value: "laplace", labelKey: "ui.transforms.family_laplace" },
    { value: "laplace_ode", labelKey: "ui.transforms.family_laplace_ode" },
    { value: "z", labelKey: "ui.transforms.family_z" },
  ];

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-5 sm:px-6">
        <div className="space-y-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {families.map((item) => {
                const active = family === item.value;
                return (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => setFamily(item.value)}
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

            {family !== "laplace_ode" && (
              <div className="inline-flex rounded-[4px] border border-[#222A25] bg-[#0B0D0C] p-0.5 font-mono text-[11px]">
                <button
                  type="button"
                  onClick={() => setDirection("forward")}
                  className={`rounded-[3px] px-2.5 py-1 transition-colors ${
                    direction === "forward"
                      ? "bg-[#16271E] text-[#9BC7AA]"
                      : "text-[#5D6B62] hover:text-[#ECEEEB]"
                  }`}
                >
                  {translate(locale, "ui.transforms.dir_forward")}
                </button>
                <button
                  type="button"
                  onClick={() => setDirection("inverse")}
                  className={`rounded-[3px] px-2.5 py-1 transition-colors ${
                    direction === "inverse"
                      ? "bg-[#16271E] text-[#9BC7AA]"
                      : "text-[#5D6B62] hover:text-[#ECEEEB]"
                  }`}
                >
                  {translate(locale, "ui.transforms.dir_inverse")}
                </button>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 border-t border-[#1C231F] pt-3">
            <label className="flex items-center gap-2 text-[#8E9B92]">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                {translate(locale, "ui.transforms.convention_label")}
              </span>
              <select
                aria-label="Header Fourier convention"
                value={fourierConv}
                onChange={(e) => setFourierConv(e.target.value as FourierConvention)}
                className="rounded-[3px] border border-[#2A4A37] bg-[#16271E] px-2.5 py-1 text-xs text-[#9BC7AA]"
              >
                <option value="physics_angular">
                  {translate(locale, "conventions.fourier.physics_angular")}
                </option>
                <option value="math_unitary">
                  {translate(locale, "conventions.fourier.math_unitary")}
                </option>
                <option value="engineering_freq">
                  {translate(locale, "conventions.fourier.engineering_freq")}
                </option>
              </select>
            </label>

            {family === "z" && (
              <label className="flex items-center gap-2 text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.transforms.z_mode_label")}
                </span>
                <select
                  aria-label="Z transform variant"
                  value={zConv}
                  onChange={(e) => setZConv(e.target.value as ZTransformConvention)}
                  className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2.5 py-1 text-xs text-[#ECEEEB]"
                >
                  <option value="unilateral">
                    {translate(locale, "conventions.z_transform.unilateral")}
                  </option>
                  <option value="bilateral">
                    {translate(locale, "conventions.z_transform.bilateral")}
                  </option>
                </select>
              </label>
            )}
          </div>
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="transforms"
        initialOperation={activeOperation}
        initialLatex={initialLatex}
        pageHeadingKey="ui.page.transforms.heading"
        pageSubtitleKey="ui.page.transforms.subtitle"
        operations={operations}
        examples={EXAMPLES}
        conventionsOverride={conventionsOverride}
        onConventionsChange={(next) => {
          if (next.fourier) setFourierConv(next.fourier);
          if (next.z_transform) setZConv(next.z_transform);
        }}
        autoResolveOnConventionChange
      />
    </div>
  );
}
