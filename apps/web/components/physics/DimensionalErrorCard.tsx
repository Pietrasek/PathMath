"use client";

import { KatexMath } from "@/components/steps/KatexMath";
import { RichMathText } from "@/components/steps/RichMathText";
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
      className="space-y-3 rounded-[4px] border border-[#3D2220] border-l-2 border-l-[#D97066] bg-[#1D1313] p-4 text-[#ECEEEB]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-medium text-[#D97066]">
          {translate(locale, "ui.physics.dim_error_title")}
        </span>
        <span className="rounded-[3px] border border-[#3D2220] bg-[#150E0E] px-2 py-0.5 font-mono text-[11px] text-[#D97066]">
          {error.code}
        </span>
      </div>

      <p className="text-sm leading-relaxed text-[#E3C1BD]">
        <RichMathText
          locale={locale}
          messageKey={error.message_key}
          params={error.message_params}
        />
      </p>

      {operands.length > 0 && (
        <div className="math-scroll-x rounded-[4px] border border-[#3D2220] bg-[#140D0D]">
          <table className="min-w-full divide-y divide-[#3D2220] text-xs">
            <thead>
              <tr className="bg-[#1A1111]">
                <th className="px-3 py-2 text-left font-mono text-[11px] font-medium uppercase tracking-wider text-[#B69B97]">
                  {translate(locale, "ui.physics.dim_error_expr")}
                </th>
                <th className="px-3 py-2 text-left font-mono text-[11px] font-medium uppercase tracking-wider text-[#B69B97]">
                  {translate(locale, "ui.physics.dim_error_unit")}
                </th>
                {DIM_KEYS.map(({ key, label }) => (
                  <th
                    key={key}
                    className={`px-2.5 py-2 text-center font-mono font-semibold ${
                      mismatchedCols.has(key)
                        ? "bg-[#2C1817] text-[#D97066]"
                        : "text-[#B69B97]"
                    }`}
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2B1817]">
              {operands.map((op, idx) => (
                <tr key={`${op.latex}-${idx}`}>
                  <td className="px-3 py-2 text-[#ECEEEB]">
                    <KatexMath latex={op.latex} className="inline-math" />
                  </td>
                  <td className="px-3 py-2 font-mono text-[#B6C2BA]">{op.unit}</td>
                  {DIM_KEYS.map(({ key }) => {
                    const isMismatch = mismatchedCols.has(key);
                    const val = op.dimension_vector[key] ?? 0;
                    return (
                      <td
                        key={key}
                        className={`px-2.5 py-2 text-center font-mono ${
                          isMismatch
                            ? "bg-[#2C1817] font-semibold text-[#D97066]"
                            : "text-[#8E9B92]"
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
