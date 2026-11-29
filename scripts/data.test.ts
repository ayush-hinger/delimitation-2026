import { describe, expect, it } from "vitest";
import { checkData } from "./checkData";
import en from "../messages/en.json";
import hi from "../messages/hi.json";

describe("data and copy", () => {
  it("data/states.json passes its checks", () => {
    expect(checkData()).toEqual([]);
  });
  it("English and Hindi have the same message keys", () => {
    expect(Object.keys(hi).sort()).toEqual(Object.keys(en).sort());
  });
  it("the disclosure says 'not official' in both languages", () => {
    expect(en.disclose).toMatch(/not official/i);
    expect(hi.disclose).toMatch(/आधिकारिक नहीं/);
  });
});
