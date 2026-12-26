import { ThermoView } from "@/components/physics/ThermoView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsThermoPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <ThermoView locale={safeLocale} />;
}
