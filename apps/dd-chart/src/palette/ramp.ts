import chroma from "chroma-js";
import type { CssColor, CyclicContinuous, Diverging, MultiSequential, Sequential } from "./types";

/**
 * Spreads the stops evenly from low to high and mixes neighbours linearly in sRGB, as "#rrggbb".
 * Outside, a ramp keeps its end colour; a loop runs from the last stop to the first and repeats.
 * Not chroma.scale: it paints NaN grey, and its cache gives close values whichever came first.
 * Throws on fewer than two stops, and on NaN: a missing value is the chart's to draw, not a colour.
 */
function ramp(
  stops: readonly CssColor[],
  low: number,
  high: number,
  ends: "clamp" | "loop" = "clamp",
): (d: number) => CssColor {
  if (stops.length < 2) {
    throw new RangeError(`A ramp needs two or more stops, not ${String(stops.length)}`);
  }
  const colors = (ends === "loop" ? [...stops, ...stops.slice(0, 1)] : stops).map((stop) =>
    chroma(stop),
  );
  return (d) => {
    const share = (d - low) / (high - low);
    const within = ends === "loop" ? share - Math.floor(share) : Math.min(Math.max(share, 0), 1);
    const at = within * (colors.length - 1);
    const from = colors[Math.floor(at)];
    const to = colors[Math.ceil(at)];
    // Only NaN, or an infinite place on a loop, falls on no stop.
    if (from === undefined || to === undefined) throw new RangeError(`No colour for ${String(d)}`);
    return chroma.mix(from, to, at - Math.floor(at), "rgb").hex("rgb");
  };
}

/** Bins are fifths of the way to 1, so they never reach a tail. */
const BINS = 5;

/**
 * The stops run from dark to light, and the scale the other way: 0 is the last stop and `end` the
 * first. `end` puts 1 at the map's clearest colour, and is 1 for a map without a dark tail.
 */
export function sequential(stops: readonly CssColor[], end: number): Sequential {
  const continuous = ramp(stops, end, 0);
  return { discrete: (d) => continuous(d / BINS), continuous };
}

/**
 * 0 is the middle of the stops: the middle stop, or an even mix of the two there. The outer stops are
 * at ±`end`, which puts ±1 at the map's clearest colours.
 */
export function diverging(stops: readonly CssColor[], end: number): Diverging {
  const continuous = ramp(stops, -end, end);
  return { discrete: (d) => continuous(d / BINS), continuous };
}

/**
 * Both ramps in one list, the lower first. They are not mixed where they meet, as the colours jump
 * there: 0 is the first colour of the upper one. The outer stops are at ±`end`.
 */
export function multiSequential(stops: readonly CssColor[], end: number): MultiSequential {
  const half = stops.length / 2;
  const lower = ramp(stops.slice(0, Math.ceil(half)), -end, 0);
  const upper = ramp(stops.slice(Math.floor(half)), 0, end);
  const continuous = (d: number): CssColor => (d < 0 ? lower(d) : upper(d));
  return { discrete: (d) => continuous(d / BINS), continuous };
}

/** One turn is 0 to 1. The stops are one whole loop, without the first repeated at the end. */
export function cyclic(stops: readonly CssColor[]): CyclicContinuous {
  return ramp(stops, 0, 1, "loop");
}
