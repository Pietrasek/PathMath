import { VectorOperatorsView } from "@/components/physics/VectorOperatorsView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsVectorOperatorsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <VectorOperatorsView locale={safeLocale} />;
}
