"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { districts } from "@/lib/placeholderShapes";
import { usePeople } from "./usePeople";

/** Clearly labelled placeholder: synthetic cells, not real constituencies. */
export function PlaceholderMap({ code, n, kind, population }: { code: string; n: number; kind: "now" | "proj"; population: number }) {
  const t = useTranslations();
  const people = usePeople();
  const D = useMemo(() => districts(code, n), [code, n]);
  const [sel, setSel] = useState<number | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const shown = hover ?? sel;
  const hub = D.shape.hubs[0];
  const clip = `clip-${kind}-${code}`;

  return (
    <>
      <div style={{ position: "relative" }}>
        <span className="pill map-tag" style={{ background: "var(--muted)" }}>{t("phPill")}</span>
        <svg viewBox="0 0 400 400" role="img" aria-label={`${t("phPill")}: ${n} ${t("seatsWord")}`}>
          <defs><clipPath id={clip}><path d={D.shape.d} /></clipPath></defs>
          <g clipPath={`url(#${clip})`} className={`cells ${kind}${n > 180 ? " dense" : ""}`}>
            {D.paths.map((p, i) => (
              <path
                key={i}
                d={p}
                className={`f${D.col[i]}${sel === i ? " sel" : ""}`}
                onClick={() => setSel(i)}
                onPointerEnter={(e) => e.pointerType === "mouse" && setHover(i)}
                onPointerLeave={() => setHover(null)}
              />
            ))}
          </g>
          <path className="outline" d={D.shape.d} />
          <circle className="hub" cx={hub.x.toFixed(1)} cy={hub.y.toFixed(1)} r="3.2" pointerEvents="none" />
        </svg>
      </div>
      <p className="info">
        {shown == null ? t("tapHint") : t("cellInfo", { n: shown + 1, p: people(population * D.share[shown]) })}
      </p>
    </>
  );
}
