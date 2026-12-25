"use client";

import type { ClientLocale } from "@shared/generated";
import Link from "next/link";

interface LocaleSwitcherProps {
  locale: ClientLocale;
}

export function LocaleSwitcher({ locale }: LocaleSwitcherProps) {
  return (
    <nav aria-label="Language switcher" className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
      {(["pl", "en"] as const).map((target) => {
        const active = target === locale;
        return (
          <Link
            key={target}
            href={`/${target}`}
            className={`rounded-md px-2.5 py-1 text-xs font-semibold uppercase transition ${
              active
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {target}
          </Link>
        );
      })}
    </nav>
  );
}
