import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { routing } from "@/i18n/routing";
import { Link } from "@/i18n/navigation";
import { BY_CODE, STATES, stateName } from "@/lib/states";
import { uniformSeats } from "@/lib/model";
import { Explorer } from "@/components/Explorer";
import { Sources } from "@/components/Sources";

type Params = Promise<{ locale: string; code: string }>;

/** One static page per state and language, so each state has a shareable URL (and later an OG image). */
export function generateStaticParams() {
  return routing.locales.flatMap((locale) => STATES.map((s) => ({ locale, code: s.code.toLowerCase() })));
}
export const dynamicParams = false;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale, code } = await params;
  const s = BY_CODE[code.toUpperCase()];
  if (!s) return {};
  const t = await getTranslations({ locale });
  const name = stateName(s, locale);
  const description = t("stateDesc", { state: name, a: s.lokSabha, b: uniformSeats(s.lokSabha) });
  return {
    title: t("stateTitle", { state: name }),
    description,
    openGraph: { title: t("stateTitle", { state: name }), description },
    alternates: { languages: { en: `/en/state/${code}`, hi: `/hi/state/${code}` } },
  };
}

export default async function StatePage({ params }: { params: Params }) {
  const { locale, code } = await params;
  const s = BY_CODE[code.toUpperCase()];
  if (!s) notFound();
  setRequestLocale(locale);
  const t = await getTranslations();
  const name = stateName(s, locale);
  return (
    <>
      <section className="hero">
        <div className="wrap" style={{ display: "block", paddingBlock: "40px 8px" }}>
          <p className="eyebrow">{t("exEyebrow")}</p>
          <h1 style={{ marginTop: 12 }}>{name}</h1>
          <p className="lede">{t("stateDesc", { state: name, a: s.lokSabha, b: uniformSeats(s.lokSabha) })}</p>
          <Link className="back" href="/">{t("backHome")}</Link>
        </div>
      </section>
      <Explorer />
      <Sources />
    </>
  );
}
