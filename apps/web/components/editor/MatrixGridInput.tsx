"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { type KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";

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

/** Interactive 1x1..8x8 matrix editor framed with graphite brackets and arrow-key navigation. */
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
  const inputRefs = useRef<Map<string, HTMLInputElement>>(new Map());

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

  const handleKeyDown = (r: number, c: number, e: KeyboardEvent<HTMLInputElement>) => {
    let nr = r;
    let nc = c;
    if (e.key === "ArrowRight") nc = Math.min(cols - 1, c + 1);
    else if (e.key === "ArrowLeft") nc = Math.max(0, c - 1);
    else if (e.key === "ArrowDown") nr = Math.min(rows - 1, r + 1);
    else if (e.key === "ArrowUp") nr = Math.max(0, r - 1);
    else return;
    if (nr !== r || nc !== c) {
      e.preventDefault();
      inputRefs.current.get(`${nr}-${nc}`)?.focus();
    }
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
    "rounded-full border border-[#E2E8E5] bg-white px-2.5 py-1 text-[11px] font-medium text-[#5E6E77] transition-colors hover:border-[#00A84E] hover:bg-[#E6F7EE] hover:text-[#007F3B] disabled:opacity-40";

  const isDet = delimiter === "vmatrix";

  return (
    <div className="space-y-3 rounded-[10px] border border-[#E2E8E5] bg-[#F7FAF8] p-3.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 rounded-full bg-[#E6F7EE] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#007F3B]">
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
          <span className="font-mono text-[10px] text-[#8A99A2]">
            {translate(locale, "ui.matrices.max_limit")}
          </span>
        </div>
      </div>

      <div className="math-scroll-x py-1">
        <div className="inline-flex items-stretch">
          {/* Left graphite bracket */}
          <div
            aria-hidden="true"
            className={`w-2.5 shrink-0 border-l-[2.5px] border-[#37444C] ${
              isDet ? "" : "rounded-l-[4px] border-t-[2.5px] border-b-[2.5px]"
            }`}
          />
          <div
            className="inline-grid gap-1.5 px-2 py-1"
            style={{ gridTemplateColumns: `repeat(${cols}, minmax(56px, 1fr))` }}
          >
            {grid.map((row, ri) =>
              row.map((cell, ci) => (
                <input
                  key={`${ri}-${ci}`}
                  ref={(el) => {
                    const key = `${ri}-${ci}`;
                    if (el) inputRefs.current.set(key, el);
                    else inputRefs.current.delete(key);
                  }}
                  type="text"
                  aria-label={`matrix-cell-${ri + 1}-${ci + 1}`}
                  value={cell}
                  onChange={(e) => updateCell(ri, ci, e.target.value)}
                  onKeyDown={(e) => handleKeyDown(ri, ci, e)}
                  className="w-16 rounded-[6px] border border-[#E2E8E5] bg-white px-2 py-1.5 text-center font-mono text-sm text-[#2D3940] shadow-[0_1px_2px_rgba(55,68,76,0.03)] transition-all focus:border-[#00A84E] focus:bg-[#F3FBF6] focus:outline-none"
                />
              )),
            )}
          </div>
          {/* Right graphite bracket */}
          <div
            aria-hidden="true"
            className={`w-2.5 shrink-0 border-r-[2.5px] border-[#37444C] ${
              isDet ? "" : "rounded-r-[4px] border-t-[2.5px] border-b-[2.5px]"
            }`}
          />
        </div>
      </div>
    </div>
  );
}
