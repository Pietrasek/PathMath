import {
  InitialConditionPills,
  formatInitialConditionsLatex,
  type InitialConditionItem,
} from "@/components/ode/InitialConditionPills";
import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

function StatefulPills({ initial }: { initial: InitialConditionItem[] }) {
  const [conditions, setConditions] = useState<InitialConditionItem[]>(initial);
  return (
    <div>
      <InitialConditionPills locale="pl" conditions={conditions} onChange={setConditions} />
      <output data-testid="ic-latex">{formatInitialConditionsLatex(conditions)}</output>
    </div>
  );
}

describe("InitialConditionPills", () => {
  it("formats initial conditions to canonical LaTeX and skips blank entries", () => {
    expect(
      formatInitialConditionsLatex([
        { id: "a", order: 0, at: "0", value: "1" },
        { id: "b", order: 1, at: "0", value: " " },
        { id: "c", order: 2, at: "1", value: "-2" },
      ]),
    ).toBe("y(0) = 1, y''(1) = -2");
  });

  it("edits x0/value inline, adds y' and y'' pills, enforces maxConditions, and removes a pill", () => {
    render(
      <StatefulPills initial={[{ id: "ic-0", order: 0, at: "0", value: "1" }]} />,
    );

    expect(screen.getByTestId("ic-pill-0")).toBeInTheDocument();
    expect(screen.getByTestId("ic-latex")).toHaveTextContent("y(0) = 1");

    fireEvent.change(screen.getByLabelText("y x0"), { target: { value: "2" } });
    fireEvent.change(screen.getByLabelText("y value"), { target: { value: "5" } });
    expect(screen.getByTestId("ic-latex")).toHaveTextContent("y(2) = 5");

    const addBtn = screen.getByTestId("ode-add-ic-btn");
    fireEvent.click(addBtn);
    expect(screen.getByTestId("ic-pill-1")).toBeInTheDocument();
    expect(screen.getByTestId("ic-latex")).toHaveTextContent("y(2) = 5, y'(2) = 0");

    fireEvent.click(screen.getByTestId("ode-add-ic-btn"));
    expect(screen.getByTestId("ic-pill-2")).toBeInTheDocument();
    expect(screen.queryByTestId("ode-add-ic-btn")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Usuń warunek y'$/i }));
    expect(screen.queryByTestId("ic-pill-1")).not.toBeInTheDocument();
    expect(screen.getByTestId("ic-latex")).toHaveTextContent("y(2) = 5, y''(2) = 0");
    expect(screen.getByTestId("ode-add-ic-btn")).toBeInTheDocument();
  });
});
