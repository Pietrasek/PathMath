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
      className="inline-flex items-center rounded-[8px] border border-[#E2E8E5] bg-[#F0F5F2] p-0.5 font-mono text-[11px] font-medium tracking-wider"
    >
      {(["pl", "en"] as const).map((target) => {
        const active = target === locale;
        return (
          <Link
            key={target}
            href={buildHref(target)}
            className={`rounded-[6px] px-2.5 py-1 uppercase transition-all ${
              active
                ? "bg-white text-[#007F3B] shadow-[0_1px_2px_rgba(55,68,76,0.08)]"
                : "text-[#5E6E77] hover:text-[#2D3940]"
            }`}
          >
            {target}
          </Link>
        );
      })}
    </nav>
  );
}
