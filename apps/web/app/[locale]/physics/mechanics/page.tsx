import { MechanicsView } from "@/components/physics/MechanicsView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsMechanicsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <MechanicsView locale={safeLocale} />;
}
