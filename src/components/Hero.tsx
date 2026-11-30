"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { useView } from "./ViewProvider";
import { Hemicycle } from "./Hemicycle";

function useAnimatedNumber(target: number): number {
  const [shown, setShown] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const start = from.current;
    if (start === target || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      from.current = target;
      setShown(target);
      return;
    }
    const t0 = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / 600);
      const e = 1 - Math.pow(1 - k, 3);
      setShown(Math.round(start + (target - start) * e));
      if (k < 1) raf = requestAnimationFrame(step);
      else from.current = target;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return shown;
}

export function Hero() {
  const t = useTranslations();
  const { chamber, rule, model } = useView();
  const now = useAnimatedNumber(model.nowTotal);
  const next = useAnimatedNumber(model.total);

  const note =
    chamber === "vs" ? t("noteVS") : rule === "pop" ? t("notePop", { t: model.total, n: model.moved }) : t("noteUni", { t: model.total });

  return (
    <section className="hero" id="story">
      <div className="wrap">
        <div>
          <p className="eyebrow">{t(chamber === "ls" ? "eyebrowLS" : "eyebrowVS")}</p>
          <h1 style={{ marginTop: 12 }}>{t("h1")}</h1>
          <p className="lede">{t("lede")}</p>
          <div className="tally" aria-live="polite">
            <div className="fig now">
              <span className="val">{now}</span>
              <span className="cap">{chamber === "ls" ? t("capNowLS") : t("capNowVS", { n: model.list.length })}</span>
            </div>
            <span className="arrow" aria-hidden="true">→</span>
            <div className="fig new">
              <span className="val">{next}</span>
              <span className="cap">{t("capNew")}</span>
            </div>
          </div>
          <p className="rule-note">{note}</p>
          <a className="cta" href="#explore">{t("cta")}</a>
        </div>
        <figure className="hemi" style={{ margin: 0 }}>
          <Hemicycle now={model.nowTotal} total={model.total} />
          <figcaption className="legend">
            <span><i className="dot" style={{ background: "var(--now)" }} />{t("today")} {model.nowTotal}</span>
            <span><i className="dot" style={{ background: "var(--violet)" }} />{t("added")} {model.total - model.nowTotal}</span>
          </figcaption>
        </figure>
      </div>
    </section>
  );
}
