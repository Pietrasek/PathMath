"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";

const LINKS: Array<{ id: string; href: string; labelKey: string }> = [
  { id: "formula-units", href: "physics/formula-units", labelKey: "ui.modes.physics" },
  { id: "vector-operators", href: "physics/vector-operators", labelKey: "ui.modes.physics_vectors" },
  { id: "mechanics", href: "physics/mechanics", labelKey: "ui.modes.physics_mechanics" },
  { id: "thermo", href: "physics/thermo", labelKey: "ui.modes.physics_thermo" },
  { id: "rlc", href: "physics/rlc", labelKey: "ui.modes.physics_rlc" },
  { id: "qm-1d", href: "physics/qm-1d", labelKey: "ui.modes.physics_qm_1d" },
];

export function PhysicsSubnav({ locale, active }: { locale: ClientLocale; active: string }) {
  return (
    <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-5 gap-y-2 border-b border-[#222A25] px-4 pt-5 pb-3 sm:px-6">
      <span className="font-mono text-[11px] uppercase tracking-[0.12em] text-[#5D6B62]">
        {translate(locale, "ui.physics.calc.nav_heading")}
      </span>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
        {LINKS.map((item) => {
          const isActive = item.id === active;
          return (
            <Link
              key={item.id}
              href={`/${locale}/${item.href}`}
              className={`border-b pb-0.5 text-xs transition-colors ${
                isActive
                  ? "border-[#4E9F6E] font-medium text-[#ECEEEB]"
                  : "border-transparent text-[#8E9B92] hover:border-[#313E36] hover:text-[#ECEEEB]"
              }`}
            >
              {translate(locale, item.labelKey)}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
