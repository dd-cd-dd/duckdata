import { change } from "../../../palette";
import { quantile, stateOf, type Region } from "../data";
import type { Comparison, County } from "./load";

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

/** Class widths a span can take: the smallest whose UP classes cover 85% of the changes' sizes. */
const STEPS = [0.025, 0.05, 0.1, 0.25, 0.5, 1] as const;

interface Counted {
  readonly county: County;
  readonly change: number;
  /** Histogram bar: 0 is everything below the scale, BARS - 1 everything above it. */
  readonly bin: number;
}

interface StateRow {
  readonly fips: string;
  readonly name: string;
  readonly counties: number;
  readonly fewer: number;
  readonly median: number;
}

export interface Model {
  /** Width of one colour class, as a fraction: the scale runs from -DOWN * step to +UP * step. */
  readonly step: number;
  readonly counted: readonly Counted[];
  /** Counties per histogram bar. */
  readonly bins: readonly number[];
  readonly fewer: number;
  /** Counties with no comparable figure, by reason. */
  readonly without: readonly County[];
  readonly states: readonly StateRow[];
  /** The four Census regions, most counties with fewer jobs (as a share) first. */
  readonly regions: readonly {
    readonly name: Region;
    readonly counties: number;
    readonly fewer: number;
  }[];
}

export function buildModel(comparison: Comparison): Model {
  const changes = comparison.counties.flatMap((county) =>
    county.outcome.kind === "change" ? [{ county, change: county.outcome.change }] : [],
  );
  const spread = changes.map((c) => Math.abs(c.change)).sort((a, b) => a - b);
  const p85 = spread[Math.floor(0.85 * (spread.length - 1))] ?? 0;
  const step = STEPS.find((s) => s * UP >= p85) ?? 1;
  const counted = changes.map(({ county, change }): Counted => ({
    county,
    change,
    bin: Math.max(0, Math.min(BARS - 1, Math.floor((change / step) * SPLIT) + DOWN * SPLIT + 1)),
  }));
  const bins = Array.from({ length: BARS }, () => 0);
  for (const c of counted) bins[c.bin] = (bins[c.bin] ?? 0) + 1;
  const byState = new Map<string, Counted[]>();
  for (const c of counted) {
    const fips = c.county.id.slice(0, 2);
    byState.set(fips, [...(byState.get(fips) ?? []), c]);
  }
  return {
    step,
    counted,
    bins,
    fewer: counted.filter((c) => c.change < 0).length,
    without: comparison.counties.filter((c) => c.outcome.kind === "none"),
    states: [...byState]
      .map(([fips, list]) => ({
        fips,
        name: stateOf(fips).name,
        counties: list.length,
        fewer: list.filter((c) => c.change < 0).length,
        median: quantile(
          list.map((c) => c.change),
          0.5,
        ),
      }))
      .sort((a, b) => b.fewer / b.counties - a.fewer / a.counties || a.name.localeCompare(b.name)),
    regions: (["Northeast", "Midwest", "South", "West"] as const)
      .map((name) => {
        const list = counted.filter((c) => stateOf(c.county.id).region === name);
        return { name, counties: list.length, fewer: list.filter((c) => c.change < 0).length };
      })
      .sort((a, b) => b.fewer / b.counties - a.fewer / a.counties),
  };
}

/** The colour of a change: its class, clamped to the end classes. */
export function colorOf(change: number, step: number): string {
  const k = Math.max(-DOWN, Math.min(UP - 1, Math.floor(change / step))) + DOWN;
  return COLORS[k] ?? COLORS[0] ?? "";
}

/** The colour of a histogram bar. */
export const binColor = (bin: number): string =>
  COLORS[Math.max(0, Math.min(DOWN + UP - 1, Math.floor((bin - 1) / SPLIT)))] ?? "";
