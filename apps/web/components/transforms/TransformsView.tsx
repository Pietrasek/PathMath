"use client";

import { SegmentedPill } from "@/components/controls/SegmentedPill";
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
  { label: "F{e^{−2|t|}}", latex: "\\mathcal{F}\\{e^{-2 |t|}\\}", operation: "fourier" },
  { label: "F{e^{−t²}}", latex: "\\mathcal{F}\\{e^{-t^2}\\}", operation: "fourier" },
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
  { label: "Z{aⁿ u(n)}", latex: "\\mathcal{Z}\\{a^n u(n)\\}", operation: "z" },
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

  const composerTop = (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <SegmentedPill<TransformFamily>
          value={family}
          onChange={setFamily}
          options={[
            { value: "fourier", label: translate(locale, "ui.transforms.family_fourier") },
            { value: "laplace", label: translate(locale, "ui.transforms.family_laplace") },
            { value: "laplace_ode", label: translate(locale, "ui.transforms.family_laplace_ode") },
            { value: "z", label: translate(locale, "ui.transforms.family_z") },
          ]}
        />

        {family !== "laplace_ode" && (
          <SegmentedPill<Direction>
            size="sm"
            value={direction}
            onChange={setDirection}
            options={[
              { value: "forward", label: translate(locale, "ui.transforms.dir_forward") },
              { value: "inverse", label: translate(locale, "ui.transforms.dir_inverse") },
            ]}
          />
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <label className="inline-flex items-center gap-2 text-xs text-[#5E6E77]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
            {translate(locale, "ui.transforms.convention_label")}
          </span>
          <select
            aria-label="Header Fourier convention"
            value={fourierConv}
            onChange={(e) => setFourierConv(e.target.value as FourierConvention)}
            className="rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-3 py-1 text-xs font-medium text-[#007F3B] transition-colors hover:border-[#00A84E]"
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
          <label className="inline-flex items-center gap-2 text-xs text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.transforms.z_mode_label")}
            </span>
            <select
              aria-label="Z transform variant"
              value={zConv}
              onChange={(e) => setZConv(e.target.value as ZTransformConvention)}
              className="rounded-full border border-[#E2E8E5] bg-[#F7FAF8] px-3 py-1 text-xs font-medium text-[#2D3940] transition-colors hover:border-[#00A84E]"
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
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="transforms"
      initialOperation={activeOperation}
      initialLatex={initialLatex}
      pageHeadingKey="ui.page.transforms.heading"
      pageSubtitleKey="ui.page.transforms.subtitle"
      composerTop={composerTop}
      operations={operations}
      examples={EXAMPLES}
      conventionsOverride={conventionsOverride}
      onConventionsChange={(next) => {
        if (next.fourier) setFourierConv(next.fourier);
        if (next.z_transform) setZConv(next.z_transform);
      }}
      autoResolveOnConventionChange
    />
  );
}
