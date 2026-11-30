import { describe, expect, it } from "vitest";
import { existsSync, statSync } from "node:fs";
import index from "../data/map-layers.json";
import { BY_CODE, STATES } from "../src/lib/states";
import { uniformSeats } from "../src/lib/model";

const states = index.states as Record<string, { name: string; bounds: number[]; counts: Record<string, number> }>;
const CODES = new Set(STATES.map((s) => s.code));

describe("map layers", () => {
  it("only lists states the site knows", () => {
    for (const code of Object.keys(states)) expect(CODES.has(code), code).toBe(true);
  });

  it("has a file on disk for every layer it claims", () => {
    for (const [code, meta] of Object.entries(states)) {
      for (const layer of Object.keys(meta.counts)) {
        const p = `public/data/sample/${code.toLowerCase()}/${layer}.geojson`;
        expect(existsSync(p), p).toBe(true);
        // Files are served statically and parsed in the browser: keep them small.
        expect(statSync(p).size, p).toBeLessThan(400 * 1024);
      }
    }
  });

  it("gives every state plausible bounds inside India", () => {
    for (const [code, meta] of Object.entries(states)) {
      const [w, s, e, n] = meta.bounds;
      expect(w, code).toBeGreaterThan(66);
      expect(e, code).toBeLessThan(98);
      expect(s, code).toBeGreaterThan(5);
      expect(n, code).toBeLessThan(38);
      expect(e).toBeGreaterThan(w);
      expect(n).toBeGreaterThan(s);
    }
  });

  it("draws exactly the seat counts the site's model predicts", () => {
    for (const [code, meta] of Object.entries(states)) {
      const s = BY_CODE[code];
      if (meta.counts.model_pc) expect(meta.counts.model_pc, `${code} PCs`).toBe(uniformSeats(s.lokSabha));
      if (meta.counts.model_ac && s.assembly) {
        expect(meta.counts.model_ac, `${code} ACs`).toBe(uniformSeats(s.assembly));
      }
    }
  });

  it("models more seats than exist today wherever both layers are built", () => {
    for (const [code, meta] of Object.entries(states)) {
      if (meta.counts.model_pc && meta.counts.current_pc) {
        expect(meta.counts.model_pc, code).toBeGreaterThanOrEqual(meta.counts.current_pc);
      }
      if (meta.counts.model_ac && meta.counts.current_ac) {
        expect(meta.counts.model_ac, code).toBeGreaterThan(meta.counts.current_ac);
      }
    }
  });
});
