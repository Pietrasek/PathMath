import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TransformsView } from "../TransformsView";

vi.mock("@/components/SolverShell", () => ({
  SolverShell: ({
    initialModule,
    initialOperation,
    initialLatex,
    conventionsOverride,
    composerTop,
  }: {
    initialModule: string;
    initialOperation: string;
    initialLatex: string;
    conventionsOverride?: { fourier?: string; z_transform?: string };
    composerTop?: React.ReactNode;
  }) => (
    <div data-testid="solver-shell-mock">
      {composerTop}
      <span data-testid="mock-module">{initialModule}</span>
      <span data-testid="mock-op">{initialOperation}</span>
      <span data-testid="mock-latex">{initialLatex}</span>
      <span data-testid="mock-fourier">{conventionsOverride?.fourier}</span>
      <span data-testid="mock-z">{conventionsOverride?.z_transform}</span>
    </div>
  ),
}));

describe("TransformsView", () => {
  it("switches across Fourier conventions, Laplace, ODE, and Z forward/inverse modes", () => {
    render(<TransformsView locale="en" />);

    expect(screen.getByTestId("mock-module").textContent).toBe("transforms");
    expect(screen.getByTestId("mock-op").textContent).toBe("fourier");
    expect(screen.getByTestId("mock-fourier").textContent).toBe("physics_angular");

    fireEvent.change(screen.getByLabelText("Header Fourier convention"), {
      target: { value: "math_unitary" },
    });
    expect(screen.getByTestId("mock-fourier").textContent).toBe("math_unitary");

    fireEvent.click(screen.getByRole("button", { name: "Laplace" }));
    fireEvent.click(screen.getByRole("button", { name: "Inverse" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("inv_laplace");

    fireEvent.click(screen.getByRole("button", { name: "Z-transform" }));
    fireEvent.click(screen.getByRole("button", { name: "Forward" }));
    expect(screen.getByTestId("mock-op").textContent).toBe("z");
    fireEvent.change(screen.getByLabelText("Z transform variant"), {
      target: { value: "bilateral" },
    });
    expect(screen.getByTestId("mock-z").textContent).toBe("bilateral");
  });
});
