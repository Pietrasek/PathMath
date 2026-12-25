import { buildPlotly2DFigure } from "@/components/plots/plotly-2d-adapter";
import { PlotCanvasClient } from "@/components/plots/PlotCanvasClient";
import { PlotRenderer } from "@/components/plots/PlotRenderer";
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

const SAMPLE_AREA_PLOT: PlotSpec = {
  plot_id: "plot_integral_area_01",
  type: "cartesian_2d_area",
  title_key: "plots.integrand_area.title",
  title_params: { param: "x" },
  series: [
    {
      name_key: "plots.series.area",
      kind: "area",
      x: [0, 0.5, 1],
      y: [0, 1.284, 5.436],
      fill: "tozeroy",
    },
    {
      name_key: "plots.series.integrand",
      kind: "line",
      x: [-0.5, 0, null, 0.5, 1],
      y: [-1.28, 0, null, 1.284, 5.436],
    },
  ],
  axes: {
    x_label: "x",
    y_label: "f(x)",
    x_range: [-0.5, 1.5],
    y_range: [-2, 6],
  },
  annotations: [
    { kind: "vertical_asymptote", x: 0.25, label_key: "plots.asymptote" },
    { kind: "bound_marker", x: 0, label: "a" },
    { kind: "bound_marker", x: 1, label: "b" },
  ],
};

describe("plotly-2d-adapter", () => {
  it("maps cartesian_2d_area with fill, connectgaps=false, and dashed asymptotes", () => {
    const fig = buildPlotly2DFigure(SAMPLE_AREA_PLOT, "pl");
    expect(fig.data).toHaveLength(2);
    expect(fig.data[0]?.fill).toBe("tozeroy");
    expect(fig.data[0]?.connectgaps).toBe(false);
    expect(fig.data[1]?.connectgaps).toBe(false);
    expect(fig.layout.shapes?.some((s) => s.line?.dash === "dash" && s.x0 === 0.25)).toBe(true);
    expect(fig.layout.title?.text).toContain("x");
  });
});

describe("PlotCanvasClient & PlotRenderer", () => {
  beforeEach(() => {
    newPlotMock.mockClear();
    purgeMock.mockClear();
    downloadImageMock.mockClear();
  });

  it("renders Plotly plot and supports PNG and SVG exports", async () => {
    const { unmount } = render(<PlotCanvasClient plot={SAMPLE_AREA_PLOT} locale="en" />);

    await waitFor(() => {
      expect(newPlotMock).toHaveBeenCalledTimes(1);
    });

    fireEvent.click(screen.getByRole("button", { name: /PNG/i }));
    fireEvent.click(screen.getByRole("button", { name: /SVG/i }));

    expect(downloadImageMock).toHaveBeenCalledWith(
      expect.any(HTMLElement),
      expect.objectContaining({ format: "png", filename: "plot_integral_area_01" }),
    );
    expect(downloadImageMock).toHaveBeenCalledWith(
      expect.any(HTMLElement),
      expect.objectContaining({ format: "svg", filename: "plot_integral_area_01" }),
    );

    unmount();
    expect(purgeMock).toHaveBeenCalledTimes(1);
  });

  it("returns null when plots list is empty", () => {
    const { container } = render(<PlotRenderer locale="pl" plots={[]} />);
    expect(container.innerHTML).toBe("");
  });
});
