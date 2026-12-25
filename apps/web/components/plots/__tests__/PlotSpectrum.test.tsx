import type { PlotSpec } from "@shared/generated";
import { describe, expect, it } from "vitest";
import { buildPlotlySpectrumFigure } from "../plotly-spectrum-adapter";

describe("buildPlotlySpectrumFigure", () => {
  it("builds synchronized amplitude and phase subplots with matched x axes", () => {
    const spec: PlotSpec = {
      plot_id: "plot_spectrum_01",
      type: "spectrum_amp_phase",
      title_key: "plots.spectrum.title",
      title_params: { axis: "ω [rad/s]", convention: "physics_angular" },
      series: [
        {
          name_key: "plots.series.amplitude",
          panel: "amplitude",
          kind: "line",
          x: [-2, -1, 0, 1, 2],
          y: [0.5, 0.8, 1.0, 0.8, 0.5],
        },
        {
          name_key: "plots.series.phase",
          panel: "phase",
          kind: "line",
          x: [-2, -1, null, 1, 2],
          y: [-1.1, -0.5, null, 0.5, 1.1],
        },
      ],
      axes: {
        x_label: "ω [rad/s]",
        amp_label: "|F|",
        phase_label: "arg(F) [rad]",
        x_range: [-12, 12],
        phase_range: [-3.4, 3.4],
      },
      annotations: [],
    };

    const fig = buildPlotlySpectrumFigure(spec, "en");
    expect(fig.data).toHaveLength(2);
    expect(fig.data[0]?.yaxis).toBe("y");
    expect(fig.data[1]?.yaxis).toBe("y2");
    expect(fig.data[1]?.connectgaps).toBe(false);
    expect(fig.layout.xaxis2?.matches).toBe("x");
    expect(fig.layout.xaxis2?.title?.text).toBe("ω [rad/s]");
    expect(fig.layout.yaxis?.domain).toEqual([0.56, 1.0]);
    expect(fig.layout.yaxis2?.domain).toEqual([0.0, 0.42]);
  });
});
