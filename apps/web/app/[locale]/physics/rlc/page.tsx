import { RlcView } from "@/components/physics/RlcView";
import type { ClientLocale } from "@shared/generated";

export default async function PhysicsRlcPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const safeLocale: ClientLocale = locale === "en" ? "en" : "pl";
  return <RlcView locale={safeLocale} />;
}
