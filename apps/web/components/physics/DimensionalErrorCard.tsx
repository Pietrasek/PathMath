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
      className="space-y-3 rounded-[12px] border border-[#F3CECC] border-l-[3px] border-l-[#C8433E] bg-[#FDF3F2] p-4 text-[#2D3940]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-[#C8433E]">
          {translate(locale, "ui.physics.dim_error_title")}
        </span>
        <span className="rounded-full border border-[#F3CECC] bg-white px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#C8433E]">
          {error.code}
        </span>
      </div>

      <p className="text-sm leading-relaxed text-[#6E3431]">
        <RichMathText
          locale={locale}
          messageKey={error.message_key}
          params={error.message_params}
        />
      </p>

      {operands.length > 0 && (
        <div className="math-scroll-x rounded-[8px] border border-[#F3CECC] bg-white">
          <table className="min-w-full divide-y divide-[#F6DFDD] text-xs">
            <thead>
              <tr className="bg-[#FDF8F8]">
                <th className="px-3 py-2 text-left font-mono text-[11px] font-semibold uppercase tracking-wider text-[#8A5451]">
                  {translate(locale, "ui.physics.dim_error_expr")}
                </th>
                <th className="px-3 py-2 text-left font-mono text-[11px] font-semibold uppercase tracking-wider text-[#8A5451]">
                  {translate(locale, "ui.physics.dim_error_unit")}
                </th>
                {DIM_KEYS.map(({ key, label }) => (
                  <th
                    key={key}
                    className={`px-2.5 py-2 text-center font-mono font-semibold ${
                      mismatchedCols.has(key)
                        ? "bg-[#FAE8E7] text-[#C8433E]"
                        : "text-[#8A5451]"
                    }`}
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F8E9E8]">
              {operands.map((op, idx) => (
                <tr key={`${op.latex}-${idx}`}>
                  <td className="px-3 py-2 text-[#2D3940]">
                    <KatexMath latex={op.latex} className="inline-math" />
                  </td>
                  <td className="px-3 py-2 font-mono text-[#5E6E77]">{op.unit}</td>
                  {DIM_KEYS.map(({ key }) => {
                    const isMismatch = mismatchedCols.has(key);
                    const val = op.dimension_vector[key] ?? 0;
                    return (
                      <td
                        key={key}
                        className={`px-2.5 py-2 text-center font-mono ${
                          isMismatch
                            ? "bg-[#FAE8E7] font-semibold text-[#C8433E]"
                            : "text-[#5E6E77]"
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
