"use client";

import { BrandLogo } from "@/components/layout/BrandLogo";
import { LocaleSwitcher } from "@/components/layout/LocaleSwitcher";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";
import { usePathname } from "next/navigation";

interface NavbarProps {
  locale: ClientLocale;
}

const NAV_LINKS: Array<{ slug: string; labelKey: string; matchPrefixes: string[] }> = [
  {
    slug: "integrals",
    labelKey: "ui.modes.group_calculus_1d",
    matchPrefixes: ["/limits", "/derivatives", "/integrals", "/series"],
  },
  {
    slug: "algebra",
    labelKey: "ui.modes.group_algebra_ode",
    matchPrefixes: ["/algebra", "/matrices", "/ode"],
  },
  {
    slug: "multivariable",
    labelKey: "ui.modes.multivariable",
    matchPrefixes: ["/multivariable"],
  },
  {
    slug: "transforms",
    labelKey: "ui.modes.transforms",
    matchPrefixes: ["/special-functions", "/transforms"],
  },
  {
    slug: "physics/formula-units",
    labelKey: "ui.modes.group_physics",
    matchPrefixes: ["/physics"],
  },
];

export function Navbar({ locale }: NavbarProps) {
  const pathname = usePathname() ?? "";

  return (
    <header className="sticky top-0 z-30 border-b border-[#E2E8E5] bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          href={`/${locale}`}
          className="shrink-0 transition-opacity hover:opacity-85"
        >
          <BrandLogo height={26} showWordmark />
        </Link>

        <nav
          aria-label={translate(locale, "ui.modes.heading")}
          className="hidden items-center gap-1 md:flex"
        >
          {NAV_LINKS.map((item) => {
            const href = `/${locale}/${item.slug}`;
            const active = item.matchPrefixes.some((p) => pathname.startsWith(`/${locale}${p}`));
            return (
              <Link
                key={item.slug}
                href={href}
                className={`whitespace-nowrap rounded-[8px] px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "bg-[#E6F7EE] text-[#007F3B]"
                    : "text-[#5E6E77] hover:bg-[#F0F5F2] hover:text-[#2D3940]"
                }`}
              >
                {translate(locale, item.labelKey)}
              </Link>
            );
          })}
        </nav>

        <div className="shrink-0">
          <LocaleSwitcher locale={locale} />
        </div>
      </div>
    </header>
  );
}
