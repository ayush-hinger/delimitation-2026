/**
 * Where constituency geometry for each state lives.
 *
 * Which states have real outlines is not hard-coded: `data/map-layers.json` is written by
 * pipeline/src/build_web_data.py when a state's layers are built.
 *
 * Two modes:
 *  - "geojson": simplified files under /public/data/sample/<state>/ (the default).
 *  - "pmtiles": one PMTiles archive per state at `${NEXT_PUBLIC_TILES_BASE}/<state>.pmtiles`, with
 *    the same four layer names as source-layers (see docs/DATA_PLAN.md).
 *
 * Layer names are fixed: current_ac, current_pc, model_ac, model_pc.
 * Every feature carries: no, name, reserved (GEN|SC|ST), pop, dev_pct, kind, illustrative.
 */
import index from "@data/map-layers.json";
import type { Chamber } from "./states";

export type LayerKind = "current" | "model";
export type LayerName = `${LayerKind}_${"ac" | "pc"}`;

interface IndexEntry {
  name: string;
  bounds: number[];
  counts: Partial<Record<LayerName, number>>;
  units_from: string | null;
}

export interface StateMapData {
  mode: "geojson" | "pmtiles";
  /** Base URL: folder for geojson, PMTiles file URL for pmtiles. */
  base: string;
  /** [west, south, east, north] */
  bounds: [number, number, number, number];
  /** Seats drawn in each layer, so a card can say what it is showing. */
  counts: Partial<Record<LayerName, number>>;
  /** How the model's building blocks were made; null for states built before this was recorded. */
  unitsFrom: string | null;
  attribution: string;
}

const STATES = index.states as Record<string, IndexEntry>;
const TILES_BASE = process.env.NEXT_PUBLIC_TILES_BASE?.replace(/\/$/, "");
const ATTRIBUTION =
  "Outlines: datta07/INDIAN-SHAPEFILES (DataMeet-derived). Model: Delimitation 2026, illustrative.";

export function mapDataFor(code: string): StateMapData | null {
  const meta = STATES[code];
  if (!meta) return null;
  const common = {
    bounds: meta.bounds as [number, number, number, number],
    counts: meta.counts,
    unitsFrom: meta.units_from,
    attribution: ATTRIBUTION,
  };
  const lower = code.toLowerCase();
  return TILES_BASE
    ? { ...common, mode: "pmtiles", base: `${TILES_BASE}/${lower}.pmtiles` }
    : { ...common, mode: "geojson", base: `/data/sample/${lower}` };
}

/** True when a layer exists for this state and chamber. */
export function hasLayer(code: string, kind: LayerKind, chamber: Chamber): boolean {
  const n = STATES[code]?.counts?.[layerFor(kind, chamber)];
  return typeof n === "number" && n > 0;
}

export function layerFor(kind: LayerKind, chamber: Chamber): LayerName {
  return `${kind}_${chamber === "ls" ? "pc" : "ac"}`;
}

export const MAPPED_STATES = Object.keys(STATES);
