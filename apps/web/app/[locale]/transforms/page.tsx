import { TransformsView } from "@/components/transforms/TransformsView";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function TransformsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <TransformsView locale={locale} />;
}
