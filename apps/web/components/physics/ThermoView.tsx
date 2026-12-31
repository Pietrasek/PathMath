"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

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

const TEMP_UNITS = [
  { label: "°C", latex: "^\\circ\\mathrm{C}" },
  { label: "K", latex: "\\,\\mathrm{K}" },
  { label: "°F", latex: "^\\circ\\mathrm{F}" },
];

export function ThermoView({ locale }: { locale: ClientLocale }) {
  const [tcVal, setTcVal] = useState("27");
  const [tcUnit, setTcUnit] = useState("^\\circ\\mathrm{C}");
  const [thVal, setThVal] = useState("327");
  const [thUnit, setThUnit] = useState("^\\circ\\mathrm{C}");

  const builtLatex = useMemo(() => {
    const tc = tcVal.trim() || "27";
    const th = thVal.trim() || "327";
    return `T_c = ${tc}${tcUnit}; T_h = ${th}${thUnit}`;
  }, [tcVal, tcUnit, thVal, thUnit]);

  const composerTop = (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
          {translate(locale, "ui.physics.quantities_heading")}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2.5">
        <PhysicalQuantityInput
          id="thermo-tc"
          symbol="T_c"
          value={tcVal}
          unit={tcUnit}
          onValueChange={setTcVal}
          onUnitChange={setTcUnit}
          units={TEMP_UNITS}
        />
        <PhysicalQuantityInput
          id="thermo-th"
          symbol="T_h"
          value={thVal}
          unit={thUnit}
          onValueChange={setThVal}
          onUnitChange={setThUnit}
          units={TEMP_UNITS}
        />
      </div>
      <p className="rounded-[8px] border border-[#F3DFBA] border-l-[3px] border-l-[#D9822B] bg-[#FEF9EF] px-3 py-2 text-xs text-[#8F5312]">
        {translate(locale, "ui.physics.thermo.kelvin_notice")}
      </p>
    </div>
  );

  return (
    <div>
      <PhysicsSubnav locale={locale} active="thermo" />
      <SolverShell
        locale={locale}
        initialModule="physics_thermo"
        initialOperation="thermo_carnot"
        initialLatex={builtLatex}
        pageHeadingKey="ui.physics.thermo.title"
        pageSubtitleKey="ui.physics.thermo.subtitle"
        composerTop={composerTop}
        operations={OPERATIONS}
        examples={EXAMPLES}
      />
    </div>
  );
}
