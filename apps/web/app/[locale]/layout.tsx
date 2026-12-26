import { Navbar } from "@/components/layout/Navbar";
import { isSupportedLocale } from "@/lib/i18n";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

export default async function LocaleLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isSupportedLocale(locale)) {
    notFound();
  }

  return (
    <div lang={locale} className="min-h-screen bg-[#0B0D0C] text-[#ECEEEB]">
      <Navbar locale={locale} />
      {children}
    </div>
  );
}
