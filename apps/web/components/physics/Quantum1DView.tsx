"use client";

import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import type { ClientLocale } from "@shared/generated";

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
  return (
    <div className="space-y-2">
      <PhysicsSubnav locale={locale} active="qm-1d" />
      <SolverShell
        locale={locale}
        initialModule="physics_qm_1d"
        initialOperation="qm_well_energy"
        initialLatex={EXAMPLES[0].latex}
        pageHeadingKey="ui.physics.qm1d.title"
        pageSubtitleKey="ui.physics.qm1d.subtitle"
        operations={OPERATIONS}
        examples={EXAMPLES}
      />
    </div>
  );
}
