"use client";

import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { SegmentedPill } from "@/components/controls/SegmentedPill";
import { PhysicsSubnav } from "@/components/physics/PhysicsSubnav";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale, ImaginaryUnit } from "@shared/generated";
import { useMemo, useState } from "react";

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

/** RLC circuits view defaulting to engineering imaginary unit 'j' (Decision 1A) with compound SI pills. */
export function RlcView({ locale }: { locale: ClientLocale }) {
  const [imagUnit, setImagUnit] = useState<ImaginaryUnit>("j");
  const [rVal, setRVal] = useState("100");
  const [rUnit, setRUnit] = useState("\\mathrm{\\Omega}");
  const [lVal, setLVal] = useState("10");
  const [lUnit, setLUnit] = useState("\\mathrm{mH}");
  const [cVal, setCVal] = useState("1");
  const [cUnit, setCUnit] = useState("\\mathrm{\\mu F}");
  const [wVal, setWVal] = useState("10000");

  const builtLatex = useMemo(() => {
    const r = rVal.trim() || "100";
    const l = lVal.trim() || "10";
    const c = cVal.trim() || "1";
    const w = wVal.trim() || "10000";
    return `R = ${r}\\,${rUnit}; L = ${l}\\,${lUnit}; C = ${c}\\,${cUnit}; \\omega = ${w}\\,\\mathrm{rad/s}`;
  }, [rVal, rUnit, lVal, lUnit, cVal, cUnit, wVal]);

  const composerTop = (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
          {translate(locale, "ui.physics.quantities_heading")}
        </span>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-[#5E6E77]">
            {translate(locale, "ui.physics.rlc.imag_toggle_label")}
          </span>
          <SegmentedPill<ImaginaryUnit>
            size="sm"
            ariaLabel={translate(locale, "ui.physics.rlc.imag_toggle_label")}
            value={imagUnit}
            onChange={setImagUnit}
            options={[
              { value: "j", label: "j", testId: "rlc-imag-j" },
              { value: "i", label: "i", testId: "rlc-imag-i" },
            ]}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <PhysicalQuantityInput
          id="rlc-r"
          symbol="R"
          value={rVal}
          unit={rUnit}
          onValueChange={setRVal}
          onUnitChange={setRUnit}
          units={[
            { label: "Ω", latex: "\\mathrm{\\Omega}" },
            { label: "kΩ", latex: "\\mathrm{k\\Omega}" },
          ]}
        />
        <PhysicalQuantityInput
          id="rlc-l"
          symbol="L"
          value={lVal}
          unit={lUnit}
          onValueChange={setLVal}
          onUnitChange={setLUnit}
          units={[
            { label: "mH", latex: "\\mathrm{mH}" },
            { label: "H", latex: "\\mathrm{H}" },
            { label: "μH", latex: "\\mathrm{\\mu H}" },
          ]}
        />
        <PhysicalQuantityInput
          id="rlc-c"
          symbol="C"
          value={cVal}
          unit={cUnit}
          onValueChange={setCVal}
          onUnitChange={setCUnit}
          units={[
            { label: "μF", latex: "\\mathrm{\\mu F}" },
            { label: "nF", latex: "\\mathrm{nF}" },
            { label: "F", latex: "\\mathrm{F}" },
          ]}
        />
        <PhysicalQuantityInput
          id="rlc-omega"
          symbol="ω"
          value={wVal}
          unit="rad/s"
          onValueChange={setWVal}
        />
      </div>
    </div>
  );

  return (
    <div>
      <PhysicsSubnav locale={locale} active="rlc" />
      <SolverShell
        locale={locale}
        initialModule="physics_rlc"
        initialOperation="rlc_impedance_series"
        initialLatex={builtLatex}
        pageHeadingKey="ui.physics.rlc.title"
        pageSubtitleKey="ui.physics.rlc.subtitle"
        composerTop={composerTop}
        operations={OPERATIONS}
        examples={EXAMPLES}
        conventionsOverride={{ imaginary_unit: imagUnit }}
        autoResolveOnConventionChange={false}
      />
    </div>
  );
}
