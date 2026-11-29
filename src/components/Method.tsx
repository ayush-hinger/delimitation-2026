import { getTranslations } from "next-intl/server";

export async function Method() {
  const t = await getTranslations();
  const steps = [1, 2, 3, 4] as const;
  return (
    <section className="block" id="method">
      <div className="wrap">
        <div className="sec-head">
          <p className="eyebrow">{t("mEyebrow")}</p>
          <h2>{t("mH")}</h2>
        </div>
        <ol className="steps">
          {steps.map((n) => (
            <li key={n}>
              <h3>{t(`s${n}h`)}</h3>
              <p>{t(`s${n}p`)}</p>
            </li>
          ))}
        </ol>
        <p className="context">{t("ctx")}</p>
      </div>
    </section>
  );
}
