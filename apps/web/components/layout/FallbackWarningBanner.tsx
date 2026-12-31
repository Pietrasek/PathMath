"use client";

import { RichMathText } from "@/components/steps/RichMathText";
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
      className="flex items-start gap-2.5 rounded-[10px] border border-[#F3DFBA] border-l-[3px] border-l-[#D9822B] bg-[#FEF9EF] px-4 py-3 text-sm text-[#8F5312]"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D9822B]" />
      <RichMathText locale={locale} messageKey={key} />
    </div>
  );
}
