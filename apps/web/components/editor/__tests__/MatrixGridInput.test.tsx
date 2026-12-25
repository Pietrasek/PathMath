import { MAX_MATRIX_SIZE, MatrixGridInput, matrixGridToLatex } from "@/components/editor/MatrixGridInput";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

describe("MatrixGridInput", () => {
  it("serializes matrix grid to bmatrix and vmatrix LaTeX", () => {
    expect(
      matrixGridToLatex([
        ["1", "2"],
        ["3", "4"],
      ]),
    ).toBe("\\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}");
    expect(
      matrixGridToLatex(
        [
          ["1", ""],
          ["0", "5"],
        ],
        "vmatrix",
      ),
    ).toBe("\\begin{vmatrix} 1 & 0 \\\\ 0 & 5 \\end{vmatrix}");
  });

  it("updates LaTeX when editing a cell and enforces MAX_MATRIX_SIZE = 8", () => {
    const onChange = vi.fn();
    render(
      <MatrixGridInput
        locale="pl"
        initialRows={[
          ["1", "0"],
          ["0", "1"],
        ]}
        onLatexChange={onChange}
      />,
    );

    const cell = screen.getByLabelText("matrix-cell-1-2");
    fireEvent.change(cell, { target: { value: "7" } });
    expect(onChange).toHaveBeenLastCalledWith("\\begin{bmatrix} 1 & 7 \\\\ 0 & 1 \\end{bmatrix}");

    const addRowBtn = screen.getByRole("button", { name: /\+ Wiersz/i });
    for (let i = 0; i < 10; i++) {
      fireEvent.click(addRowBtn);
    }
    expect(screen.getByText(`${MAX_MATRIX_SIZE}×2`)).toBeInTheDocument();
    expect(addRowBtn).toBeDisabled();
  });
});
