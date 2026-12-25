import { MultivariableView } from "@/components/multivar/MultivariableView";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function MultivariablePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <MultivariableView locale={locale} />;
}
