"use client";

import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale, ImaginaryUnit } from "@shared/generated";
import { useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Impedancja szeregowa Z(jω)",
    latex: "R = 100\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}; \\omega = 10000\\,\\mathrm{rad/s}",
    operation: "rlc_impedance_series",
    detailLevel: "detailed",
  },
  {
    label: "Impedancja równoległa Z(jω)",
    latex: "R = 100\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}; \\omega = 10000\\,\\mathrm{rad/s}",
    operation: "rlc_impedance_parallel",
    detailLevel: "detailed",
  },
  {
    label: "Rezonans ω₀, f₀ i dobroć Q",
    latex: "R = 10\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}",
    operation: "rlc_resonance",
    detailLevel: "detailed",
  },
  {
    label: "Transmitancja filtru LP + Bode",
    latex: "R = 100\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}",
    operation: "rlc_transfer_function:lowpass",
    detailLevel: "detailed",
  },
  {
    label: "Odpowiedź skokowa (Laplace)",
    latex: "R = 2\\,\\mathrm{\\Omega}; L = 1\\,\\mathrm{H}; C = 0.5\\,\\mathrm{F}; V_0 = 10\\,\\mathrm{V}",
    operation: "rlc_transient_laplace:step",
    detailLevel: "detailed",
  },
];

const OPERATIONS = [
  { value: "rlc_impedance_series", labelKey: "ui.op.rlc_impedance_series" },
  { value: "rlc_impedance_parallel", labelKey: "ui.op.rlc_impedance_parallel" },
  { value: "rlc_resonance", labelKey: "ui.op.rlc_resonance" },
  { value: "rlc_transfer_function:lowpass", labelKey: "ui.op.rlc_transfer_function" },
  { value: "rlc_transient_laplace:step", labelKey: "ui.op.rlc_transient_laplace" },
];

/** RLC circuits view defaulting to engineering imaginary unit 'j' (Decision 1A). */
export function RlcView({ locale }: { locale: ClientLocale }) {
  const [imagUnit, setImagUnit] = useState<ImaginaryUnit>("j");

  return (
    <div className="space-y-2">
      <PhysicsSubnav locale={locale} active="rlc" />
      <div className="mx-auto flex max-w-5xl items-center gap-3 px-4">
        <span className="text-xs font-medium text-slate-600">
          {translate(locale, "ui.physics.rlc.imag_toggle_label")}:
        </span>
        <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 text-xs font-semibold">
          {(["j", "i"] as ImaginaryUnit[]).map((unit) => (
            <button
              key={unit}
              type="button"
              onClick={() => setImagUnit(unit)}
              className={`rounded-md px-3 py-1 transition ${
                imagUnit === unit
                  ? "bg-teal-600 text-white"
                  : "text-slate-700 hover:bg-slate-100"
              }`}
              data-testid={`rlc-imag-${unit}`}
            >
              {unit}
            </button>
          ))}
        </div>
      </div>
      <SolverShell
        key={`rlc-${imagUnit}`}
        locale={locale}
        initialModule="physics_rlc"
        initialOperation="rlc_impedance_series"
        initialLatex={EXAMPLES[0].latex}
        pageHeadingKey="ui.physics.rlc.title"
        pageSubtitleKey="ui.physics.rlc.subtitle"
        operations={OPERATIONS}
        examples={EXAMPLES}
        conventionsOverride={{ imaginary_unit: imagUnit }}
        autoResolveOnConventionChange={false}
      />
    </div>
  );
}
