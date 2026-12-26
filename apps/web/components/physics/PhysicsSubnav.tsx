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
    <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-2 px-4 pt-5">
      <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {translate(locale, "ui.physics.calc.nav_heading")}:
      </span>
      {LINKS.map((item) => {
        const isActive = item.id === active;
        return (
          <Link
            key={item.id}
            href={`/${locale}/${item.href}`}
            className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
              isActive
                ? "border-blue-600 bg-blue-50 text-blue-800"
                : "border-slate-200 bg-white text-slate-700 hover:border-blue-300"
            }`}
          >
            {translate(locale, item.labelKey)}
          </Link>
        );
      })}
    </nav>
  );
}
