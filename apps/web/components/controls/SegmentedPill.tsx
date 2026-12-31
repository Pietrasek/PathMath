"use client";

export interface SegmentedPillOption<T extends string> {
  value: T;
  label: string;
  testId?: string;
}

interface SegmentedPillProps<T extends string> {
  options: Array<SegmentedPillOption<T>>;
  value: T;
  onChange: (next: T) => void;
  ariaLabel?: string;
  size?: "sm" | "md";
  className?: string;
}

/** Soft light segmented pill switch matching the Origami Path palette. */
export function SegmentedPill<T extends string>({
  options,
  value,
  onChange,
  ariaLabel,
  size = "md",
  className = "",
}: SegmentedPillProps<T>) {
  const pad = size === "sm" ? "px-2.5 py-1 text-[11px]" : "px-3 py-1.5 text-xs";

  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={`inline-flex flex-wrap items-center gap-0.5 rounded-[10px] border border-[#E2E8E5] bg-[#F0F5F2] p-0.5 ${className}`}
    >
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            data-testid={opt.testId}
            aria-pressed={active}
            onClick={() => onChange(opt.value)}
            className={`rounded-[8px] font-medium transition-all ${pad} ${
              active
                ? "bg-white text-[#007F3B] shadow-[0_1px_2px_rgba(55,68,76,0.08)]"
                : "text-[#5E6E77] hover:text-[#2D3940]"
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
