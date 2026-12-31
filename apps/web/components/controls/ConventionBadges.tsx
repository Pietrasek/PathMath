"use client";

import { translate } from "@/lib/i18n";
import type {
  ClientLocale,
  ConventionProfile,
  FourierConvention,
  ImaginaryUnit,
  SphericalConvention,
} from "@shared/generated";
import { ArrowLeftRight } from "lucide-react";

interface ConventionBadgesProps {
  locale: ClientLocale;
  conventions: ConventionProfile;
  onChange: (next: ConventionProfile) => void;
}

/** Light inline notation & convention control panel (Decision 1A). */
export function ConventionBadges({
  locale,
  conventions,
  onChange,
}: ConventionBadgesProps) {
  const toggleLogBase = () => {
    onChange({
      ...conventions,
      log_base: conventions.log_base === "ln" ? "log10" : "ln",
    });
  };

  return (
    <div className="space-y-2.5 rounded-[10px] border border-[#E2E8E5] bg-[#F7FAF8] p-3">
      <div className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
        {translate(locale, "ui.conventions.heading")}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={toggleLogBase}
          title={translate(locale, "conventions.switch_log_base")}
          className="inline-flex items-center gap-1.5 rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-3 py-1 font-mono text-[11px] font-medium text-[#007F3B] transition-colors hover:border-[#00A84E]"
        >
          <span>{conventions.log_base === "ln" ? "log(x) = ln(x)" : "log(x) = log₁₀(x)"}</span>
          <ArrowLeftRight className="h-3 w-3" />
        </button>

        <select
          aria-label="Fourier convention"
          value={conventions.fourier}
          onChange={(e) =>
            onChange({ ...conventions, fourier: e.target.value as FourierConvention })
          }
          className="rounded-full border border-[#E2E8E5] bg-white px-3 py-1 text-[11px] font-medium text-[#37444C] transition-colors hover:border-[#00A84E]"
        >
          <option value="physics_angular">
            {translate(locale, "conventions.fourier.physics_angular")}
          </option>
          <option value="math_unitary">
            {translate(locale, "conventions.fourier.math_unitary")}
          </option>
          <option value="engineering_freq">
            {translate(locale, "conventions.fourier.engineering_freq")}
          </option>
        </select>

        <select
          aria-label="Spherical convention"
          value={conventions.spherical}
          onChange={(e) =>
            onChange({ ...conventions, spherical: e.target.value as SphericalConvention })
          }
          className="rounded-full border border-[#E2E8E5] bg-white px-3 py-1 text-[11px] font-medium text-[#37444C] transition-colors hover:border-[#00A84E]"
        >
          <option value="iso_physics">
            {translate(locale, "conventions.spherical.iso_physics")}
          </option>
          <option value="math_us">{translate(locale, "conventions.spherical.math_us")}</option>
        </select>

        <button
          type="button"
          onClick={() =>
            onChange({
              ...conventions,
              imaginary_unit: (conventions.imaginary_unit === "i" ? "j" : "i") as ImaginaryUnit,
            })
          }
          className="rounded-full border border-[#E2E8E5] bg-white px-3 py-1 font-mono text-[11px] font-medium text-[#37444C] transition-colors hover:border-[#00A84E] hover:text-[#007F3B]"
        >
          {translate(locale, `conventions.imaginary.${conventions.imaginary_unit}`)}
        </button>
      </div>
    </div>
  );
}
