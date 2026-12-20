import { loadDiffusion, type Month, type Span, type Universe } from "../data";
import { diverging } from "../ui";

export const SPANS: readonly Span[] = [12, 6, 3, 1];
export const UNIVERSES: readonly { readonly universe: Universe; readonly name: string }[] = [
  { universe: "states", name: "States" },
  { universe: "msas", name: "Metros" },
];

/** A run of months with the 12-month states index under 50, gaps of up to two months closed. */
export interface Spell {
  readonly from: Month;
  readonly to: Month;
  /** Months under 50 inside the spell. */
  readonly below: number;
  /** The month with the lowest 12-month states index, the earliest if tied. */
  readonly low: Month;
  /** The lowest 12-month metros index over the same months. */
  readonly metroLow: Month;
  /** The month after the spell, when the 12-month states index was back over 50, if any. */
  readonly back: Month | undefined;
  /**
   * The month after `low` from which the 1-month states index stayed over 50 until `back`;
   * undefined where it fell back to 50 or under in between, or the spell has not ended.
   */
  readonly turn: Month | undefined;
}

export interface Diffusion {
  /** Every month, ascending and without gaps. */
  readonly months: readonly Month[];
  readonly spells: readonly Spell[];
  readonly latest: Month;
}

/** Spells are runs under 50 joined across gaps of up to this many months. */
const GAP = 2;

export async function loadSpells(): Promise<Diffusion> {
  const months = await loadDiffusion();
  const latest = months.at(-1);
  if (latest === undefined) throw new Error("diffusion_index has no months");

  // Runs under 50, then each run's lows and the month its 1-month index came back over 50.
  const runs: { from: Month; to: Month; below: number }[] = [];
  for (const m of months) {
    if (m.index.states[12] >= 50) continue;
    const open = runs.at(-1);
    if (open !== undefined && m.t - open.to.t <= GAP + 1) {
      open.to = m;
      open.below += 1;
    } else runs.push({ from: m, to: m, below: 1 });
  }
  const spells = runs.map(({ from, to, below }): Spell => {
    const inside = months.slice(from.t, to.t + 1);
    const lowest = (u: Universe): Month =>
      inside.reduce((a, b) => (b.index[u][12] < a.index[u][12] ? b : a), from);
    const low = lowest("states");
    const back = months[to.t + 1];
    let turn: Month | undefined;
    for (let t = back?.t ?? low.t; t > low.t; t--) {
      const m = months[t];
      if (m === undefined || m.index.states[1] <= 50) break;
      turn = m;
    }
    return {
      from,
      to,
      below,
      low,
      metroLow: lowest("msas"),
      back,
      turn,
    };
  });
  return { months, spells, latest };
}

/** Blue under 50 and green over it, near white at 50. */
const ramp = diverging(50);
export const colourOf = (v: number): string => ramp(v - 50);

export const formatIndex = (v: number): string => v.toFixed(1);
