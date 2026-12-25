"use client";

import { LocaleSwitcher } from "@/components/layout/LocaleSwitcher";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { Sigma } from "lucide-react";

interface NavbarProps {
  locale: ClientLocale;
}

export function Navbar({ locale }: NavbarProps) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
            <Sigma className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-slate-900">
              {translate(locale, "ui.app.title")}
            </div>
            <div className="text-xs text-slate-500">
              {translate(locale, "ui.app.subtitle")}
            </div>
          </div>
        </div>
        <LocaleSwitcher locale={locale} />
      </div>
    </header>
  );
}
