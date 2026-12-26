"use client";

import { KatexMath } from "@/components/steps/KatexMath";
import { translate } from "@/lib/i18n";
import type { ClientLocale, DimensionalErrorDetail, DimensionVector } from "@shared/generated";

const DIM_KEYS: Array<{ key: keyof DimensionVector; label: string }> = [
  { key: "L", label: "L" },
  { key: "M", label: "M" },
  { key: "T", label: "T" },
  { key: "I", label: "I" },
  { key: "Theta", label: "Θ" },
  { key: "N", label: "N" },
  { key: "J", label: "J" },
];

interface DimensionalErrorCardProps {
  locale: ClientLocale;
  error: DimensionalErrorDetail;
}

/** Structured diagnostic card with SI base-dimension comparison table [L, M, T, I, Θ, N, J]. */
export function DimensionalErrorCard({ locale, error }: DimensionalErrorCardProps) {
  const operands = error.operands ?? [];

  const mismatchedCols = new Set<keyof DimensionVector>();
  if (operands.length >= 2) {
    for (const { key } of DIM_KEYS) {
      const vals = operands.map((op) => Number(op.dimension_vector[key] ?? 0));
      if (new Set(vals).size > 1) {
        mismatchedCols.add(key);
      }
    }
  }

  return (
    <div
      role="alert"
      data-testid="dimensional-error-card"
      className="space-y-3 rounded-xl border border-red-300 bg-red-50 p-4 text-red-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold">
          {translate(locale, "ui.physics.dim_error_title")}
        </span>
        <span className="rounded-full bg-red-200 px-2.5 py-0.5 font-mono text-xs font-semibold text-red-900">
          {error.code}
        </span>
      </div>

      <p className="text-sm text-red-800">
        {translate(locale, error.message_key, error.message_params)}
      </p>

      {operands.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-red-200 bg-white">
          <table className="min-w-full divide-y divide-red-200 text-xs">
            <thead className="bg-red-100/70">
              <tr>
                <th className="px-3 py-2 text-left font-semibold text-red-900">
                  {translate(locale, "ui.physics.dim_error_expr")}
                </th>
                <th className="px-3 py-2 text-left font-semibold text-red-900">
                  {translate(locale, "ui.physics.dim_error_unit")}
                </th>
                {DIM_KEYS.map(({ key, label }) => (
                  <th
                    key={key}
                    className={`px-2 py-2 text-center font-mono font-semibold ${
                      mismatchedCols.has(key)
                        ? "bg-red-200 text-red-950"
                        : "text-red-900"
                    }`}
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-red-100">
              {operands.map((op, idx) => (
                <tr key={`${op.latex}-${idx}`}>
                  <td className="px-3 py-2 text-slate-900">
                    <KatexMath latex={op.latex} />
                  </td>
                  <td className="px-3 py-2 font-mono text-slate-700">{op.unit}</td>
                  {DIM_KEYS.map(({ key }) => {
                    const isMismatch = mismatchedCols.has(key);
                    const val = op.dimension_vector[key] ?? 0;
                    return (
                      <td
                        key={key}
                        className={`px-2 py-2 text-center font-mono ${
                          isMismatch
                            ? "bg-amber-100 font-bold text-red-900"
                            : "text-slate-600"
                        }`}
                      >
                        {val}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
