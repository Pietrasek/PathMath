"use client";

export interface UnitOption {
  label: string;
  /** LaTeX token emitted into the solver input (e.g. "\\mathrm{mH}"). */
  latex: string;
}

interface PhysicalQuantityInputProps {
  id?: string;
  symbol: string;
  value: string;
  unit?: string;
  units?: UnitOption[];
  placeholder?: string;
  ariaLabel?: string;
  onValueChange: (value: string) => void;
  onUnitChange?: (latexUnit: string) => void;
}

/**
 * Compound physical quantity capsule:
 * [ symbol | numeric value | integrated unit selector ]
 */
export function PhysicalQuantityInput({
  id,
  symbol,
  value,
  unit,
  units,
  placeholder = "0",
  ariaLabel,
  onValueChange,
  onUnitChange,
}: PhysicalQuantityInputProps) {
  const hasUnitSelect = Boolean(units && units.length > 0 && onUnitChange);

  return (
    <div className="inline-flex h-10 min-w-[148px] max-w-full items-stretch overflow-hidden rounded-[10px] border border-[#E2E8E5] bg-white shadow-[0_1px_2px_rgba(55,68,76,0.04)] transition-all focus-within:border-[#00A84E] focus-within:ring-2 focus-within:ring-[#00A84E]/15">
      <label
        htmlFor={id}
        className="flex shrink-0 items-center border-r border-[#E2E8E5] bg-[#F0F5F2] px-3 font-sans text-xs font-semibold text-[#37444C]"
      >
        {symbol}
      </label>

      <input
        id={id}
        type="text"
        value={value}
        placeholder={placeholder}
        aria-label={ariaLabel ?? symbol}
        onChange={(e) => onValueChange(e.target.value)}
        className="w-20 min-w-[52px] flex-1 bg-white px-2.5 font-mono text-sm text-[#2D3940] placeholder:text-[#8A99A2] focus:outline-none"
      />

      {hasUnitSelect ? (
        <select
          aria-label={`${ariaLabel ?? symbol} unit`}
          value={unit}
          onChange={(e) => onUnitChange?.(e.target.value)}
          className="shrink-0 cursor-pointer border-l border-[#E2E8E5] bg-[#F7FAF8] px-2 font-mono text-xs font-medium text-[#007F3B] transition-colors hover:bg-[#E6F7EE] focus:outline-none"
        >
          {units!.map((u) => (
            <option key={u.latex} value={u.latex}>
              {u.label}
            </option>
          ))}
        </select>
      ) : unit ? (
        <span className="flex shrink-0 items-center border-l border-[#E2E8E5] bg-[#F7FAF8] px-2.5 font-mono text-xs text-[#5E6E77]">
          {unit}
        </span>
      ) : null}
    </div>
  );
}
