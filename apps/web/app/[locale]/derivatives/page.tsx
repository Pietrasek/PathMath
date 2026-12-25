import { SolverShell } from "@/components/SolverShell";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function DerivativesPage({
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
      initialOperation="derivative"
      initialLatex="\\frac{d}{dx} \\log_{10}(x^2 + 1)"
      pageHeadingKey="ui.page.derivatives.heading"
      pageSubtitleKey="ui.page.derivatives.subtitle"
      operations={[
        { value: "derivative", labelKey: "ui.op.derivative" },
        { value: "implicit_derivative", labelKey: "ui.op.implicit_derivative" },
      ]}
      examples={[
        {
          label: "d/dx log₁₀(x²+1)",
          latex: "\\frac{d}{dx} \\log_{10}(x^2 + 1)",
          operation: "derivative",
        },
        {
          label: "d/dx log(x) [log₁₀]",
          latex: "\\frac{d}{dx} \\log(x)",
          operation: "derivative",
          conventions: { log_base: "log10" },
        },
        { label: "d/dx x^x", latex: "\\frac{d}{dx} x^x", operation: "derivative" },
        {
          label: "d/dx (x²·sin(x))",
          latex: "\\frac{d}{dx} (x^2 \\sin(x))",
          operation: "derivative",
        },
        {
          label: "d²/dx² sin(2x)",
          latex: "\\frac{d^2}{dx^2} \\sin(2x)",
          operation: "derivative",
        },
        {
          label: "x² + y² = 1 [implicit]",
          latex: "x^2 + y^2 = 1",
          operation: "implicit_derivative",
        },
      ]}
    />
  );
}
