"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useCallback, useEffect, useState } from "react";

export const MAX_MATRIX_SIZE = 8;

interface MatrixGridInputProps {
  locale: ClientLocale;
  delimiter?: "bmatrix" | "vmatrix";
  initialRows?: string[][];
  onLatexChange: (latex: string) => void;
}

export function matrixGridToLatex(
  grid: string[][],
  delimiter: "bmatrix" | "vmatrix" = "bmatrix",
): string {
  const rowsStr = grid
    .map((row) => row.map((cell) => (cell.trim() === "" ? "0" : cell.trim())).join(" & "))
    .join(" \\\\ ");
  return `\\begin{${delimiter}} ${rowsStr} \\end{${delimiter}}`;
}

/** Interactive 1x1..8x8 matrix editor synchronized with LaTeX bmatrix/vmatrix. */
export function MatrixGridInput({
  locale,
  delimiter = "bmatrix",
  initialRows = [
    ["1", "2"],
    ["3", "4"],
  ],
  onLatexChange,
}: MatrixGridInputProps) {
  const [grid, setGrid] = useState<string[][]>(() =>
    initialRows.slice(0, MAX_MATRIX_SIZE).map((r) => r.slice(0, MAX_MATRIX_SIZE)),
  );

  const emit = useCallback(
    (next: string[][]) => {
      onLatexChange(matrixGridToLatex(next, delimiter));
    },
    [delimiter, onLatexChange],
  );

  useEffect(() => {
    emit(grid);
  }, [delimiter, emit, grid]);

  const rows = grid.length;
  const cols = grid[0]?.length ?? 1;

  const updateCell = (r: number, c: number, value: string) => {
    setGrid((prev) =>
      prev.map((row, ri) => (ri === r ? row.map((cell, ci) => (ci === c ? value : cell)) : row)),
    );
  };

  const addRow = () => {
    if (rows >= MAX_MATRIX_SIZE) return;
    setGrid((prev) => [...prev, Array.from({ length: cols }, () => "0")]);
  };

  const removeRow = () => {
    if (rows <= 1) return;
    setGrid((prev) => prev.slice(0, -1));
  };

  const addCol = () => {
    if (cols >= MAX_MATRIX_SIZE) return;
    setGrid((prev) => prev.map((row) => [...row, "0"]));
  };

  const removeCol = () => {
    if (cols <= 1) return;
    setGrid((prev) => prev.map((row) => row.slice(0, -1)));
  };

  const fillIdentity = () => {
    setGrid((prev) =>
      prev.map((row, ri) => row.map((_cell, ci) => (ri === ci ? "1" : "0"))),
    );
  };

  const fillZero = () => {
    setGrid((prev) => prev.map((row) => row.map(() => "0")));
  };

  const btnCls =
    "rounded-[3px] border border-[#222A25] bg-[#161B18] px-2 py-1 font-mono text-[11px] text-[#B6C2BA] transition-colors hover:border-[#313E36] hover:text-[#ECEEEB] disabled:opacity-35";

  return (
    <div className="space-y-3 rounded-[4px] border border-[#222A25] bg-[#111513] p-3.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 font-mono text-xs text-[#9BC7AA]">
            {rows}×{cols}
          </span>
          <button type="button" onClick={addRow} disabled={rows >= MAX_MATRIX_SIZE} className={btnCls}>
            {translate(locale, "ui.matrices.add_row")}
          </button>
          <button type="button" onClick={removeRow} disabled={rows <= 1} className={btnCls}>
            {translate(locale, "ui.matrices.remove_row")}
          </button>
          <button type="button" onClick={addCol} disabled={cols >= MAX_MATRIX_SIZE} className={btnCls}>
            {translate(locale, "ui.matrices.add_col")}
          </button>
          <button type="button" onClick={removeCol} disabled={cols <= 1} className={btnCls}>
            {translate(locale, "ui.matrices.remove_col")}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button type="button" onClick={fillIdentity} className={btnCls}>
            {translate(locale, "ui.matrices.fill_identity")}
          </button>
          <button type="button" onClick={fillZero} className={btnCls}>
            {translate(locale, "ui.matrices.fill_zero")}
          </button>
          <span className="font-mono text-[10px] text-[#5D6B62]">
            {translate(locale, "ui.matrices.max_limit")}
          </span>
        </div>
      </div>

      <div className="math-scroll-x">
        <div
          className="inline-grid gap-px rounded-[3px] border border-[#222A25] bg-[#222A25] p-px"
          style={{ gridTemplateColumns: `repeat(${cols}, minmax(56px, 1fr))` }}
        >
          {grid.map((row, ri) =>
            row.map((cell, ci) => (
              <input
                key={`${ri}-${ci}`}
                type="text"
                aria-label={`matrix-cell-${ri + 1}-${ci + 1}`}
                value={cell}
                onChange={(e) => updateCell(ri, ci, e.target.value)}
                className="w-16 bg-[#0B0D0C] px-2 py-1.5 text-center font-mono text-xs text-[#ECEEEB] transition-colors focus:bg-[#16271E] focus:outline-none"
              />
            )),
          )}
        </div>
      </div>
    </div>
  );
}
