import { MatricesView } from "@/components/matrices/MatricesView";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function MatricesPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <MatricesView locale={locale} />;
}
