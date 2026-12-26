import { MechanicsView } from "@/components/physics/MechanicsView";
import { Quantum1DView } from "@/components/physics/Quantum1DView";
import { RlcView } from "@/components/physics/RlcView";
import { ThermoView } from "@/components/physics/ThermoView";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

describe("Sprint 10 thematic physics views", () => {
  it("renders MechanicsView in Polish", () => {
    render(<MechanicsView locale="pl" />);
    expect(screen.getByText("Kalkulator mechaniki klasycznej")).toBeTruthy();
  });

  it("renders ThermoView with Kelvin conversion notice", () => {
    render(<ThermoView locale="pl" />);
    expect(screen.getByText("Kalkulator termodynamiki")).toBeTruthy();
    expect(screen.getByText(/skalę Kelwina/i)).toBeTruthy();
  });

  it("renders RlcView defaulting to j with working j/i toggle", () => {
    render(<RlcView locale="pl" />);
    expect(screen.getByText("Kalkulator obwodów RLC")).toBeTruthy();
    const jBtn = screen.getByTestId("rlc-imag-j");
    const iBtn = screen.getByTestId("rlc-imag-i");
    expect(jBtn.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(iBtn);
    expect(iBtn.getAttribute("aria-pressed")).toBe("true");
  });

  it("renders Quantum1DView in English", () => {
    render(<Quantum1DView locale="en" />);
    expect(screen.getByRole("heading", { name: "Quantum Mechanics 1D" })).toBeTruthy();
  });
});
