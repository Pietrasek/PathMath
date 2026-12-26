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

/** Explicit notation badges with one-click \log=\ln <-> \log_10 toggle (Decision 1A). */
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
    <div className="space-y-2">
      <div className="font-mono text-[10px] uppercase tracking-[0.12em] text-[#5D6B62]">
        {translate(locale, "ui.conventions.heading")}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={toggleLogBase}
          data-testid="log-base-badge"
          title={translate(locale, "conventions.switch_log_base")}
          className="inline-flex items-center gap-1.5 rounded-[3px] border border-[#2A4A37] bg-[#16271E] px-2.5 py-1 font-mono text-[11px] text-[#9BC7AA] transition-colors hover:border-[#4E9F6E] hover:text-[#ECEEEB]"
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
          className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 text-[11px] text-[#B6C2BA] transition-colors hover:border-[#313E36]"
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
          className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-1 text-[11px] text-[#B6C2BA] transition-colors hover:border-[#313E36]"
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
          className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2.5 py-1 font-mono text-[11px] text-[#B6C2BA] transition-colors hover:border-[#313E36] hover:text-[#9BC7AA]"
        >
          {translate(locale, `conventions.imaginary.${conventions.imaginary_unit}`)}
        </button>
      </div>
    </div>
  );
}
