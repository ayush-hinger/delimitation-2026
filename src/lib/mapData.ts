/**
 * Where constituency geometry for each state lives.
 *
 * Two modes:
 *  - "geojson": small simplified files under /public/data/sample/<state>/ (development, sample states).
 *  - "pmtiles": one PMTiles archive per state at `${NEXT_PUBLIC_TILES_BASE}/<state>.pmtiles`, with the
 *    same four layer names as source-layers. Built by pipeline/src/build_web_data.py with tippecanoe
 *    and hosted on object storage (see docs/DATA_PLAN.md).
 *
 * Layer names are fixed: current_ac, current_pc, model_ac, model_pc.
 * Every feature carries: no, name, reserved (GEN|SC|ST), pop, dev_pct, kind, illustrative.
 */
import type { Chamber } from "./states";

export type LayerKind = "current" | "model";
export type LayerName = `${LayerKind}_${"ac" | "pc"}`;

export interface StateMapData {
  mode: "geojson" | "pmtiles";
  /** Base URL: folder for geojson, PMTiles file URL for pmtiles. */
  base: string;
  /** True when the data is a sample or partly modelled; shows the "Sample data" tag. */
  sample: boolean;
  /** [west, south, east, north] */
  bounds: [number, number, number, number];
  attribution: string;
}

const TILES_BASE = process.env.NEXT_PUBLIC_TILES_BASE?.replace(/\/$/, "");

/** States with real outlines. Everything else falls back to the clearly marked placeholder map. */
const AVAILABLE: Record<string, Omit<StateMapData, "mode" | "base">> = {
  HR: {
    sample: true,
    bounds: [74.4737, 27.6526, 77.6042, 30.9294],
    attribution: "Outlines: datta07/INDIAN-SHAPEFILES (DataMeet-derived). Model: Delimitation 2026, illustrative.",
  },
};

export function mapDataFor(code: string): StateMapData | null {
  const meta = AVAILABLE[code];
  if (!meta) return null;
  if (TILES_BASE) return { ...meta, mode: "pmtiles", base: `${TILES_BASE}/${code.toLowerCase()}.pmtiles` };
  return { ...meta, mode: "geojson", base: `/data/sample/${code.toLowerCase()}` };
}

export function layerFor(kind: LayerKind, chamber: Chamber): LayerName {
  return `${kind}_${chamber === "ls" ? "pc" : "ac"}`;
}
