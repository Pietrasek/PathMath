"use client";

import type { ClientLocale } from "@shared/generated";
import Link from "next/link";
import { usePathname } from "next/navigation";

interface LocaleSwitcherProps {
  locale: ClientLocale;
}

export function LocaleSwitcher({ locale }: LocaleSwitcherProps) {
  const pathname = usePathname();

  const buildHref = (target: ClientLocale) => {
    if (!pathname) return `/${target}`;
    const segments = pathname.split("/");
    if (segments[1] === "pl" || segments[1] === "en") {
      segments[1] = target;
      return segments.join("/") || `/${target}`;
    }
    return `/${target}`;
  };

  return (
    <nav
      aria-label="Language switcher"
      className="inline-flex items-center rounded-[4px] border border-[#222A25] bg-[#111513] p-0.5 font-mono text-[11px] tracking-wider"
    >
      {(["pl", "en"] as const).map((target) => {
        const active = target === locale;
        return (
          <Link
            key={target}
            href={buildHref(target)}
            className={`rounded-[3px] px-2 py-0.5 uppercase transition-colors ${
              active
                ? "bg-[#16271E] text-[#9BC7AA]"
                : "text-[#5D6B62] hover:text-[#ECEEEB]"
            }`}
          >
            {target}
          </Link>
        );
      })}
    </nav>
  );
}
