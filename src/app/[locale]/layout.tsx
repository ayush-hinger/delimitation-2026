import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { notFound } from "next/navigation";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { routing } from "@/i18n/routing";
import { fontVars } from "../fonts";
import { Header } from "@/components/Header";
import { IllustrativeNotice } from "@/components/IllustrativeNotice";
import { Footer } from "@/components/Footer";
import { ViewProvider } from "@/components/ViewProvider";
import "../globals.css";

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale });
  return {
    title: { default: t("brand"), template: `%s · ${t("brand")}` },
    description: t("disclose"),
    alternates: { languages: { en: "/en", hi: "/hi" } },
    openGraph: { siteName: t("brand"), locale: locale === "hi" ? "hi_IN" : "en_IN", type: "website" },
  };
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F5F5F8" },
    { media: "(prefers-color-scheme: dark)", color: "#110F18" },
  ],
};

export default async function LocaleLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const t = await getTranslations();

  return (
    <html lang={locale} className={fontVars}>
      <body>
        <NextIntlClientProvider>
          <ViewProvider>
            <a className="skip" href="#main">{t("skip")}</a>
            <Header />
            <IllustrativeNotice />
            <main id="main">{children}</main>
            <Footer />
          </ViewProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
