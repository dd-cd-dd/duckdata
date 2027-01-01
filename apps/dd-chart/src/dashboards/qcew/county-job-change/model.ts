import { change } from "../../../palette";
import { STATES, quantile } from "../data";
import type { County } from "./load";

/**
 * Three colour classes below zero and four above, as more counties grew and they grew by more: a
 * class is as wide, and as strong a colour, on either side. Without the ramp's white middle, every county
 * with fewer jobs is plainly blue and every other one plainly green, however small the change, and
 * none needs a white field to show. The end class stops short of the ramp's near black.
 */
const COLORS: readonly string[] = [-1.1, -0.75, -0.4, 0.4, 0.75, 1.1, 1.45].map(change);
/** Classes below zero, and above it. */
export const DOWN = 3;
export const UP = 4;
/** Histogram bars per colour class. */
export const SPLIT = 2;
/** Histogram bars: SPLIT per class, and one each side for what lies beyond the scale. */
export const BARS = (DOWN + UP) * SPLIT + 2;

/** The colour of a histogram bar and of its counties; the bars beyond the scale take the end classes'. */
export const binColor = (bin: number): string =>
  COLORS[Math.max(0, Math.min(DOWN + UP - 1, Math.floor((bin - 1) / SPLIT)))] ?? "";

interface StateRow {
  readonly fips: string;
  readonly name: string;
  readonly counties: number;
  readonly fewer: number;
  /** NaN when no county compares, as in Connecticut. */
  readonly median: number;
}

export interface Model {
  /** Width of one colour class, as a fraction: the scale runs from -DOWN * step to +UP * step. */
  readonly step: number;
  /** The histogram bar of each county compared, by its id: 0 is everything below the scale. */
  readonly binOf: ReadonlyMap<string, number>;
  /** Counties per histogram bar. */
  readonly bins: readonly number[];
  readonly fewer: number;
  /** Every state, the largest share of counties with fewer jobs first. */
  readonly states: readonly StateRow[];
}

export function buildModel(counties: readonly County[]): Model {
  const counted = counties.flatMap(({ id, change }) =>
    change === undefined ? [] : [{ id, change }],
  );
  // The smallest class width whose UP classes cover 85% of the changes' sizes.
  const p85 = quantile(
    counted.map((c) => Math.abs(c.change)),
    0.85,
  );
  const step = [0.05, 0.1].find((s) => s * UP >= p85) ?? 0.25;
  const binOf = new Map(
    counted.map(({ id, change }) => {
      const bin = Math.floor((change / step) * SPLIT) + DOWN * SPLIT + 1;
      return [id, Math.max(0, Math.min(BARS - 1, bin))];
    }),
  );
  const bins = Array.from({ length: BARS }, () => 0);
  for (const bin of binOf.values()) bins[bin] = (bins[bin] ?? 0) + 1;
  const share = (s: StateRow) => s.fewer / Math.max(1, s.counties);
  return {
    step,
    binOf,
    bins,
    fewer: counted.filter((c) => c.change < 0).length,
    states: [...STATES.values()]
      .map(({ fips, name }) => {
        const changes = counted.filter((c) => c.id.startsWith(fips)).map((c) => c.change);
        const fewer = changes.filter((c) => c < 0).length;
        return { fips, name, counties: changes.length, fewer, median: quantile(changes, 0.5) };
      })
      .sort((a, b) => share(b) - share(a) || a.name.localeCompare(b.name)),
  };
}
