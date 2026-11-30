import { getTranslations } from "next-intl/server";

/**
 * Persistent disclosure shown on every page (rendered by the locale layout).
 * Do not remove or make dismissable: every modelled output must be labelled illustrative.
 */
export async function IllustrativeNotice() {
  const t = await getTranslations();
  return (
    <div className="disclose" role="note">
      <div className="wrap">
        <span className="pill">{t("simPill")}</span>
        <span>{t("disclose")}</span>
      </div>
    </div>
  );
}
