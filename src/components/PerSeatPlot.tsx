"use client";

import { useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useView } from "./ViewProvider";
import { usePeople } from "./usePeople";
import { seatsToday, stateName } from "@/lib/states";

/** Dumbbell plot: people per seat today (hollow) vs in the model (violet), one row per state. */
export function PerSeatPlot() {
  const t = useTranslations();
  const locale = useLocale();
  const people = usePeople();
  const { chamber, model, code, select } = useView();
  const box = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(700);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setW(Math.max(340, el.clientWidth || 700)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const narrow = W < 560;
  const LW = narrow ? 112 : 190, RW = 16, top = 28, rh = narrow ? 22 : 24;
  const rows = model.list
    .map((s) => ({ s, now: s.population2011 / 1e5 / seatsToday(s, chamber)!, nw: s.population2011 / 1e5 / model.seats[s.code] }))
    .sort((p, q) => q.nw - p.nw);
  const mx = Math.max(...rows.map((r) => Math.max(r.now, r.nw)));
  const stepT = mx > 20 ? 5 : mx > 8 ? 2 : mx > 4 ? 1 : 0.5;
  const xmax = Math.ceil(mx / stepT) * stepT;
  const x = (v: number) => LW + ((W - LW - RW) * v) / xmax;
  const H = top + rows.length * rh + 8;
  const avg = model.popTotal / 1e5 / model.total;
  const ticks: number[] = [];
  for (let v = 0; v <= xmax + 1e-9; v += stepT) ticks.push(v);

  return (
    <section className="block" id="perseat">
      <div className="wrap">
        <div className="sec-head">
          <p className="eyebrow">{t("ppEyebrow")}</p>
          <h2>{t("ppH")}</h2>
          <p>{t("ppP")}</p>
        </div>
        <div className="plot-legend">
          <span><i className="dot" style={{ background: "var(--surface)", border: "2px solid var(--now)" }} />{t("today")}</span>
          <span><i className="dot" style={{ background: "var(--violet)" }} />{t("model")}</span>
          <span><i className="ln" />{t("avgModel")}</span>
        </div>
        <div className="plot" ref={box}>
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <g className="ax">
              {ticks.map((v) => (
                <g key={v}>
                  <line className="grid" x1={x(v)} x2={x(v)} y1={top - 6} y2={H - 4} />
                  <text x={x(v)} y={top - 12} textAnchor="middle">{+v.toFixed(1)}</text>
                </g>
              ))}
              <text x={LW} y={11} textAnchor="start">{t("axisLakh")}</text>
            </g>
            {rows.map((r, i) => {
              const y = top + i * rh + rh / 2;
              const name = stateName(r.s, locale);
              const label = name.length > (narrow ? 14 : 24) ? r.s.code : name;
              const go = () => select(r.s.code, { scroll: true });
              return (
                <g
                  key={r.s.code}
                  className={`row${r.s.code === code ? " cur" : ""}`}
                  tabIndex={0}
                  role="button"
                  aria-label={`${name}: ${people(r.now * 1e5)} → ${people(r.nw * 1e5)}`}
                  onClick={go}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      go();
                    }
                  }}
                >
                  <rect className="band" x={0} y={y - rh / 2} width={W} height={rh} rx={4} />
                  <text className="lab" x={8} y={y + 4}>{label}</text>
                  <line className="link" x1={x(r.now)} x2={x(r.nw)} y1={y} y2={y} />
                  <circle className="dnow" cx={x(r.now)} cy={y} r={5} />
                  <circle className="dnew" cx={x(r.nw)} cy={y} r={5.5} />
                </g>
              );
            })}
            <line className="avg" x1={x(avg)} x2={x(avg)} y1={top - 4} y2={H - 4} />
            <text className="avgl" x={x(avg) + 5} y={top + 10}>{t("avg")} {avg.toFixed(1)}</text>
          </svg>
        </div>
      </div>
    </section>
  );
}
