"use client";

import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { AlertTriangle } from "lucide-react";

interface FallbackWarningBannerProps {
  locale: ClientLocale;
  warningKey?: string | null;
}

/** Explicit didactic banner shown when Decision 3A verified fallback is used. */
export function FallbackWarningBanner({ locale, warningKey }: FallbackWarningBannerProps) {
  const key = warningKey ?? "errors.fallback.steps_unavailable_verified";
  return (
    <div
      role="status"
      data-testid="fallback-warning-banner"
      className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      <span>{translate(locale, key)}</span>
    </div>
  );
}
