"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";

interface ModeEntry {
  id: string;
  labelKey: string;
  glyph: string;
  sample: string;
  href?: string;
}

interface ModeGroup {
  id: string;
  headingKey: string;
  items: ModeEntry[];
}

const MODE_GROUPS: ModeGroup[] = [
  {
    id: "calculus_1d",
    headingKey: "ui.modes.group_calculus_1d",
    items: [
      {
        id: "limits",
        labelKey: "ui.modes.limits",
        glyph: "lim",
        sample: "\\lim_{x \\to 0} \\frac{\\sin(x)}{x}",
        href: "limits",
      },
      {
        id: "derivatives",
        labelKey: "ui.modes.derivatives",
        glyph: "d/dx",
        sample: "\\frac{d}{dx} \\log_{10}(x^2 + 1)",
        href: "derivatives",
      },
      {
        id: "integrals",
        labelKey: "ui.modes.integrals",
        glyph: "∫",
        sample: "\\int_{0}^{1} 2x e^{x^2} \\, dx",
        href: "integrals",
      },
      {
        id: "series",
        labelKey: "ui.modes.series",
        glyph: "∑",
        sample: "\\sum_{n=1}^{\\infty} \\frac{1}{n^2}",
        href: "series",
      },
    ],
  },
  {
    id: "algebra_ode",
    headingKey: "ui.modes.group_algebra_ode",
    items: [
      {
        id: "algebra",
        labelKey: "ui.modes.algebra",
        glyph: "x²",
        sample: "x^2 - 5x + 6 = 0",
        href: "algebra",
      },
      {
        id: "matrices",
        labelKey: "ui.modes.matrices",
        glyph: "[A]",
        sample: "\\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}",
        href: "matrices",
      },
      {
        id: "ode",
        labelKey: "ui.modes.ode",
        glyph: "y′",
        sample: "y'' - 3y' + 2y = 0; y(0)=1, y'(0)=0",
        href: "ode",
      },
    ],
  },
  {
    id: "multivar",
    headingKey: "ui.modes.group_multivar",
    items: [
      {
        id: "multivariable",
        labelKey: "ui.modes.multivariable",
        glyph: "∂",
        sample: "\\nabla \\times \\langle y z, x z, x y^2 \\rangle",
        href: "multivariable",
      },
    ],
  },
  {
    id: "special_transforms",
    headingKey: "ui.modes.group_special_transforms",
    items: [
      {
        id: "special_functions",
        labelKey: "ui.modes.special_functions",
        glyph: "Γ",
        sample: "\\Gamma(-\\frac{1}{2})",
        href: "special-functions",
      },
      {
        id: "transforms",
        labelKey: "ui.modes.transforms",
        glyph: "ℱ",
        sample: "\\mathcal{F}\\{e^{-2|t|}\\}",
        href: "transforms",
      },
    ],
  },
  {
    id: "physics",
    headingKey: "ui.modes.group_physics",
    items: [
      {
        id: "physics",
        labelKey: "ui.modes.physics",
        glyph: "SI",
        sample: "E_k = \\frac{1}{2} m v^2; E_k = 2\\,\\mathrm{kJ}; m = 500\\,\\mathrm{g}",
        href: "physics/formula-units",
      },
      {
        id: "physics_vectors",
        labelKey: "ui.modes.physics_vectors",
        glyph: "∇²",
        sample: "\\nabla^2 (r^2 \\cos(\\theta))",
        href: "physics/vector-operators",
      },
      {
        id: "physics_mechanics",
        labelKey: "ui.modes.physics_mechanics",
        glyph: "F⃗",
        sample: "v_0 = 5\\,\\mathrm{m/s}; a = 2\\,\\mathrm{m/s^2}; t = 4\\,\\mathrm{s}",
        href: "physics/mechanics",
      },
      {
        id: "physics_thermo",
        labelKey: "ui.modes.physics_thermo",
        glyph: "ΔS",
        sample: "T_c = 27^\\circ\\mathrm{C}; T_h = 327^\\circ\\mathrm{C}",
        href: "physics/thermo",
      },
      {
        id: "physics_rlc",
        labelKey: "ui.modes.physics_rlc",
        glyph: "Ω",
        sample: "R = 100\\,\\mathrm{\\Omega}; L = 10\\,\\mathrm{mH}; C = 1\\,\\mathrm{\\mu F}; \\omega = 10000\\,\\mathrm{rad/s}",
        href: "physics/rlc",
      },
      {
        id: "physics_qm_1d",
        labelKey: "ui.modes.physics_qm_1d",
        glyph: "ψ",
        sample: "n = 1; L = 1\\,\\mathrm{nm}",
        href: "physics/qm-1d",
      },
    ],
  },
];

interface ModeCardsProps {
  locale: ClientLocale;
  selectedMode: string;
  onSelect: (mode: string, sample: string) => void;
}

/** Grouped topic navigation index with subtle math glyphs and origami emerald hover accent (Decision 7A). */
export function ModeCards({ locale, selectedMode, onSelect }: ModeCardsProps) {
  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#8A99A2]">
          {translate(locale, "ui.modes.heading")}
        </h2>
        <button
          type="button"
          onClick={() => onSelect("auto", "\\frac{2 + 4}{8}")}
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-all ${
            selectedMode === "auto"
              ? "border-[#B8E6CD] bg-[#E6F7EE] text-[#007F3B]"
              : "border-[#E2E8E5] bg-white text-[#5E6E77] hover:border-[#00A84E] hover:text-[#2D3940]"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              selectedMode === "auto" ? "bg-[#00A84E]" : "bg-[#CBD5CF]"
            }`}
            aria-hidden="true"
          />
          {translate(locale, "ui.modes.auto")}
        </button>
      </div>

      <div className="space-y-4">
        {MODE_GROUPS.map((group) => (
          <div key={group.id} className="space-y-2">
            <h3 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#5E6E77]">
              {translate(locale, group.headingKey)}
            </h3>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-4">
              {group.items.map((mode) => {
                const active = selectedMode === mode.id;
                const cls = `group relative flex items-center gap-2.5 overflow-hidden rounded-[10px] border px-3 py-2.5 text-left transition-all ${
                  active
                    ? "border-[#00A84E] bg-[#E6F7EE] text-[#007F3B]"
                    : "border-[#E2E8E5] bg-white text-[#2D3940] shadow-[0_1px_2px_rgba(55,68,76,0.03)] hover:border-[#B8E6CD] hover:bg-[#F3FBF6]"
                }`;
                const inner = (
                  <>
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[8px] bg-[#F0F5F2] font-mono text-xs font-semibold text-[#37444C] transition-colors group-hover:bg-[#E6F7EE] group-hover:text-[#007F3B]">
                      {mode.glyph}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-xs font-medium">
                      {translate(locale, mode.labelKey)}
                    </span>
                    <span
                      className="pointer-events-none absolute inset-x-0 bottom-0 h-[2px] origin-left scale-x-0 bg-[#00A84E] transition-transform duration-200 group-hover:scale-x-100"
                      aria-hidden="true"
                    />
                  </>
                );
                if (mode.href) {
                  return (
                    <Link key={mode.id} href={`/${locale}/${mode.href}`} className={cls}>
                      {inner}
                    </Link>
                  );
                }
                return (
                  <button
                    key={mode.id}
                    type="button"
                    onClick={() => onSelect(mode.id, mode.sample)}
                    className={cls}
                  >
                    {inner}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
