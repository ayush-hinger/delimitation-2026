import raw from "../data/states.json";

/** Census 2011 India total (persons), PCA. */
export const INDIA_2011 = 1210854977;

export function checkData(): string[] {
  const out: string[] = [];
  const sources = raw.sources as Record<string, { url?: string; title?: string }>;
  for (const [field, id] of Object.entries(raw.fieldSources)) {
    if (!sources[id]) out.push(`field ${field} cites unknown source ${id}`);
  }
  for (const [id, s] of Object.entries(sources)) {
    if (!s.url || !s.title) out.push(`source ${id} needs a title and url`);
  }
  const pop = raw.states.reduce((a, s) => a + s.population2011, 0);
  if (pop !== INDIA_2011) out.push(`state populations sum to ${pop}, expected ${INDIA_2011}`);
  const ls = raw.states.reduce((a, s) => a + s.lokSabha, 0);
  if (ls !== 543) out.push(`Lok Sabha seats sum to ${ls}, expected 543`);
  const codes = new Set<string>();
  for (const s of raw.states) {
    if (codes.has(s.code)) out.push(`duplicate code ${s.code}`);
    codes.add(s.code);
    if (!s.name.en || !s.name.hi) out.push(`${s.code} needs English and Hindi names`);
    if (s.assembly != null && Math.floor(s.assembly * 1.5 + 0.5) > 650) out.push(`${s.code} would exceed the 650 assembly cap`);
  }
  return out;
}
