/**
 * Seat allocation model. ILLUSTRATIVE ONLY: this applies a stated rule to Census 2011 figures.
 * It is not a prediction of what the Delimitation Commission will decide.
 *
 * - "uniform": every state's seats x 1.5, rounded half up (the bill's stated +50%; rounding rule is ours).
 * - "pop": the same national total split by 2011 population with Sainte-Lague, minimum one seat each.
 *   Shown only as a comparison; the bill freezes inter-state shares, so this is not what the bill does.
 */
import { STATES, seatsToday, type Chamber, type Rule, type StateRecord } from "./states";

export const UNIFORM_FACTOR = 1.5;

/** Round half up, so 193.5 becomes 194. The bill does not say how odd counts round. */
export function roundHalfUp(x: number): number {
  return Math.floor(x + 0.5);
}

export function uniformSeats(current: number): number {
  return roundHalfUp(current * UNIFORM_FACTOR);
}

/** Sainte-Lague highest averages with a floor of one seat per state. */
export function sainteLague(list: { code: string; pop: number }[], total: number): Record<string, number> {
  const seats: Record<string, number> = {};
  for (const s of list) seats[s.code] = 1;
  let left = total - list.length;
  while (left-- > 0) {
    let best = list[0];
    let bq = -1;
    for (const s of list) {
      const q = s.pop / (2 * seats[s.code] + 1);
      if (q > bq) {
        bq = q;
        best = s;
      }
    }
    seats[best.code]++;
  }
  return seats;
}

export interface Model {
  list: StateRecord[];
  /** Seats per state under the chosen rule. */
  seats: Record<string, number>;
  /** Seats per state under the uniform rule. */
  uniform: Record<string, number>;
  total: number;
  nowTotal: number;
  popTotal: number;
  /** Seats that move between states under the population rule vs uniform (Lok Sabha only). */
  moved: number;
}

export function buildModel(chamber: Chamber, rule: Rule, states: StateRecord[] = STATES): Model {
  const list = states.filter((s) => seatsToday(s, chamber) != null);
  const uniform: Record<string, number> = {};
  for (const s of list) uniform[s.code] = uniformSeats(seatsToday(s, chamber)!);
  const total = list.reduce((a, s) => a + uniform[s.code], 0);
  let seats = uniform;
  let moved = 0;
  if (chamber === "ls") {
    const pop = sainteLague(
      list.map((s) => ({ code: s.code, pop: s.population2011 })),
      total,
    );
    for (const s of list) moved += Math.max(0, pop[s.code] - uniform[s.code]);
    if (rule === "pop") seats = pop;
  }
  const nowTotal = list.reduce((a, s) => a + seatsToday(s, chamber)!, 0);
  const popTotal = list.reduce((a, s) => a + s.population2011, 0);
  return { list, seats, uniform, total, nowTotal, popTotal, moved };
}
