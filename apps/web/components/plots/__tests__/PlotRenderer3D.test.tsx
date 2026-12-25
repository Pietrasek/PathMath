import { buildPlotly3DFigure } from "@/components/plots/plotly-3d-adapter";
import { PlotCanvasClient } from "@/components/plots/PlotCanvasClient";
import type { PlotSpec } from "@shared/generated";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const newPlotMock = vi.fn().mockResolvedValue(document.createElement("div"));
const purgeMock = vi.fn();
const downloadImageMock = vi.fn().mockResolvedValue("data:image/png;base64,");

vi.mock("plotly.js-dist-min", () => ({
  newPlot: newPlotMock,
  purge: purgeMock,
  downloadImage: downloadImageMock,
}));

const SURFACE_PLOT: PlotSpec = {
  plot_id: "plot_extrema_surface_3d",
  type: "surface_3d",
  title_key: "plots.surface_3d.title",
  title_params: { x: "x", y: "y" },
  series: [
    {
      name_key: "plots.series.surface",
      kind: "surface",
      x: [-1, 0, 1],
      y: [-1, 0, 1],
      z: [
        [2, 1, 2],
        [1, 0, 1],
        [2, 1, 2],
      ],
      colorscale: "Viridis",
    },
    {
      name_key: "plots.series.extrema_markers",
      kind: "markers_3d",
      x: [0],
      y: [0],
      z: [0],
      labels: ["(0, 0)"],
    },
  ],
  axes: { x_label: "x", y_label: "y", z_label: "f(x,y)" },
  annotations: [],
};

const CONTOUR_PLOT: PlotSpec = {
  plot_id: "plot_extrema_contour_2d",
  type: "contour_2d",
  title_key: "plots.contour_2d.title",
  title_params: { x: "x", y: "y" },
  series: [
    {
      name_key: "plots.series.contour",
      kind: "contour",
      x: [-1, 0, 1],
      y: [-1, 0, 1],
      z: [
        [2, 1, 2],
        [1, 0, 1],
        [2, 1, 2],
      ],
    },
  ],
  axes: { x_label: "x", y_label: "y" },
  annotations: [],
};

const VF_2D_PLOT: PlotSpec = {
  plot_id: "plot_vf_2d",
  type: "vector_field_2d",
  title_key: "plots.vector_field_2d.title",
  title_params: {},
  series: [
    {
      name_key: "plots.series.vector_field",
      kind: "quiver_2d",
      x: [-1, 1],
      y: [0, 0],
      u: [0, 0],
      v: [-1, 1],
    },
  ],
  axes: { x_label: "x", y_label: "y", x_range: [-2, 2], y_range: [-2, 2] },
  annotations: [],
};

const VF_3D_PLOT: PlotSpec = {
  plot_id: "plot_vf_3d",
  type: "vector_field_3d",
  title_key: "plots.vector_field_3d.title",
  title_params: {},
  series: [
    {
      name_key: "plots.series.vector_field",
      kind: "cone_3d",
      x: [0, 1],
      y: [0, 1],
      z: [0, 1],
      u: [1, 0],
      v: [0, 1],
      w: [0, 0],
    },
  ],
  axes: { x_label: "x", y_label: "y", z_label: "z" },
  annotations: [],
};

describe("plotly-3d-adapter", () => {
  beforeEach(() => {
    newPlotMock.mockClear();
    purgeMock.mockClear();
    downloadImageMock.mockClear();
  });

  it("maps surface_3d with extrema markers", () => {
    const fig = buildPlotly3DFigure(SURFACE_PLOT, "pl");
    expect(fig.data[0]?.type).toBe("surface");
    expect(fig.data[1]?.type).toBe("scatter3d");
    expect(fig.layout.scene?.zaxis?.title?.text).toBe("f(x,y)");
  });

  it("maps contour_2d, vector_field_2d, and vector_field_3d (cone)", () => {
    expect(buildPlotly3DFigure(CONTOUR_PLOT, "en").data[0]?.type).toBe("contour");
    const vf2 = buildPlotly3DFigure(VF_2D_PLOT, "en");
    expect(vf2.data).toHaveLength(2);
    expect(vf2.data[0]?.mode).toBe("lines");
    expect(vf2.data[1]?.mode).toBe("markers");
    const vf3 = buildPlotly3DFigure(VF_3D_PLOT, "en");
    expect(vf3.data[0]?.type).toBe("cone");
  });

  it("renders 3D surface through PlotCanvasClient and supports PNG export", async () => {
    render(<PlotCanvasClient plot={SURFACE_PLOT} locale="en" />);
    await waitFor(() => {
      expect(newPlotMock).toHaveBeenCalledTimes(1);
    });
    fireEvent.click(screen.getByRole("button", { name: /PNG/i }));
    expect(downloadImageMock).toHaveBeenCalledWith(
      expect.any(HTMLElement),
      expect.objectContaining({ format: "png", filename: "plot_extrema_surface_3d" }),
    );
  });
});
