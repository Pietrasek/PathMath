import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MultivariableView } from "../MultivariableView";

vi.mock("@/components/SolverShell", () => ({
  SolverShell: ({
    initialModule,
    initialOperation,
    initialLatex,
    composerTop,
  }: {
    initialModule: string;
    initialOperation: string;
    initialLatex: string;
    composerTop?: React.ReactNode;
  }) => (
    <div data-testid="solver-shell-mock">
      {composerTop}
      <span data-testid="mock-module">{initialModule}</span>
      <span data-testid="mock-op">{initialOperation}</span>
      <span data-testid="mock-latex">{initialLatex}</span>
    </div>
  ),
}));

describe("MultivariableView", () => {
  it("defaults to extrema and switches dynamically across operators and integrals", () => {
    render(<MultivariableView locale="en" />);

    expect(screen.getByTestId("mock-module").textContent).toBe("multivar");
    expect(screen.getByTestId("mock-op").textContent).toBe("extrema");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\operatorname{extrema}");

    fireEvent.click(screen.getByRole("button", { name: "3D Curl (∇×F)" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("curl");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\nabla \\times \\langle");

    fireEvent.click(screen.getByRole("button", { name: "Spherical integral" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("spherical_integral");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\operatorname{sphericalint}");

    fireEvent.click(screen.getByRole("button", { name: "Vector line (F·dr)" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("line_integral_vector");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\operatorname{lineintvec}");
  });
});
