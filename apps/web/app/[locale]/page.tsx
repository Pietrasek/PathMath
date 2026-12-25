import { SolverShell } from "@/components/SolverShell";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";

export default async function LocaleHomePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return <SolverShell locale={locale} />;
}
