/** Seat positions for a parliament hemicycle with N seats (unit radius, angle in radians). */
export interface HemiLayout {
  seats: { r: number; a: number }[];
  dot: number;
}

const cache = new Map<number, HemiLayout>();

export function hemiLayout(N: number): HemiLayout {
  const hit = cache.get(N);
  if (hit) return hit;
  const R = Math.max(5, Math.round(Math.sqrt(N / 3.1)));
  const r0 = 0.36;
  const radii = Array.from({ length: R }, (_, i) => r0 + ((1 - r0) * i) / (R - 1));
  const sum = radii.reduce((a, b) => a + b, 0);
  const counts = radii.map((r) => Math.round((N * r) / sum));
  counts[R - 1] += N - counts.reduce((a, b) => a + b, 0);
  const seats: { r: number; a: number }[] = [];
  radii.forEach((r, i) => {
    const n = counts[i];
    for (let j = 0; j < n; j++) seats.push({ r, a: Math.PI * (1 - (j + 0.5) / n) });
  });
  seats.sort((p, q) => q.a - p.a);
  const spacing = (1 - r0) / (R - 1);
  const layout = { seats, dot: Math.min(spacing * 0.42, ((Math.PI * r0) / counts[0]) * 0.42) };
  cache.set(N, layout);
  return layout;
}
