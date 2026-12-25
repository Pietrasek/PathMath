import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MultivariableView } from "../MultivariableView";

vi.mock("@/components/SolverShell", () => ({
  SolverShell: ({
    initialModule,
    initialOperation,
    initialLatex,
  }: {
    initialModule: string;
    initialOperation: string;
    initialLatex: string;
  }) => (
    <div data-testid="solver-shell-mock">
      <span data-testid="mock-module">{initialModule}</span>
      <span data-testid="mock-op">{initialOperation}</span>
      <span data-testid="mock-latex">{initialLatex}</span>
    </div>
  ),
}));

describe("MultivariableView", () => {
  it("defaults to extrema and switches dynamically to curl and jacobian", () => {
    render(<MultivariableView locale="en" />);

    expect(screen.getByTestId("mock-module").textContent).toBe("multivar");
    expect(screen.getByTestId("mock-op").textContent).toBe("extrema");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\operatorname{extrema}");

    fireEvent.click(screen.getByRole("button", { name: "3D Curl (∇×F)" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("curl");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\nabla \\times \\langle");

    fireEvent.click(screen.getByRole("button", { name: "Jacobian" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("jacobian");
    expect(screen.getByTestId("mock-latex").textContent).toContain("\\operatorname{jacobian}");
  });
});
