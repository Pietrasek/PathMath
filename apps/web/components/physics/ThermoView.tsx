"use client";

import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Cykl Carnota (27 °C → 327 °C)",
    latex: "T_c = 27^\\circ\\mathrm{C}; T_h = 327^\\circ\\mathrm{C}",
    operation: "thermo_carnot",
    detailLevel: "detailed",
  },
  {
    label: "Gaz doskonały (20 °C, 10 L)",
    latex: "n = 1\\,\\mathrm{mol}; T = 20^\\circ\\mathrm{C}; V = 10\\,\\mathrm{L}",
    operation: "thermo_ideal_gas:p",
    detailLevel: "detailed",
  },
  {
    label: "Praca izotermiczna (27 °C)",
    latex: "n = 2\\,\\mathrm{mol}; T = 27^\\circ\\mathrm{C}; V_1 = 2\\,\\mathrm{L}; V_2 = 4\\,\\mathrm{L}",
    operation: "thermo_isothermal",
    detailLevel: "detailed",
  },
  {
    label: "Praca izobaryczna",
    latex: "p = 100\\,\\mathrm{kPa}; V_1 = 1\\,\\mathrm{m^3}; V_2 = 3\\,\\mathrm{m^3}",
    operation: "thermo_isobaric",
    detailLevel: "detailed",
  },
  {
    label: "I zasada: ΔU = Q - W",
    latex: "Q = 5\\,\\mathrm{kJ}; W = 2000\\,\\mathrm{J}",
    operation: "thermo_first_law",
    detailLevel: "detailed",
  },
  {
    label: "Entropia: ΔS = Q / T",
    latex: "Q = 600\\,\\mathrm{J}; T = 27^\\circ\\mathrm{C}",
    operation: "thermo_entropy",
    detailLevel: "detailed",
  },
];

const OPERATIONS = [
  { value: "thermo_ideal_gas:p", labelKey: "ui.op.thermo_ideal_gas" },
  { value: "thermo_isothermal", labelKey: "ui.op.thermo_isothermal" },
  { value: "thermo_isobaric", labelKey: "ui.op.thermo_isobaric" },
  { value: "thermo_isochoric", labelKey: "ui.op.thermo_isochoric" },
  { value: "thermo_adiabatic:p_2", labelKey: "ui.op.thermo_adiabatic" },
  { value: "thermo_first_law", labelKey: "ui.op.thermo_first_law" },
  { value: "thermo_entropy", labelKey: "ui.op.thermo_entropy" },
  { value: "thermo_carnot", labelKey: "ui.op.thermo_carnot" },
];

export function ThermoView({ locale }: { locale: ClientLocale }) {
  return (
    <div className="space-y-2">
      <PhysicsSubnav locale={locale} active="thermo" />
      <div className="mx-auto max-w-5xl px-4 sm:px-6">
        <p className="rounded-[4px] border border-[#3D3118] border-l-2 border-l-[#D4A359] bg-[#1C1810] px-3.5 py-2 text-xs text-[#D4A359]">
          {translate(locale, "ui.physics.thermo.kelvin_notice")}
        </p>
      </div>
      <SolverShell
        locale={locale}
        initialModule="physics_thermo"
        initialOperation="thermo_carnot"
        initialLatex={EXAMPLES[0].latex}
        pageHeadingKey="ui.physics.thermo.title"
        pageSubtitleKey="ui.physics.thermo.subtitle"
        operations={OPERATIONS}
        examples={EXAMPLES}
      />
    </div>
  );
}
