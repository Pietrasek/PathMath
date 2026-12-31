"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Kinematyka: v = v₀ + at",
    latex: "v_0 = 5\\,\\mathrm{m/s}; a = 2\\,\\mathrm{m/s^2}; t = 4\\,\\mathrm{s}",
    operation: "mechanics_kinematics:v",
    detailLevel: "detailed",
  },
  {
    label: "Droga: s = v₀t + ½at²",
    latex: "v_0 = 0\\,\\mathrm{m/s}; a = 3\\,\\mathrm{m/s^2}; t = 4\\,\\mathrm{s}",
    operation: "mechanics_kinematics:s",
    detailLevel: "detailed",
  },
  {
    label: "Rzut ukośny: zasięg (45°)",
    latex: "v_0 = 20\\,\\mathrm{m/s}; \\theta = 45^\\circ; g = 10\\,\\mathrm{m/s^2}",
    operation: "mechanics_projectile:range",
    detailLevel: "detailed",
  },
  {
    label: "II zasada Newtona: F = ma",
    latex: "m = 500\\,\\mathrm{g}; a = 4\\,\\mathrm{m/s^2}",
    operation: "mechanics_newton:F",
    detailLevel: "detailed",
  },
  {
    label: "Zachowanie energii: mgh = ½mv²",
    latex: "h = 5\\,\\mathrm{m}; g = 10\\,\\mathrm{m/s^2}",
    operation: "mechanics_energy_conservation:v",
    detailLevel: "detailed",
  },
  {
    label: "Zderzenie niesprężyste",
    latex: "m_1 = 2\\,\\mathrm{kg}; v_1 = 6\\,\\mathrm{m/s}; m_2 = 4\\,\\mathrm{kg}; v_2 = 0\\,\\mathrm{m/s}",
    operation: "mechanics_momentum:inelastic",
    detailLevel: "detailed",
  },
  {
    label: "Wahadło matematyczne (T)",
    latex: "L = 1\\,\\mathrm{m}; g = 9.81\\,\\mathrm{m/s^2}",
    operation: "mechanics_shm:pendulum",
    detailLevel: "detailed",
  },
];

const OPERATIONS = [
  { value: "mechanics_kinematics:v", labelKey: "ui.op.mechanics_kinematics" },
  { value: "mechanics_projectile:range", labelKey: "ui.op.mechanics_projectile" },
  { value: "mechanics_newton:F", labelKey: "ui.op.mechanics_newton" },
  { value: "mechanics_work_energy:W", labelKey: "ui.op.mechanics_work_energy" },
  { value: "mechanics_energy_conservation:v", labelKey: "ui.op.mechanics_energy_conservation" },
  { value: "mechanics_momentum:inelastic", labelKey: "ui.op.mechanics_momentum" },
  { value: "mechanics_shm:period", labelKey: "ui.op.mechanics_shm" },
];

export function MechanicsView({ locale }: { locale: ClientLocale }) {
  const [v0Val, setV0Val] = useState("5");
  const [v0Unit, setV0Unit] = useState("\\mathrm{m/s}");
  const [aVal, setAVal] = useState("2");
  const [tVal, setTVal] = useState("4");

  const builtLatex = useMemo(() => {
    const v0 = v0Val.trim() || "5";
    const a = aVal.trim() || "2";
    const t = tVal.trim() || "4";
    return `v_0 = ${v0}\\,${v0Unit}; a = ${a}\\,\\mathrm{m/s^2}; t = ${t}\\,\\mathrm{s}`;
  }, [v0Val, v0Unit, aVal, tVal]);

  const composerTop = (
    <div className="space-y-2.5">
      <span className="block font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
        {translate(locale, "ui.physics.quantities_heading")}
      </span>
      <div className="flex flex-wrap items-center gap-2.5">
        <PhysicalQuantityInput
          id="mech-v0"
          symbol="v₀"
          value={v0Val}
          unit={v0Unit}
          onValueChange={setV0Val}
          onUnitChange={setV0Unit}
          units={[
            { label: "m/s", latex: "\\mathrm{m/s}" },
            { label: "km/h", latex: "\\mathrm{km/h}" },
          ]}
        />
        <PhysicalQuantityInput
          id="mech-a"
          symbol="a"
          value={aVal}
          unit="m/s²"
          onValueChange={setAVal}
        />
        <PhysicalQuantityInput
          id="mech-t"
          symbol="t"
          value={tVal}
          unit="s"
          onValueChange={setTVal}
        />
      </div>
    </div>
  );

  return (
    <div>
      <PhysicsSubnav locale={locale} active="mechanics" />
      <SolverShell
        locale={locale}
        initialModule="physics_mechanics"
        initialOperation="mechanics_kinematics:v"
        initialLatex={builtLatex}
        pageHeadingKey="ui.physics.mechanics.title"
        pageSubtitleKey="ui.physics.mechanics.subtitle"
        composerTop={composerTop}
        operations={OPERATIONS}
        examples={EXAMPLES}
      />
    </div>
  );
}
