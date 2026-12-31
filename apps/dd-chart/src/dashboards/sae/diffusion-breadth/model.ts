import { loadDiffusion, type Month } from "../data";

/** A run of months with the 12-month states index under 50. */
export interface Spell {
  readonly from: Month;
  to: Month;
  /** Months under 50 inside the spell. */
  below: number;
  /** The months under 50 with the lowest 12-month index, the earliest if tied. */
  statesLow: Month;
  metrosLow: Month;
}

export interface Diffusion {
  /** Every month, ascending and without gaps. */
  readonly months: readonly Month[];
  readonly spells: readonly Spell[];
  readonly latest: Month;
}

/** A spell carries on across up to this many months back at 50 or over. */
const GAP = 2;

export async function loadSpells(): Promise<Diffusion> {
  const months = await loadDiffusion();
  const latest = months.at(-1);
  if (latest === undefined) throw new Error("diffusion_index has no months");

  const spells: Spell[] = [];
  for (const m of months) {
    if (m.index.states[12] >= 50) continue;
    const open = spells.at(-1);
    if (open === undefined || m.t - open.to.t > GAP + 1) {
      spells.push({ from: m, to: m, below: 1, statesLow: m, metrosLow: m });
      continue;
    }
    open.to = m;
    open.below += 1;
    if (m.index.states[12] < open.statesLow.index.states[12]) open.statesLow = m;
    if (m.index.msas[12] < open.metrosLow.index.msas[12]) open.metrosLow = m;
  }
  return { months, spells, latest };
}

export const formatIndex = (v: number): string => v.toFixed(1);
