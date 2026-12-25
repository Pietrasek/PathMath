import { SolverShell } from "@/components/SolverShell";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function LimitsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return (
    <SolverShell
      locale={locale}
      initialModule="calculus_1d"
      initialOperation="limit"
      initialLatex="\\lim_{x \\to 2} \\frac{x^2 - 4}{x - 2}"
      pageHeadingKey="ui.page.limits.heading"
      pageSubtitleKey="ui.page.limits.subtitle"
      operations={[
        { value: "limit", labelKey: "ui.op.limit" },
        { value: "limit_taylor", labelKey: "ui.op.limit_taylor" },
      ]}
      examples={[
        { label: "(x²-4)/(x-2)", latex: "\\lim_{x \\to 2} \\frac{x^2 - 4}{x - 2}", operation: "limit" },
        { label: "sin(3x)/x", latex: "\\lim_{x \\to 0} \\frac{\\sin(3x)}{x}", operation: "limit" },
        {
          label: "(e^{2x}-1-2x)/x²",
          latex: "\\lim_{x \\to 0} \\frac{e^{2x} - 1 - 2x}{x^2}",
          operation: "limit",
        },
        {
          label: "(1 + 1/x)^x",
          latex: "\\lim_{x \\to \\infty} \\left(1 + \\frac{1}{x}\\right)^x",
          operation: "limit",
        },
        {
          label: "log₁₀(1+x)/x",
          latex: "\\lim_{x \\to 0} \\frac{\\log_{10}(1 + x)}{x}",
          operation: "limit",
        },
        {
          label: "(sin x - x)/x³ [Taylor]",
          latex: "\\lim_{x \\to 0} \\frac{\\sin(x) - x}{x^3}",
          operation: "limit_taylor",
        },
      ]}
    />
  );
}
