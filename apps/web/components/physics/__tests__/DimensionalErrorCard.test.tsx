import { DimensionalErrorCard } from "@/components/physics/DimensionalErrorCard";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

describe("DimensionalErrorCard", () => {
  it("renders error code and SI base dimension comparison table highlighting mismatches", () => {
    render(
      <DimensionalErrorCard
        locale="pl"
        error={{
          code: "DIMENSIONAL_MISMATCH_ADD",
          message_key: "errors.dimensional.mismatch_add",
          message_params: {
            lhs_expr: "10\\,\\mathrm{m/s}",
            lhs_dim: "[L^{1} T^{-1}]",
            rhs_expr: "18\\,\\mathrm{m}",
            rhs_dim: "[L^{1}]",
          },
          operands: [
            {
              latex: "10\\,\\mathrm{m/s}",
              unit: "m/s",
              dimension_vector: { L: 1, M: 0, T: -1, I: 0, Theta: 0, N: 0, J: 0 },
            },
            {
              latex: "18\\,\\mathrm{m}",
              unit: "m",
              dimension_vector: { L: 1, M: 0, T: 0, I: 0, Theta: 0, N: 0, J: 0 },
            },
          ],
        }}
      />,
    );

    expect(screen.getByTestId("dimensional-error-card")).toBeTruthy();
    expect(screen.getByText("DIMENSIONAL_MISMATCH_ADD")).toBeTruthy();
    expect(screen.getAllByText("m/s").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Θ")).toBeTruthy();
    expect(screen.getByText("-1")).toBeTruthy();
  });
});
