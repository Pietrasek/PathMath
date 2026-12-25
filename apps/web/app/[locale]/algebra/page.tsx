import { SolverShell } from "@/components/SolverShell";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function AlgebraPage({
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
      initialModule="algebra"
      initialOperation="auto"
      initialLatex="x^2 - 5x + 6 = 0"
      pageHeadingKey="ui.page.algebra.heading"
      pageSubtitleKey="ui.page.algebra.subtitle"
      operations={[
        { value: "auto", labelKey: "ui.op.auto" },
        { value: "evaluate", labelKey: "ui.op.evaluate" },
        { value: "expand", labelKey: "ui.op.expand" },
        { value: "factor", labelKey: "ui.op.factor" },
        { value: "solve", labelKey: "ui.op.solve" },
        { value: "inequality", labelKey: "ui.op.inequality" },
      ]}
      examples={[
        { label: "x² - 5x + 6 = 0", latex: "x^2 - 5x + 6 = 0", operation: "solve" },
        { label: "(x + 3)²", latex: "(x + 3)^2", operation: "expand" },
        { label: "x² - 9 (factor)", latex: "x^2 - 9", operation: "factor" },
        { label: "1 / (√2 + 1)", latex: "\\frac{1}{\\sqrt{2} + 1}", operation: "evaluate" },
        { label: "-2x + 4 > 0", latex: "-2x + 4 > 0", operation: "inequality" },
        {
          label: "log(100) [log₁₀]",
          latex: "\\log(100)",
          operation: "evaluate",
          conventions: { log_base: "log10" },
        },
      ]}
    />
  );
}
