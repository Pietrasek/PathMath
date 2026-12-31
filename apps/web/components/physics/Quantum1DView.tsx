"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "Studnia: E₁ (L = 1 nm)",
    latex: "n = 1; L = 1\\,\\mathrm{nm}",
    operation: "qm_well_energy",
    detailLevel: "detailed",
  },
  {
    label: "Studnia: ψ₂(x) i normalizacja",
    latex: "n = 2; L = 1\\,\\mathrm{nm}",
    operation: "qm_well_wavefunction",
    detailLevel: "detailed",
  },
  {
    label: "Studnia: wartości oczekiwane",
    latex: "n = 1; L = 1\\,\\mathrm{nm}",
    operation: "qm_well_expectations",
    detailLevel: "detailed",
  },
  {
    label: "Oscylator QHO: E₀ (energia zerowa)",
    latex: "n = 0",
    operation: "qm_qho_energy",
    detailLevel: "detailed",
  },
  {
    label: "Oscylator QHO: ψ₂(ξ) i H₂",
    latex: "n = 2",
    operation: "qm_qho_wavefunction",
    detailLevel: "detailed",
  },
  {
    label: "Oscylator QHO: Δx·Δp",
    latex: "n = 1",
    operation: "qm_qho_uncertainty",
    detailLevel: "detailed",
  },
];

const OPERATIONS = [
  { value: "qm_well_energy", labelKey: "ui.op.qm_well_energy" },
  { value: "qm_well_wavefunction", labelKey: "ui.op.qm_well_wavefunction" },
  { value: "qm_well_expectations", labelKey: "ui.op.qm_well_expectations" },
  { value: "qm_qho_energy", labelKey: "ui.op.qm_qho_energy" },
  { value: "qm_qho_wavefunction", labelKey: "ui.op.qm_qho_wavefunction" },
  { value: "qm_qho_uncertainty", labelKey: "ui.op.qm_qho_uncertainty" },
];

export function Quantum1DView({ locale }: { locale: ClientLocale }) {
  const [nVal, setNVal] = useState("1");
  const [lVal, setLVal] = useState("1");
  const [lUnit, setLUnit] = useState("\\mathrm{nm}");

  const builtLatex = useMemo(() => {
    const n = nVal.trim() || "1";
    const l = lVal.trim() || "1";
    return `n = ${n}; L = ${l}\\,${lUnit}`;
  }, [nVal, lVal, lUnit]);

  const composerTop = (
    <div className="space-y-2.5">
      <span className="block font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
        {translate(locale, "ui.physics.quantities_heading")}
      </span>
      <div className="flex flex-wrap items-center gap-2.5">
        <PhysicalQuantityInput
          id="qm-n"
          symbol="n"
          value={nVal}
          onValueChange={setNVal}
        />
        <PhysicalQuantityInput
          id="qm-l"
          symbol="L"
          value={lVal}
          unit={lUnit}
          onValueChange={setLVal}
          onUnitChange={setLUnit}
          units={[
            { label: "nm", latex: "\\mathrm{nm}" },
            { label: "pm", latex: "\\mathrm{pm}" },
            { label: "m", latex: "\\mathrm{m}" },
          ]}
        />
      </div>
    </div>
  );

  return (
    <div>
      <PhysicsSubnav locale={locale} active="qm-1d" />
      <SolverShell
        locale={locale}
        initialModule="physics_qm_1d"
        initialOperation="qm_well_energy"
        initialLatex={builtLatex}
        pageHeadingKey="ui.physics.qm1d.title"
        pageSubtitleKey="ui.physics.qm1d.subtitle"
        composerTop={composerTop}
        operations={OPERATIONS}
        examples={EXAMPLES}
      />
    </div>
  );
}
