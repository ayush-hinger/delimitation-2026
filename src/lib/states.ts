import raw from "@data/states.json";

export type Locale = "en" | "hi";
export type Chamber = "ls" | "vs";
export type Rule = "uniform" | "pop";

export interface StateRecord {
  code: string;
  name: Record<Locale, string>;
  /** Census 2011 total population (persons). Source: data/states.json `sources.census2011_pca`. */
  population2011: number;
  /** Elected Lok Sabha seats today. */
  lokSabha: number;
  /** Elected assembly seats today; null where the UT has no legislature. */
  assembly: number | null;
  /** [column, row] in the tile cartogram grid (10 x 7). */
  tile: [number, number];
}

export interface Source {
  title: string;
  publisher: string;
  url: string;
  status: string;
  note?: string;
}

export const STATES = raw.states as StateRecord[];
export const SOURCES = raw.sources as Record<string, Source>;
export const FIELD_SOURCES = raw.fieldSources as Record<"population2011" | "lokSabha" | "assembly", string>;
export const DATA_AS_OF = raw.asOf;

export const BY_CODE: Record<string, StateRecord> = Object.fromEntries(STATES.map((s) => [s.code, s]));

export function seatsToday(s: StateRecord, ch: Chamber): number | null {
  return ch === "ls" ? s.lokSabha : s.assembly;
}

export function stateName(s: StateRecord, locale: string): string {
  return s.name[locale === "hi" ? "hi" : "en"];
}
