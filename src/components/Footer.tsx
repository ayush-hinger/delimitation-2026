import { getTranslations } from "next-intl/server";

export async function Footer() {
  const t = await getTranslations();
  return (
    <footer>
      <div className="wrap">
        <p><strong>{t("brand")}</strong></p>
        <p>{t("foot")}</p>
      </div>
    </footer>
  );
}
