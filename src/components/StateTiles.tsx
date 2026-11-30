"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useView } from "./ViewProvider";
import { Segmented } from "./Segmented";
import { usePeople } from "./usePeople";
import { STATES, seatsToday, stateName } from "@/lib/states";
import { signed } from "@/lib/format";

type Metric = "added" | "pps";
const mix = (p: number) => `color-mix(in oklab, var(--violet) ${Math.round(p * 100)}%, var(--violet-soft))`;

export function StateTiles() {
  const t = useTranslations();
  const locale = useLocale();
  const people = usePeople();
  const { chamber, model, code, select } = useView();
  const [metric, setMetric] = useState<Metric>("added");

  const vals: Record<string, number> = {};
  for (const s of model.list) {
    const ns = model.seats[s.code];
    vals[s.code] = metric === "added" ? ns - seatsToday(s, chamber)! : s.population2011 / ns / 1e5;
  }
  const arr = Object.values(vals);
  const mx = Math.max(...arr);
  const mn = Math.min(0, ...arr);

  const delta = (c: string) => model.seats[c] - seatsToday(model.list.find((s) => s.code === c)!, chamber)!;
  const gain = [...model.list].sort((a, b) => delta(b.code) - delta(a.code))[0];
  const pps = [...model.list].sort((a, b) => b.population2011 / model.seats[b.code] - a.population2011 / model.seats[a.code]);
  const most = pps[0];
  const few = pps[pps.length - 1];

  return (
    <section className="block" id="states">
      <div className="wrap">
        <div className="sec-head">
          <p className="eyebrow">{t("natEyebrow")}</p>
          <h2>{t("natH")}</h2>
          <p>{t("natP")}</p>
        </div>
        <div className="nat">
          <div className="tiles">
            {STATES.map((s) => {
              const v = vals[s.code];
              const style = { gridColumn: s.tile[0] + 1, gridRow: s.tile[1] + 1 };
              if (v == null) {
                return (
                  <button key={s.code} type="button" className="tile off" disabled style={style} aria-label={`${stateName(s, locale)}: ${t("noAssembly")}`}>
                    <span className="cd">{s.code}</span>
                    <span className="tv">–</span>
                  </button>
                );
              }
              const p = (v - mn) / (mx - mn || 1);
              const txt = metric === "added" ? signed(v) : v < 1 ? v.toFixed(2) : v.toFixed(1);
              return (
                <button
                  key={s.code}
                  type="button"
                  className="tile"
                  title={stateName(s, locale)}
                  aria-label={`${stateName(s, locale)}: ${seatsToday(s, chamber)} → ${model.seats[s.code]}`}
                  aria-current={s.code === code ? "true" : undefined}
                  style={{ ...style, background: mix(0.08 + p * 0.92), color: p > 0.5 ? "var(--on-accent)" : "var(--ink)" }}
                  onClick={() => select(s.code, { scroll: true })}
                >
                  <span className="cd">{s.code}</span>
                  <span className="tv">{txt}</span>
                </button>
              );
            })}
          </div>
          <div className="side">
            <Segmented<Metric>
              label={t("natH")}
              className="seg-start"
              value={metric}
              onChange={setMetric}
              options={[{ value: "added", label: t("mAdded") }, { value: "pps", label: t("mPps") }]}
            />
            <div className="scale">
              <span>{t(metric === "added" ? "scaleAdded" : "scalePps")}</span>
              <div className="ramp" />
              <div className="ends num">
                <span>{metric === "added" ? mn : mn.toFixed(1)}</span>
                <span>{metric === "added" ? `+${mx}` : mx.toFixed(1)}</span>
              </div>
            </div>
            <div className="callouts">
              <div className="callout"><div className="k">{t("coGain")}</div><div className="v num">{stateName(gain, locale)} {signed(delta(gain.code))}</div></div>
              <div className="callout"><div className="k">{t("coPps")}</div><div className="v num">{stateName(most, locale)} · {people(most.population2011 / model.seats[most.code])}</div></div>
              <div className="callout"><div className="k">{t("coFew")}</div><div className="v num">{stateName(few, locale)} · {people(few.population2011 / model.seats[few.code])}</div></div>
              {chamber === "ls" && <div className="callout"><div className="k">{t("coMoved")}</div><div className="v num">{model.moved}</div></div>}
            </div>
            <details className="tbl">
              <summary>{t("asTable")}</summary>
              <div className="tbl-wrap">
                <table>
                  <thead>
                    <tr><th>{t("thState")}</th><th>{t("thToday")}</th><th>{t("thModel")}</th><th>{t("thChange")}</th><th>{t("thPps")}</th></tr>
                  </thead>
                  <tbody>
                    {[...model.list]
                      .sort((a, b) => seatsToday(b, chamber)! - seatsToday(a, chamber)!)
                      .map((s) => {
                        const a = seatsToday(s, chamber)!;
                        const b = model.seats[s.code];
                        return (
                          <tr key={s.code}>
                            <td>{stateName(s, locale)}</td><td>{a}</td><td>{b}</td><td>{signed(b - a)}</td><td>{people(s.population2011 / b)}</td>
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </div>
            </details>
          </div>
        </div>
      </div>
    </section>
  );
}
