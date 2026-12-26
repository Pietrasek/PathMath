import { FormulaUnitsView } from "@/components/physics/FormulaUnitsView";
import { VectorOperatorsView } from "@/components/physics/VectorOperatorsView";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("mathlive", () => ({}));

describe("Physics views", () => {
  it("renders FormulaUnitsView with mode tabs and PHY-001 / DIM-001 examples", () => {
    render(<FormulaUnitsView locale="pl" />);
    expect(screen.getByText(/PHY-001/)).toBeTruthy();
    expect(screen.getByText(/DIM-001/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Konwersja jednostek/i }));
    expect(screen.getByDisplayValue("m/s")).toBeTruthy();
  });

  it("renders VectorOperatorsView and toggles spherical convention iso_physics <-> math_us", () => {
    render(<VectorOperatorsView locale="pl" />);
    const isoBtn = screen.getByTestId("spherical-conv-iso_physics");
    const usBtn = screen.getByTestId("spherical-conv-math_us");
    expect(isoBtn).toBeTruthy();
    expect(usBtn).toBeTruthy();
    fireEvent.click(usBtn);
    expect(usBtn.getAttribute("aria-pressed")).toBe("true");
  });
});
