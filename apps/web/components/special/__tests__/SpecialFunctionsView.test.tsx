import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SpecialFunctionsView } from "../SpecialFunctionsView";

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

describe("SpecialFunctionsView", () => {
  it("defaults to Gamma and switches across Beta, Bessel, erf/erfc, and Zeta", () => {
    render(<SpecialFunctionsView locale="en" />);

    expect(screen.getByTestId("mock-module").textContent).toBe("special_functions");
    expect(screen.getByTestId("mock-latex").textContent).toBe("\\Gamma(-\\frac{1}{2})");

    fireEvent.click(screen.getByRole("button", { name: "Beta B(x, y)" }));
    expect(screen.getByTestId("mock-latex").textContent).toBe("B(\\frac{3}{2}, \\frac{5}{2})");

    fireEvent.click(screen.getByRole("button", { name: "Bessel (J, Y, I, K)" }));
    expect(screen.getByTestId("mock-latex").textContent).toBe("J_{\\frac{1}{2}}(x)");

    fireEvent.click(screen.getByRole("button", { name: "erf / erfc / Gaussian" }));
    expect(screen.getByTestId("mock-latex").textContent).toBe("\\operatorname{erf}(0)");

    fireEvent.click(screen.getByRole("button", { name: "Riemann zeta ζ(s)" }));
    expect(screen.getByTestId("mock-latex").textContent).toBe("\\zeta(2)");
  });
});
