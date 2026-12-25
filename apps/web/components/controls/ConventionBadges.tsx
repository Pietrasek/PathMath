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
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white p-3">
      <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
        {translate(locale, "ui.conventions.heading")}
      </span>

      <button
        type="button"
        onClick={toggleLogBase}
        data-testid="log-base-badge"
        title={translate(locale, "conventions.switch_log_base")}
        className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-800 hover:bg-indigo-100"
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
        className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700"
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
        className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700"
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
        className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
      >
        {translate(locale, `conventions.imaginary.${conventions.imaginary_unit}`)}
      </button>
    </div>
  );
}
