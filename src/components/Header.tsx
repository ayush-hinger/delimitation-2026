"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { useView } from "./ViewProvider";
import { Segmented } from "./Segmented";
import type { Chamber, Rule } from "@/lib/states";

export function Header() {
  const t = useTranslations();
  const locale = useLocale();
  const pathname = usePathname();
  const { chamber, rule, setChamber, setRule } = useView();

  return (
    <header className="site">
      <div className="wrap">
        <div className="bar">
          <Link className="brand" href="/" aria-label={t("brand")}>
            <svg width="22" height="28" viewBox="0 0 22 28" aria-hidden="true">
              <rect x="1.5" y="1.5" width="19" height="25" rx="9.5" fill="none" stroke="currentColor" strokeWidth="2" />
              <rect x="9" y="5" width="4" height="12" rx="2" fill="var(--violet)" />
            </svg>
            <span>{t("brand")}</span>
          </Link>
          <nav className="links" aria-label="Sections">
            <Link href="/#states">{t("navStates")}</Link>
            <Link href="/#explore">{t("navExplore")}</Link>
            <Link href="/#perseat">{t("navPer")}</Link>
            <Link href="/#method">{t("navMethod")}</Link>
            <Link href="/#sources">{t("navSources")}</Link>
          </nav>
          <div className="lang" role="group" aria-label="Language">
            <Link href={pathname} locale="en" aria-current={locale === "en"} hrefLang="en">EN</Link>
            <Link href={pathname} locale="hi" aria-current={locale === "hi"} hrefLang="hi" lang="hi">हिं</Link>
          </div>
        </div>
        <div className="controls">
          <div className="ctl">
            <span className="eyebrow">{t("ctlChamber")}</span>
            <Segmented<Chamber>
              label={t("ctlChamber")}
              value={chamber}
              onChange={setChamber}
              options={[{ value: "ls", label: t("ls") }, { value: "vs", label: t("vs") }]}
            />
          </div>
          <div className="ctl">
            <span className="eyebrow">{t("ctlRule")}</span>
            <Segmented<Rule>
              label={t("ctlRule")}
              value={rule}
              onChange={setRule}
              options={[
                { value: "uniform", label: t("uniform") },
                { value: "pop", label: t("bypop"), disabled: chamber === "vs" },
              ]}
            />
          </div>
        </div>
      </div>
    </header>
  );
}
