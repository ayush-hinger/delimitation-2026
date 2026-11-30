"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Map as MlMap, NavigationControl, addProtocol, getVersion, setWorkerUrl, type MapLayerMouseEvent, type MapOptions } from "maplibre-gl";
import { Protocol } from "pmtiles";
import "maplibre-gl/dist/maplibre-gl.css";
import type { LayerKind, LayerName, StateMapData } from "@/lib/mapData";
import { cssVar } from "@/lib/theme";
import type { CameraSync } from "@/lib/cameraSync";

interface SeatProps {
  no: number;
  name: string;
  reserved: string;
  pop?: number | null;
  dev_pct?: number | null;
}

type StyleSpecification = Exclude<MapOptions["style"], string | undefined>;
import { usePeople } from "./usePeople";

let protocolAdded = false;
function ensurePmtiles() {
  if (protocolAdded) return;
  // Worker file is copied to /public/maplibre by scripts/copy-maplibre-worker.mjs.
  setWorkerUrl(`/maplibre/maplibre-gl-worker-${getVersion()}.mjs`);
  const protocol = new Protocol();
  addProtocol("pmtiles", protocol.tile);
  protocolAdded = true;
}


interface Palette {
  tones: string[];
  sc: string;
  st: string;
  line: string;
  outline: string;
  sel: string;
  bg: string;
}

function readPalette(kind: LayerKind): Palette {
  const p = kind === "current" ? "--n" : "--v";
  return {
    tones: [0, 1, 2, 3, 4].map((i) => cssVar(`${p}${i}`)),
    sc: cssVar("--sc"),
    st: cssVar("--st"),
    line: cssVar("--surface"),
    outline: cssVar("--ink"),
    sel: cssVar("--violet"),
    bg: cssVar("--paper"),
  };
}

function buildStyle(data: StateMapData, layer: LayerName, pal: Palette): StyleSpecification {
  const source =
    data.mode === "pmtiles"
      ? { type: "vector" as const, url: `pmtiles://${data.base}`, attribution: data.attribution, promoteId: "no" }
      : { type: "geojson" as const, data: `${data.base}/${layer}.geojson`, attribution: data.attribution, promoteId: "no" };
  const sl = data.mode === "pmtiles" ? { "source-layer": layer } : {};
  return {
    version: 8,
    sources: { seats: source },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": pal.bg } },
      {
        id: "fill",
        type: "fill",
        source: "seats",
        ...sl,
        paint: {
          "fill-color": [
            "case",
            ["boolean", ["feature-state", "sel"], false], pal.sel,
            ["==", ["get", "reserved"], "SC"], pal.sc,
            ["==", ["get", "reserved"], "ST"], pal.st,
            ["match", ["%", ["to-number", ["get", "no"]], 5], 0, pal.tones[0], 1, pal.tones[1], 2, pal.tones[2], 3, pal.tones[3], pal.tones[4]],
          ],
        },
      },
      { id: "lines", type: "line", source: "seats", ...sl, paint: { "line-color": pal.line, "line-width": 1.1 } },
    ],
  };
}

export default function ConstituencyMap({
  data, layer, kind, sync, label,
}: {
  data: StateMapData;
  layer: LayerName;
  kind: LayerKind;
  sync: CameraSync;
  label: string;
}) {
  const t = useTranslations();
  const people = usePeople();
  const box = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [info, setInfo] = useState<SeatProps | null>(null);
  const selId = useRef<number | string | null>(null);

  const describe = (p: SeatProps) => {
    const name = p.reserved === "GEN" ? p.name : `${p.name} (${t(p.reserved === "SC" ? "reservedSC" : "reservedST")})`;
    if (p.pop != null && p.dev_pct != null)
      return t("seatInfoPop", { name, no: p.no, pop: people(p.pop), dev: `${p.dev_pct >= 0 ? "+" : ""}${Number(p.dev_pct).toFixed(1)}%` });
    return t("seatInfo", { name, no: p.no });
  };

  useEffect(() => {
    if (!box.current) return;
    ensurePmtiles();
    const map = new MlMap({
      container: box.current,
      style: buildStyle(data, layer, readPalette(kind)),
      bounds: data.bounds,
      fitBoundsOptions: { padding: 12 },
      attributionControl: { compact: true },
      dragRotate: false,
      pitchWithRotate: false,
      cooperativeGestures: true,
    });
    map.touchZoomRotate.disableRotation();
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;
    sync.maps.add(map);

    // The container's size settles after layout (aspect-ratio box, fonts, dynamic import), so track it.
    const ro = new ResizeObserver(() => {
      map.resize();
      map.fitBounds(data.bounds, { padding: 12, animate: false });
    });
    ro.observe(box.current);
    map.on("load", () => {
      setLoaded(true);
      // Start with the attribution collapsed to its (i) button so it does not cover small maps.
      box.current?.querySelector(".maplibregl-compact-show")?.classList.remove("maplibregl-compact-show");
    });
    map.on("move", () => {
      if (sync.moving) return;
      sync.moving = true;
      for (const other of sync.maps) if (other !== map) other.jumpTo({ center: map.getCenter(), zoom: map.getZoom() });
      sync.moving = false;
    });

    const setSel = (id: number | string | null) => {
      const src = data.mode === "pmtiles" ? { source: "seats", sourceLayer: layer } : { source: "seats" };
      if (selId.current != null) map.setFeatureState({ ...src, id: selId.current }, { sel: false });
      selId.current = id;
      if (id != null) map.setFeatureState({ ...src, id }, { sel: true });
    };
    map.on("click", "fill", (e: MapLayerMouseEvent) => {
      const f = e.features?.[0];
      if (!f) return;
      setSel(f.id ?? null);
      setInfo(f.properties as SeatProps);
    });
    map.on("mousemove", "fill", (e: MapLayerMouseEvent) => {
      map.getCanvas().style.cursor = "pointer";
      const f = e.features?.[0];
      if (f) setInfo(f.properties as SeatProps);
    });
    map.on("mouseleave", "fill", () => (map.getCanvas().style.cursor = ""));

    // Re-read colours when the theme flips.
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const retheme = () => {
      const pal = readPalette(kind);
      const style = buildStyle(data, layer, pal);
      for (const l of style.layers) {
        if (l.type === "background") map.setPaintProperty(l.id, "background-color", pal.bg);
        if (l.type === "fill") map.setPaintProperty(l.id, "fill-color", l.paint!["fill-color"]);
        if (l.type === "line") map.setPaintProperty(l.id, "line-color", pal.line);
      }
    };
    mq.addEventListener("change", retheme);

    return () => {
      mq.removeEventListener("change", retheme);
      ro.disconnect();
      sync.maps.delete(map);
      map.remove();
      mapRef.current = null;
      setLoaded(false);
      selId.current = null;
    };
  }, [data, layer, kind, sync]);

  return (
    <>
      <div className="mlmap" role="region" aria-label={label}>
        <div ref={box} style={{ position: "absolute", inset: 0 }} />
        {!loaded && <div className="loading">{t("mapLoading")}</div>}
        {kind === "model" && (
          <span className="pill map-tag">{t("simPill")}</span>
        )}
      </div>
      <p className="info">{info ? describe(info) : t("tapHint")}</p>
    </>
  );
}
