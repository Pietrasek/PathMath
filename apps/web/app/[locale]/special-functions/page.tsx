import { SpecialFunctionsView } from "@/components/special/SpecialFunctionsView";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function SpecialFunctionsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <SpecialFunctionsView locale={locale} />;
}
