"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useView } from "./ViewProvider";
import { Segmented } from "./Segmented";
import { PlaceholderMap } from "./PlaceholderMap";
import { usePeople } from "./usePeople";
import { createCameraSync } from "@/lib/cameraSync";
import { BY_CODE, seatsToday, stateName } from "@/lib/states";
import { hasLayer, layerFor, mapDataFor } from "@/lib/mapData";
import { formatPct, signed } from "@/lib/format";

// MapLibre is ~200 KB gzipped: load it only when a state with real outlines is shown.
const ConstituencyMap = dynamic(() => import("./ConstituencyMap"), {
  ssr: false,
  loading: () => <div className="mlmap" />,
});

type View = "now" | "proj";

export function Explorer() {
  const t = useTranslations();
  const locale = useLocale();
  const people = usePeople();
  const { chamber, rule, model, code, select } = useView();
  const [view, setView] = useState<View>("now");
  const [shareMsg, setShareMsg] = useState<string | null>(null);
  const [fallbackText, setFallbackText] = useState<string | null>(null);

  const s = BY_CODE[code];
  const a = seatsToday(s, chamber)!;
  const b = model.seats[s.code];
  const pop = s.population2011;
  const mapData = useMemo(() => mapDataFor(s.code), [s.code]);
  // A state only shows a real map for a chamber whose layer was built (UTs have no assembly layer).
  const showCurrent = mapData != null && hasLayer(s.code, "current", chamber);
  const showModel = mapData != null && hasLayer(s.code, "model", chamber) && rule === "uniform";
  const coarse = mapData?.unitsFrom?.startsWith("sub-district") ?? false;
  const sync = useMemo(() => createCameraSync(), [s.code, chamber]); // eslint-disable-line react-hooks/exhaustive-deps

  const options = [...model.list].sort((x, y) => stateName(x, locale).localeCompare(stateName(y, locale), locale));

  const shareText = t("shareText", {
    s: stateName(s, locale),
    a,
    b,
    h: t(chamber === "ls" ? "lsSeats" : "vsSeats"),
    r: t(chamber === "ls" && rule === "pop" ? "rulePop" : "ruleUni"),
  });

  async function share() {
    const url = `${window.location.origin}/${locale}/state/${s.code.toLowerCase()}`;
    const text = `${shareText} ${url}`;
    setFallbackText(null);
    try {
      if (navigator.share) {
        await navigator.share({ text: shareText, url });
        return;
      }
      await navigator.clipboard.writeText(text);
      setShareMsg(t("copied"));
      setTimeout(() => setShareMsg(null), 2000);
    } catch {
      setFallbackText(text);
    }
  }

  return (
    <section className="block" id="explore">
      <div className="wrap">
        <div className="sec-head">
          <p className="eyebrow">{t("exEyebrow")}</p>
          <h2>{t("exH")}</h2>
        </div>
        <div className="ex-top">
          <label className="select">
            <span className="eyebrow" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)" }}>{t("choose")}</span>
            <select value={s.code} onChange={(e) => select(e.target.value)}>
              {options.map((o) => (
                <option key={o.code} value={o.code}>{stateName(o, locale)}</option>
              ))}
            </select>
          </label>
          <button type="button" className="btn" onClick={share}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><rect x="5" y="5" width="9" height="9" rx="2" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M3 11V3a1 1 0 0 1 1-1h7" fill="none" stroke="currentColor" strokeWidth="1.5" /></svg>
            <span>{shareMsg ?? t("share")}</span>
          </button>
          {fallbackText && <div className="share-box">{fallbackText}</div>}
        </div>

        <div className="stats">
          <Stat k={t("stNow")} v={a} />
          <Stat k={t("stNew")} v={b} d={<b>{signed(b - a)}</b>} />
          <Stat k={t("stPop")} v={people(pop)} />
          <Stat k={t("stPpsNow")} v={people(pop / a)} />
          <Stat k={t("stPpsNew")} v={people(pop / b)} />
          {chamber === "ls" && <Stat k={t("stShare")} v={formatPct(b / model.total)} d={`${formatPct(a / model.nowTotal)} → ${formatPct(b / model.total)}`} />}
        </div>

        <Segmented<View>
          className="viewtog"
          label={t("exH")}
          value={view}
          onChange={setView}
          options={[{ value: "now", label: `${t("today")} · ${a}` }, { value: "proj", label: `${t("projected")} · ${b}` }]}
        />
        <div className="maps" data-view={view}>
          <article className="mapcard now">
            <header><h3>{t("today")}</h3><span className="cnt">{a} {t("seatsWord")}</span></header>
            {mapData && showCurrent ? (
              <ConstituencyMap key={`now-${s.code}-${chamber}`} data={mapData} layer={layerFor("current", chamber)} kind="current" sync={sync} label={`${t("today")}: ${a} ${t("seatsWord")}`} />
            ) : (
              <PlaceholderMap code={s.code} n={a} kind="now" population={pop} />
            )}
          </article>
          <article className="mapcard proj">
            <header><h3>{t("projected")}</h3><span className="cnt">{b} {t("seatsWord")}</span></header>
            {showModel ? (
              <ConstituencyMap key={`proj-${s.code}-${chamber}`} data={mapData} layer={layerFor("model", chamber)} kind="model" sync={sync} label={`${t("projected")}: ${b} ${t("seatsWord")}`} />
            ) : (
              <PlaceholderMap code={s.code} n={b} kind="proj" population={pop} />
            )}
          </article>
        </div>

        {showCurrent || showModel ? (
          <>
            <div className="map-legend" style={{ marginTop: 12 }}>
              <span><i className="sw" style={{ background: "var(--n2)" }} />{t("mapLegendGen")}</span>
              <span><i className="sw" style={{ background: "var(--sc)" }} />{t("mapLegendSc")}</span>
              <span><i className="sw" style={{ background: "var(--st)" }} />{t("mapLegendSt")}</span>
            </div>
            <p className="ph-note"><span className="pill" style={{ background: "var(--muted)" }}>{t("mapSample")}</span><span>{t("mapSampleNote")}{coarse ? ` ${t("mapCoarseNote")}` : ""}</span></p>
          </>
        ) : (
          <p className="ph-note"><span className="pill" style={{ background: "var(--muted)" }}>{t("phPill")}</span><span>{t("phNote")}</span></p>
        )}
      </div>
    </section>
  );
}

function Stat({ k, v, d }: { k: string; v: React.ReactNode; d?: React.ReactNode }) {
  return (
    <div className="stat">
      <div className="k">{k}</div>
      <div className="v">{v}</div>
      {d && <div className="d">{d}</div>}
    </div>
  );
}
