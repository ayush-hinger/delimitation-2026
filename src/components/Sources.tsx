import { getTranslations } from "next-intl/server";
import { DATA_AS_OF, SOURCES } from "@/lib/states";

/** Lists every source cited in data/states.json. Each number on the site must trace to one of these. */
export async function Sources() {
  const t = await getTranslations();
  return (
    <section className="block" id="sources">
      <div className="wrap">
        <div className="sec-head">
          <p className="eyebrow">{DATA_AS_OF}</p>
          <h2>{t("srcH")}</h2>
          <p>{t("srcP")}</p>
        </div>
        <div className="sources">
          {Object.entries(SOURCES).map(([id, s]) => (
            <div className="source" key={id} id={`src-${id}`}>
              <span className="st">{t("srcStatus")}: {s.status}</span>
              <a href={s.url} rel="noopener noreferrer" target="_blank">{s.title}</a>
              <p>{s.publisher}</p>
              {s.note && <p>{s.note}</p>}
            </div>
          ))}
          <div className="source" id="src-pipeline">
            <span className="st">{t("srcStatus")}: illustrative</span>
            <a href="https://github.com/ayush-hinger/delimitation-2026/blob/main/pipeline/METHOD.md" rel="noopener noreferrer" target="_blank">
              Haryana redistricting model: method, assumptions and limits
            </a>
            <p>GerryChain ReCom on Census 2011 village and town PCA; outlines from datta07/INDIAN-SHAPEFILES.</p>
          </div>
        </div>
      </div>
    </section>
  );
}
