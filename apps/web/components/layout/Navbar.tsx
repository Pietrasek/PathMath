"use client";

import { LocaleSwitcher } from "@/components/layout/LocaleSwitcher";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import Link from "next/link";
import { usePathname } from "next/navigation";

interface NavbarProps {
  locale: ClientLocale;
}

const NAV_LINKS: Array<{ slug: string; labelKey: string }> = [
  { slug: "algebra", labelKey: "ui.modes.algebra" },
  { slug: "integrals", labelKey: "ui.modes.integrals" },
  { slug: "multivariable", labelKey: "ui.modes.multivariable" },
  { slug: "special-functions", labelKey: "ui.modes.special_functions" },
  { slug: "transforms", labelKey: "ui.modes.transforms" },
  { slug: "physics/formula-units", labelKey: "ui.modes.physics" },
];

export function Navbar({ locale }: NavbarProps) {
  const pathname = usePathname() ?? "";

  return (
    <header className="border-b border-[#222A25] bg-[#0B0D0C]">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          href={`/${locale}`}
          className="group flex shrink-0 items-baseline gap-0.5 font-serif text-lg font-medium tracking-[-0.025em] text-[#ECEEEB] transition-colors hover:text-[#FFFFFF]"
        >
          <span>{translate(locale, "ui.app.title")}</span>
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#4E9F6E]" aria-hidden="true" />
        </Link>

        <nav
          aria-label={translate(locale, "ui.modes.heading")}
          className="hidden items-center gap-5 md:flex"
        >
          {NAV_LINKS.map((item) => {
            const href = `/${locale}/${item.slug}`;
            const isPhysics = item.slug.startsWith("physics/");
            const active = isPhysics
              ? pathname.startsWith(`/${locale}/physics`)
              : pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={item.slug}
                href={href}
                className={`whitespace-nowrap text-xs tracking-wide transition-colors ${
                  active
                    ? "text-[#9BC7AA]"
                    : "text-[#8E9B92] hover:text-[#ECEEEB]"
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
