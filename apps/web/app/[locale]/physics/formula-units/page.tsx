import { FormulaUnitsView } from "@/components/physics/FormulaUnitsView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsFormulaUnitsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <FormulaUnitsView locale={safeLocale} />;
}
