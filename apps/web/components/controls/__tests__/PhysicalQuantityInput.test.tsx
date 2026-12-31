import { PhysicalQuantityInput } from "@/components/controls/PhysicalQuantityInput";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

describe("PhysicalQuantityInput", () => {
  it("renders symbol, updates numeric value, and switches integrated unit selector", () => {
    const onValueChange = vi.fn();
    const onUnitChange = vi.fn();

    render(
      <PhysicalQuantityInput
        id="qty-L"
        symbol="L"
        value="10"
        unit="\\mathrm{mH}"
        units={[
          { label: "mH", latex: "\\mathrm{mH}" },
          { label: "H", latex: "\\mathrm{H}" },
        ]}
        ariaLabel="Inductance L"
        onValueChange={onValueChange}
        onUnitChange={onUnitChange}
      />,
    );

    expect(screen.getByText("L")).toBeInTheDocument();

    const valueInput = screen.getByLabelText("Inductance L");
    fireEvent.change(valueInput, { target: { value: "25" } });
    expect(onValueChange).toHaveBeenCalledWith("25");

    const unitSelect = screen.getByLabelText("Inductance L unit");
    fireEvent.change(unitSelect, { target: { value: "\\mathrm{H}" } });
    expect(onUnitChange).toHaveBeenCalledWith("\\mathrm{H}");
  });

  it("renders static unit badge when no unit options are provided", () => {
    render(
      <PhysicalQuantityInput
        symbol="n"
        value="2"
        unit="lvl"
        onValueChange={vi.fn()}
      />,
    );

    expect(screen.getByText("n")).toBeInTheDocument();
    expect(screen.getByText("lvl")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });
});
