"use client";

import { KatexMath } from "@/components/steps/KatexMath";
import { getMessageTemplate } from "@/lib/i18n";
import { buildRichMessageSegments, parseMathText } from "@/lib/rich-math";
import type { ClientLocale } from "@shared/generated";
import { useMemo } from "react";

interface RichMathTextProps {
  text?: string;
  locale?: ClientLocale;
  messageKey?: string;
  params?: Record<string, unknown>;
  className?: string;
}

/**
 * Renders prose mixed with inline KaTeX formulas — supports `$...$`, `\(...\)`,
 * undelimited LaTeX fragments, and structured `explanation_params` interpolation.
 */
export function RichMathText({
  text,
  locale,
  messageKey,
  params,
  className,
}: RichMathTextProps) {
  const segments = useMemo(() => {
    if (locale && messageKey) {
      const template = getMessageTemplate(locale, messageKey);
      return buildRichMessageSegments(template, params);
    }
    return parseMathText(text ?? "");
  }, [locale, messageKey, params, text]);

  return (
    <span className={className}>
      {segments.map((seg, idx) =>
        seg.type === "math" ? (
          <KatexMath key={`m-${idx}`} latex={seg.content} className="inline-math" />
        ) : (
          <span key={`t-${idx}`}>{seg.content}</span>
        ),
      )}
    </span>
  );
}
