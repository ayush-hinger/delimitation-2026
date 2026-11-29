/**
 * PLACEHOLDER geometry, ported from the prototype. Generates a blob-shaped "state" and a weighted
 * Voronoi split into n cells so the explorer has something to show for states whose real outlines
 * are not built yet. These shapes are not geography and must always be labelled as placeholders.
 */
import { Delaunay } from "d3-delaunay";

type Pt = [number, number];

function hash(str: string): number {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function rng(seed: number) {
  return function () {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let x = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
    return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
  };
}

function contains(poly: Pt[], [x, y]: Pt): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export interface StateShape {
  pts: Pt[];
  hubs: { x: number; y: number; s: number; a: number }[];
  d: string;
}

const shapeCache = new Map<string, StateShape>();
export function stateShape(code: string): StateShape {
  const hit = shapeCache.get(code);
  if (hit) return hit;
  const r = rng(hash(code));
  const ax = 1 + r() * 0.35;
  const ay = 1 + r() * 0.35;
  const H = [2, 3, 4, 5, 7, 9].map((k) => ({ k, a: (0.04 + r() * 0.08) / Math.pow(k, 0.55), p: r() * Math.PI * 2 }));
  let pts: Pt[] = [];
  for (let i = 0; i < 220; i++) {
    const th = (i / 220) * Math.PI * 2;
    let rr = 1;
    H.forEach((h) => (rr += h.a * Math.sin(h.k * th + h.p)));
    pts.push([ax * rr * Math.cos(th), ay * rr * Math.sin(th)]);
  }
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const sc = 368 / Math.max(x1 - x0, y1 - y0);
  const ox = (400 - (x1 - x0) * sc) / 2;
  const oy = (400 - (y1 - y0) * sc) / 2;
  pts = pts.map((p) => [ox + (p[0] - x0) * sc, oy + (p[1] - y0) * sc]);
  const hubs: StateShape["hubs"] = [];
  const nh = 1 + Math.floor(r() * 2.5);
  while (hubs.length < nh) {
    const p: Pt = [16 + r() * 368, 16 + r() * 368];
    if (contains(pts, p)) hubs.push({ x: p[0], y: p[1], s: 22 + r() * 26, a: 4 + r() * 6 });
  }
  const d = "M" + pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("L") + "Z";
  const shape = { pts, hubs, d };
  shapeCache.set(code, shape);
  return shape;
}

export interface Districts {
  paths: string[];
  /** Share of the state's population in each cell. */
  share: number[];
  /** 0-4 colour index so neighbours differ. */
  col: number[];
  shape: StateShape;
}

const distCache = new Map<string, Districts>();
export function districts(code: string, n: number): Districts {
  const key = `${code}:${n}`;
  const hit = distCache.get(key);
  if (hit) return hit;
  const sh = stateShape(code);
  const r = rng(hash(key));
  const target = Math.max(4000, n * 28);
  const step = Math.sqrt((400 * 400 * 0.62) / target);
  const P: number[] = [];
  const W: number[] = [];
  for (let y = step / 2; y < 400; y += step)
    for (let x = step / 2; x < 400; x += step) {
      if (!contains(sh.pts, [x, y])) continue;
      let w = 1;
      sh.hubs.forEach((h) => {
        const dx = x - h.x, dy = y - h.y;
        w += h.a * Math.exp(-(dx * dx + dy * dy) / (2 * h.s * h.s));
      });
      P.push(x, y);
      W.push(w);
    }
  const m = W.length;
  const cum = new Float64Array(m);
  let acc = 0;
  for (let i = 0; i < m; i++) {
    acc += W[i];
    cum[i] = acc;
  }
  let seeds = new Float64Array(n * 2);
  for (let i = 0; i < n; i++) {
    const u = r() * acc;
    let lo = 0, hi = m - 1;
    while (lo < hi) {
      const md = (lo + hi) >> 1;
      if (cum[md] < u) lo = md + 1;
      else hi = md;
    }
    seeds[2 * i] = P[2 * lo] + (r() - 0.5) * step;
    seeds[2 * i + 1] = P[2 * lo + 1] + (r() - 0.5) * step;
  }
  const iters = n > 300 ? 10 : 14;
  let del = new Delaunay(seeds);
  let share: number[] = [];
  for (let it = 0; it <= iters; it++) {
    del = new Delaunay(seeds);
    const sx = new Float64Array(n), sy = new Float64Array(n), sw = new Float64Array(n);
    let hint = 0;
    for (let i = 0; i < m; i++) {
      hint = del.find(P[2 * i], P[2 * i + 1], hint);
      sx[hint] += P[2 * i] * W[i];
      sy[hint] += P[2 * i + 1] * W[i];
      sw[hint] += W[i];
    }
    if (it === iters) {
      share = Array.from(sw, (v) => v / acc);
      break;
    }
    const ns = new Float64Array(n * 2);
    for (let k = 0; k < n; k++) {
      if (sw[k] > 0) {
        ns[2 * k] = sx[k] / sw[k];
        ns[2 * k + 1] = sy[k] / sw[k];
      } else {
        const j = Math.floor(r() * m);
        ns[2 * k] = P[2 * j] + (r() - 0.5);
        ns[2 * k + 1] = P[2 * j + 1] + (r() - 0.5);
      }
    }
    seeds = ns;
  }
  const vor = del.voronoi([0, 0, 400, 400]);
  const paths: string[] = [];
  for (let i = 0; i < n; i++) paths.push(vor.renderCell(i));
  const col = new Array<number>(n).fill(-1);
  const order = [...Array(n).keys()].sort((a, b) => del.points[2 * a + 1] - del.points[2 * b + 1]);
  order.forEach((i) => {
    const used = new Set<number>();
    for (const j of del.neighbors(i)) if (col[j] >= 0) used.add(col[j]);
    let c = 0;
    while (used.has(c) && c < 4) c++;
    col[i] = c;
  });
  const out = { paths, share, col, shape: sh };
  distCache.set(key, out);
  return out;
}
