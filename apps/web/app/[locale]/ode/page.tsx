import { OdeView } from "@/components/ode/OdeView";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function OdePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <OdeView locale={locale} />;
}
