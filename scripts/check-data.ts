/**
 * Sanity checks for data/states.json. Run with `npm run check:data` (also covered by vitest).
 * Fails if a figure has no source, totals drift from the Census 2011 India total, or seat counts
 * break the bill's caps.
 */
import { checkData } from "./checkData";

const problems = checkData();
if (problems.length) {
  console.error(problems.map((p) => `- ${p}`).join("\n"));
  process.exit(1);
}
console.log("data/states.json OK");
