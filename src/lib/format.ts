/** Indian number formatting: people in thousand / lakh / crore, as Indian readers count. */
export interface UnitLabels {
  thousand: string;
  lakh: string;
  crore: string;
}

export function formatPeople(persons: number, u: UnitLabels): string {
  const lakh = persons / 1e5;
  if (lakh >= 100) return `${(lakh / 100).toFixed(2)} ${u.crore}`;
  if (lakh >= 1) return `${lakh.toFixed(lakh >= 10 ? 1 : 2)} ${u.lakh}`;
  return `${Math.round(persons / 1000)} ${u.thousand}`;
}

export function formatInt(n: number, locale: string): string {
  return new Intl.NumberFormat(locale === "hi" ? "hi-IN" : "en-IN").format(n);
}

export function formatPct(x: number, digits = 2): string {
  return `${(x * 100).toFixed(digits)}%`;
}

export function signed(n: number): string {
  return `${n >= 0 ? "+" : ""}${n}`;
}
