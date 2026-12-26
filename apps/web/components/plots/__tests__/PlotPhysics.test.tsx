import {
  buildPlotlyBodeRlcFigure,
  buildPlotlyWavefunction1dFigure,
} from "@/components/plots/plotly-physics-adapter";
import type { PlotSpec } from "@shared/generated";
import { describe, expect, it } from "vitest";

describe("plotly-physics-adapter", () => {
  it("builds dual log-frequency Bode subplots with resonance marker", () => {
    const plot: PlotSpec = {
      plot_id: "bode_rlc",
      type: "bode_rlc",
      title_key: "plots.bode_rlc.title",
      title_params: { topology: "lowpass", f0: "1592", q: "1" },
      axes: { x_label: "f [Hz]", x_scale: "log", mag_label: "|H(jω)| [dB]", phase_label: "∠H(jω) [°]", f0: 1591.55 },
      series: [
        { name_key: "plots.bode_rlc.magnitude", panel: "magnitude", x: [100, 1591.55, 10000], y: [0, 0, -32] },
        { name_key: "plots.bode_rlc.phase", panel: "phase", x: [100, 1591.55, 10000], y: [-5, -90, -175] },
      ],
      annotations: [],
    };
    const fig = buildPlotlyBodeRlcFigure(plot, "pl");
    expect(fig.data).toHaveLength(2);
    expect((fig.layout.xaxis as Record<string, unknown>).type).toBe("log");
    expect((fig.layout.xaxis2 as Record<string, unknown>).type).toBe("log");
    expect(Array.isArray(fig.layout.shapes)).toBe(true);
    expect((fig.layout.shapes as unknown[]).length).toBe(1);
  });

  it("builds dual 1D QM wavefunction subplots with filled probability density", () => {
    const plot: PlotSpec = {
      plot_id: "wavefunction_1d",
      type: "wavefunction_1d",
      title_key: "plots.wavefunction_1d.well_title",
      title_params: { n: "1" },
      axes: { x_label: "x [nm]", psi_label: "ψ_1", prob_label: "|ψ_1|²", energy_label: "0.376 eV", energy_ref: 0 },
      series: [
        { name_key: "plots.wavefunction_1d.psi", panel: "psi", x: [0, 0.5, 1], y: [0, 1.414, 0] },
        { name_key: "plots.wavefunction_1d.prob", panel: "prob", x: [0, 0.5, 1], y: [0, 2.0, 0] },
      ],
      annotations: [],
    };
    const fig = buildPlotlyWavefunction1dFigure(plot, "en");
    expect(fig.data).toHaveLength(2);
    expect((fig.data[1] as Record<string, unknown>).fill).toBe("tozeroy");
    expect(Array.isArray(fig.layout.annotations)).toBe(true);
  });
});
