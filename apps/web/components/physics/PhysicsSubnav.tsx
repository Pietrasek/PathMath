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
    <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-1.5 border-b border-[#E2E8E5] px-4 pt-5 pb-3 sm:px-6">
      <span className="mr-2 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#8A99A2]">
        {translate(locale, "ui.physics.calc.nav_heading")}
      </span>
      <div className="flex flex-wrap items-center gap-1">
        {LINKS.map((item) => {
          const isActive = item.id === active;
          return (
            <Link
              key={item.id}
              href={`/${locale}/${item.href}`}
              className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                isActive
                  ? "bg-[#E6F7EE] text-[#007F3B]"
                  : "text-[#5E6E77] hover:bg-[#F0F5F2] hover:text-[#2D3940]"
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
