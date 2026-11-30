import { describe, expect, it } from "vitest";
import { buildModel, roundHalfUp, sainteLague, uniformSeats } from "./model";
import { STATES } from "./states";
import { formatPeople } from "./format";

describe("seat model", () => {
  it("rounds half up", () => {
    expect(roundHalfUp(193.5)).toBe(194);
    expect(uniformSeats(129)).toBe(194);
    expect(uniformSeats(1)).toBe(2);
  });

  it("uniform +50% takes the Lok Sabha from 543 to 824, under the 850 cap", () => {
    const m = buildModel("ls", "uniform");
    expect(m.nowTotal).toBe(543);
    expect(m.total).toBe(824);
    expect(m.total).toBeLessThanOrEqual(850);
  });

  it("population rule keeps the same total and at least one seat each", () => {
    const m = buildModel("ls", "pop");
    const sum = Object.values(m.seats).reduce((a, b) => a + b, 0);
    expect(sum).toBe(m.total);
    expect(Math.min(...Object.values(m.seats))).toBeGreaterThanOrEqual(1);
    expect(m.moved).toBeGreaterThan(0);
  });

  it("keeps every assembly under the 650 cap", () => {
    const m = buildModel("vs", "uniform");
    expect(Math.max(...Object.values(m.seats))).toBeLessThanOrEqual(650);
    expect(m.seats.HR).toBe(135); // matches the Haryana pipeline run
  });

  it("Sainte-Lague is proportional for a simple case", () => {
    expect(sainteLague([{ code: "a", pop: 3 }, { code: "b", pop: 1 }], 4)).toEqual({ a: 3, b: 1 });
  });

  it("state populations add up to the Census 2011 India total", () => {
    expect(STATES.reduce((a, s) => a + s.population2011, 0)).toBe(1210854977);
  });

  it("formats lakh and crore", () => {
    const u = { thousand: "thousand", lakh: "lakh", crore: "crore" };
    expect(formatPeople(199812341, u)).toBe("19.98 crore");
    expect(formatPeople(2535146, u)).toBe("25.4 lakh");
    expect(formatPeople(64473, u)).toBe("64 thousand");
  });
});
