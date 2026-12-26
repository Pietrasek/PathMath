"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";

const MODES: Array<{ id: string; labelKey: string; sample: string; href?: string }> = [
  { id: "auto", labelKey: "ui.modes.auto", sample: "\\frac{2 + 4}{8}" },
  { id: "algebra", labelKey: "ui.modes.algebra", sample: "x^2 - 5x + 6 = 0", href: "algebra" },
  {
    id: "limits",
    labelKey: "ui.modes.limits",
    sample: "\\lim_{x \\to 0} \\frac{\\sin(x)}{x}",
    href: "limits",
  },
  {
    id: "derivatives",
    labelKey: "ui.modes.derivatives",
    sample: "\\frac{d}{dx} \\log_{10}(x^2 + 1)",
    href: "derivatives",
  },
  {
    id: "integrals",
    labelKey: "ui.modes.integrals",
    sample: "\\int_{0}^{1} 2x e^{x^2} \\, dx",
    href: "integrals",
  },
  { id: "ode", labelKey: "ui.modes.ode", sample: "y' + y = 0", href: "ode" },
  {
    id: "matrices",
    labelKey: "ui.modes.matrices",
    sample: "\\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}",
    href: "matrices",
  },
  {
    id: "series",
    labelKey: "ui.modes.series",
    sample: "\\sum_{n=1}^{\\infty} \\frac{1}{n^2}",
    href: "series",
  },
  {
    id: "multivariable",
    labelKey: "ui.modes.multivariable",
    sample: "\\nabla \\times \\langle y z, x z, x y^2 \\rangle",
    href: "multivariable",
  },
  {
    id: "special_functions",
    labelKey: "ui.modes.special_functions",
    sample: "\\Gamma(-\\frac{1}{2})",
    href: "special-functions",
  },
  {
    id: "transforms",
    labelKey: "ui.modes.transforms",
    sample: "\\mathcal{F}\\{e^{-2|t|}\\}",
    href: "transforms",
  },
  {
    id: "physics",
    labelKey: "ui.modes.physics",
    sample: "E_k = \\frac{1}{2} m v^2; E_k = 2\\,\\mathrm{kJ}; m = 500\\,\\mathrm{g}",
    href: "physics/formula-units",
  },
  {
    id: "physics_vectors",
    labelKey: "ui.modes.physics_vectors",
    sample: "\\nabla^2 (r^2 \\cos(\\theta))",
    href: "physics/vector-operators",
  },
  {
    id: "physics_mechanics",
    labelKey: "ui.modes.physics_mechanics",
    sample: "v_0 = 5\\,\\mathrm{m/s}; a = 2\\,\\mathrm{m/s^2}; t = 4\\,\\mathrm{s}",
    href: "physics/mechanics",
  },
  {
    id: "physics_thermo",
    labelKey: "ui.modes.physics_thermo",
    sample: "T_c = 27^\\circ\\mathrm{C}; T_h = 327^\\circ\\mathrm{C}",
    href: "physics/thermo",
  },
  {
    id: "physics_rlc",
    labelKey: "ui.modes.physics_rlc",
    sample: "R = 100\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}; \\omega = 10000\\,\\mathrm{rad/s}",
    href: "physics/rlc",
  },
  {
    id: "physics_qm_1d",
    labelKey: "ui.modes.physics_qm_1d",
    sample: "n = 1; L = 1\\,\\mathrm{nm}",
    href: "physics/qm-1d",
  },
];

interface ModeCardsProps {
  locale: ClientLocale;
  selectedMode: string;
  onSelect: (mode: string, sample: string) => void;
}

/** Hybrid topic mode selector + auto-detect bar (Decision 7A). */
export function ModeCards({ locale, selectedMode, onSelect }: ModeCardsProps) {
  return (
    <section className="space-y-3">
      <div className="flex items-baseline justify-between gap-2 border-b border-[#222A25] pb-2">
        <h2 className="font-mono text-[11px] uppercase tracking-[0.14em] text-[#5D6B62]">
          {translate(locale, "ui.modes.heading")}
        </h2>
      </div>
      <div className="grid grid-cols-2 gap-px border border-[#222A25] bg-[#222A25] sm:grid-cols-3 md:grid-cols-4">
        {MODES.map((mode) => {
          const active = selectedMode === mode.id;
          const classes = `flex items-center justify-between px-3.5 py-2.5 text-left text-xs transition-colors ${
            active
              ? "bg-[#16271E] font-medium text-[#9BC7AA]"
              : "bg-[#111513] text-[#B6C2BA] hover:bg-[#161B18] hover:text-[#ECEEEB]"
          }`;
          if (mode.href) {
            return (
              <Link key={mode.id} href={`/${locale}/${mode.href}`} className={classes}>
                <span className="truncate">{translate(locale, mode.labelKey)}</span>
                <span className="ml-2 font-mono text-[10px] text-[#5D6B62]" aria-hidden="true">
                  →
                </span>
              </Link>
            );
          }
          return (
            <button
              key={mode.id}
              type="button"
              onClick={() => onSelect(mode.id, mode.sample)}
              className={classes}
            >
              <span className="truncate">{translate(locale, mode.labelKey)}</span>
              {active && (
                <span
                  className="ml-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#4E9F6E]"
                  aria-hidden="true"
                />
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
