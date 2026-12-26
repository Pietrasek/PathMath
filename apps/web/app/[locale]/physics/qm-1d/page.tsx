import { Quantum1DView } from "@/components/physics/Quantum1DView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsQuantum1DPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <Quantum1DView locale={safeLocale} />;
}
