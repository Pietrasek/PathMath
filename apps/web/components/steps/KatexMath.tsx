"use client";

import { KATEX_MACROS } from "@/lib/katex-macros";
import katex from "katex";
import { useMemo } from "react";

interface KatexMathProps {
  latex: string;
  displayMode?: boolean;
  className?: string;
}

/** Synchronous zero-CLS KaTeX renderer using central physics/vector macro map. */
export function KatexMath({ latex, displayMode = false, className }: KatexMathProps) {
  const html = useMemo(() => {
    try {
      return katex.renderToString(latex, {
        displayMode,
        throwOnError: false,
        strict: false,
        macros: KATEX_MACROS,
      });
    } catch {
      return latex;
    }
  }, [latex, displayMode]);

  return (
    <span
      className={className}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
