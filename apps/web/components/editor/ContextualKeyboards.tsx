"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useState } from "react";

interface KeyItem {
  label: string;
  snippet: string;
}

type TabKey = "algebra" | "calculus" | "special" | "physics";

const KEYBOARD_GROUPS: Record<TabKey, KeyItem[]> = {
  algebra: [
    { label: "a/b", snippet: "\\frac{#?}{#?}" },
    { label: "x²", snippet: "^{2}" },
    { label: "√x", snippet: "\\sqrt{#?}" },
    { label: "ⁿ√x", snippet: "\\sqrt[#?]{#?}" },
    { label: "·", snippet: "\\cdot " },
    { label: "π", snippet: "\\pi " },
    { label: "ln(x)", snippet: "\\ln(#?)" },
    { label: "log(x)", snippet: "\\log(#?)" },
    { label: "log₁₀", snippet: "\\log_{10}(#?)" },
    { label: "[2×2]", snippet: "\\begin{bmatrix} a & b \\\\ c & d \\end{bmatrix}" },
  ],
  calculus: [
    { label: "∫", snippet: "\\int #? \\, dx" },
    { label: "∫ₐᵇ", snippet: "\\int_{0}^{\\infty} #? \\, dx" },
    { label: "d/dx", snippet: "\\frac{d}{dx} #?" },
    { label: "∂/∂x", snippet: "\\frac{\\partial}{\\partial x} #?" },
    { label: "lim", snippet: "\\lim_{x \\to 0} #?" },
    { label: "∇f", snippet: "\\nabla f" },
    { label: "∇·F", snippet: "\\nabla \\cdot \\vec{F}" },
    { label: "∇×F", snippet: "\\nabla \\times \\vec{F}" },
    { label: "∞", snippet: "\\infty " },
    { label: "F⃗", snippet: "\\vec{F}" },
  ],
  special: [
    { label: "Γ(z)", snippet: "\\Gamma(#?)" },
    { label: "B(x,y)", snippet: "B(#?, #?)" },
    { label: "Jᵥ(x)", snippet: "J_{\\nu}(x)" },
    { label: "erf(x)", snippet: "\\operatorname{erf}(#?)" },
    { label: "erfc(x)", snippet: "\\operatorname{erfc}(#?)" },
    { label: "ζ(s)", snippet: "\\zeta(#?)" },
    { label: "ℱ{f}", snippet: "\\mathcal{F}\\{#?\\}" },
    { label: "ℒ{f}", snippet: "\\mathcal{L}\\{#?\\}" },
    { label: "𝒵{x}", snippet: "\\mathcal{Z}\\{#?\\}" },
    { label: "ℱ⁻¹", snippet: "\\mathcal{F}^{-1}\\{#?\\}" },
  ],
  physics: [
    { label: "ħ", snippet: "\\hbar " },
    { label: "ω", snippet: "\\omega " },
    { label: "θ", snippet: "\\theta " },
    { label: "φ", snippet: "\\phi " },
    { label: "m/s", snippet: "\\,\\mathrm{m/s}" },
    { label: "m/s²", snippet: "\\,\\mathrm{m/s^2}" },
    { label: "kg", snippet: "\\,\\mathrm{kg}" },
    { label: "kJ", snippet: "\\,\\mathrm{kJ}" },
    { label: "J", snippet: "\\,\\mathrm{J}" },
    { label: "Ω", snippet: "\\,\\mathrm{Ohm}" },
  ],
};

const TAB_LABEL_KEYS: Record<TabKey, string> = {
  algebra: "ui.keyboard.tab_algebra",
  calculus: "ui.keyboard.tab_calculus",
  special: "ui.keyboard.tab_special",
  physics: "ui.keyboard.tab_physics",
};

interface ContextualKeyboardsProps {
  locale: ClientLocale;
  onInsert: (snippet: string) => void;
}

export function ContextualKeyboards({ locale, onInsert }: ContextualKeyboardsProps) {
  const [activeTab, setActiveTab] = useState<TabKey>("algebra");

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="mb-2 flex flex-wrap items-center gap-1 border-b border-slate-100 pb-2">
        <span className="mr-2 text-xs font-medium uppercase tracking-wide text-slate-500">
          {translate(locale, "ui.keyboard.heading")}
        </span>
        {(Object.keys(KEYBOARD_GROUPS) as TabKey[]).map((tab) => {
          const isActive = activeTab === tab;
          return (
            <button
              key={tab}
              type="button"
              onClick={() => setActiveTab(tab)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                isActive
                  ? "bg-blue-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {translate(locale, TAB_LABEL_KEYS[tab])}
            </button>
          );
        })}
      </div>
      <div className="flex flex-wrap gap-1.5">
        {KEYBOARD_GROUPS[activeTab].map((item) => (
          <button
            key={item.label}
            type="button"
            onClick={() => onInsert(item.snippet)}
            className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-xs text-slate-800 hover:border-blue-400 hover:bg-blue-50"
          >
            {item.label}
          </button>
        ))}
      </div>
    </div>
  );
}
