"use client";

import { MatrixGridInput } from "@/components/editor/MatrixGridInput";
import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "RREF 3×3",
    latex: "\\begin{bmatrix} 1 & 2 & 1 \\\\ 2 & 4 & 3 \\\\ 3 & 5 & 4 \\end{bmatrix}",
    operation: "rref",
  },
  {
    label: "det(3×3) [Laplace]",
    latex: "\\det\\begin{bmatrix} 2 & 1 & 3 \\\\ 0 & 4 & 1 \\\\ 5 & 2 & 0 \\end{bmatrix}",
    operation: "determinant",
  },
  {
    label: "A⁻¹ (2×2)",
    latex: "\\begin{bmatrix} 4 & 7 \\\\ 2 & 6 \\end{bmatrix}^{-1}",
    operation: "inverse",
  },
  {
    label: "Eigenvalues (2×2)",
    latex: "\\operatorname{eigen}\\begin{bmatrix} 4 & 1 \\\\ 2 & 3 \\end{bmatrix}",
    operation: "eigenvalues",
  },
  {
    label: "System 2×2 [unique]",
    latex: "2x + y = 5; x - y = 1",
    operation: "linear_system",
  },
  {
    label: "System 2×2 [inconsistent]",
    latex: "x + y = 1; 2x + 2y = 5",
    operation: "linear_system",
  },
  {
    label: "System 2×2 [parametric]",
    latex: "x + 2y = 3; 2x + 4y = 6",
    operation: "linear_system",
  },
];

interface MatricesViewProps {
  locale: ClientLocale;
}

export function MatricesView({ locale }: MatricesViewProps) {
  const [inputMode, setInputMode] = useState<"matrix" | "system">("matrix");
  const [matrixOp, setMatrixOp] = useState<string>("rref");
  const [matrixLatex, setMatrixLatex] = useState(
    "\\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}",
  );
  const [systemText, setSystemText] = useState("2x + y = 5\nx - y = 1");

  const systemLatex = useMemo(() => {
    const lines = systemText
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    return lines.join("; ");
  }, [systemText]);

  const effectiveLatex = inputMode === "matrix" ? matrixLatex : systemLatex;
  const effectiveOp = inputMode === "matrix" ? matrixOp : "linear_system";

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl space-y-3 px-4 pt-4">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="flex overflow-hidden rounded-lg border border-slate-300 bg-white">
            <button
              type="button"
              onClick={() => setInputMode("matrix")}
              className={`px-3 py-1.5 font-medium ${
                inputMode === "matrix"
                  ? "bg-blue-600 text-white"
                  : "text-slate-700 hover:bg-slate-100"
              }`}
            >
              {translate(locale, "ui.matrices.mode_matrix")}
            </button>
            <button
              type="button"
              onClick={() => setInputMode("system")}
              className={`px-3 py-1.5 font-medium ${
                inputMode === "system"
                  ? "bg-blue-600 text-white"
                  : "text-slate-700 hover:bg-slate-100"
              }`}
            >
              {translate(locale, "ui.matrices.mode_system")}
            </button>
          </div>

          {inputMode === "matrix" && (
            <select
              value={matrixOp}
              onChange={(e) => setMatrixOp(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-800"
            >
              <option value="rref">{translate(locale, "ui.op.rref")}</option>
              <option value="determinant">{translate(locale, "ui.op.determinant")}</option>
              <option value="inverse">{translate(locale, "ui.op.inverse")}</option>
              <option value="eigenvalues">{translate(locale, "ui.op.eigenvalues")}</option>
              <option value="linear_system">{translate(locale, "ui.op.linear_system")}</option>
            </select>
          )}
        </div>

        {inputMode === "matrix" ? (
          <MatrixGridInput
            locale={locale}
            delimiter={matrixOp === "determinant" ? "vmatrix" : "bmatrix"}
            onLatexChange={setMatrixLatex}
          />
        ) : (
          <label className="flex flex-col gap-1 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            <span>{translate(locale, "ui.matrices.equations_label")}</span>
            <textarea
              rows={4}
              value={systemText}
              onChange={(e) => setSystemText(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-slate-900"
            />
          </label>
        )}
      </div>

      <SolverShell
        locale={locale}
        initialModule="matrices"
        initialOperation={effectiveOp}
        initialLatex={effectiveLatex}
        pageHeadingKey="ui.page.matrices.heading"
        pageSubtitleKey="ui.page.matrices.subtitle"
        operations={[
          { value: "rref", labelKey: "ui.op.rref" },
          { value: "determinant", labelKey: "ui.op.determinant" },
          { value: "inverse", labelKey: "ui.op.inverse" },
          { value: "eigenvalues", labelKey: "ui.op.eigenvalues" },
          { value: "linear_system", labelKey: "ui.op.linear_system" },
        ]}
        examples={EXAMPLES}
      />
    </div>
  );
}
