import chroma from "chroma-js";
import { labOf, parseHex, type Hex, type Lab } from "../../palette/colour";
import type { Axis } from "../../palette/space";

// Every colour a screen shows within a small box around one: so many degrees of hue, so much chroma
// and so much lightness either way. They are the 16.7 million "#rrggbb" themselves, so nothing is
// cut off at the edge of sRGB or rounded afterwards, and the box needs no tolerance.

/** How far a colour may move on each axis, either way. */
export type Ranges = Readonly<Record<Axis, number>>;

/**
 * Below this chroma, hue says nothing: one step of one channel turns it by 40 degrees and more. Such
 * a colour is in every hue range, and every hue is in its own.
 */
export const HUELESS = 1;

export const hexOf = (channels: number): Hex => {
  const hex = parseHex(chroma(channels).hex());
  if (hex === undefined) throw new Error(`No colour has the number ${String(channels)}`);
  return hex;
};

const CUT = 216 / 24389;
const SLOPE = 24389 / 27;
/** CIELAB's curve on the way there, and back. */
const curve = (t: number): number => (t > CUT ? Math.cbrt(t) : (SLOPE * t + 16) / 116);
const uncurve = (f: number): number => (f ** 3 > CUT ? f ** 3 : (116 * f - 16) / SLOPE);

/** How much light each of a channel's 256 values gives, 0 to 1. */
const LIGHT = Float64Array.from({ length: 256 }, (_, i) =>
  i <= 10 ? i / 255 / 12.92 : ((i / 255 + 0.055) / 1.055) ** 2.4,
);
/**
 * X, Y and Z of full red, green and blue, as shares of white, read back from chroma-js: a sum of the
 * three and the curve give its own CIELAB, without a colour object for each.
 */
const [RED, GREEN, BLUE] = (["#ff0000", "#00ff00", "#0000ff"] as const).map((hex) => {
  const [l, a, b] = labOf(hex);
  const y = (l + 16) / 116;
  return { x: uncurve(y + a / 500), y: uncurve(y), z: uncurve(y - b / 200) };
});

/** The first of a channel's values that gives at least so much light. */
function firstAt(light: number): number {
  let [low, high] = [0, 256];
  while (low < high) {
    const middle = (low + high) >> 1;
    if ((LIGHT[middle] ?? 1) < light) low = middle + 1;
    else high = middle;
  }
  return low;
}

export interface Candidates {
  /** Each as one number, 0xrrggbb. */
  readonly channels: readonly number[];
  readonly labs: readonly Lab[];
}

/** The colours of the box, the one at its centre included. */
export function within(centre: Hex, { h, c, l }: Ranges): Candidates {
  const [l0, a0, b0] = labOf(centre);
  const c0 = Math.hypot(a0, b0);
  const turn = Math.atan2(b0, a0);
  const slack = 1e-9;
  const [nearest, furthest] = [Math.max(0, c0 - c), c0 + c];
  const half = c0 < HUELESS || nearest < HUELESS || h >= 180 ? Math.PI : (h * Math.PI) / 180;
  // The least and greatest a* and b* of the box: at its corners, or where its arc crosses an axis.
  const angles = [
    turn - half,
    turn + half,
    ...Array.from({ length: 9 }, (_, i) => ((i - 4) * Math.PI) / 2).filter(
      (angle) => Math.abs(angle - turn) <= half,
    ),
  ];
  const ends = (of: (angle: number) => number): readonly [number, number] => {
    const all = angles.flatMap((angle) => [nearest * of(angle), furthest * of(angle)]);
    return [Math.min(...all), Math.max(...all)];
  };
  const [aLow, aHigh] = ends(Math.cos);
  const [bLow, bHigh] = ends(Math.sin);
  const [yLow, yHigh] = [(l0 - l + 16) / 116, (l0 + l + 16) / 116];
  const spans = [
    { of: "x", low: uncurve(yLow + aLow / 500), high: uncurve(yHigh + aHigh / 500) },
    { of: "y", low: uncurve(yLow), high: uncurve(yHigh) },
    { of: "z", low: uncurve(yLow - bHigh / 200), high: uncurve(yHigh - bLow / 200) },
  ] as const;

  const channels: number[] = [];
  const labs: Lab[] = [];
  if (RED === undefined || GREEN === undefined || BLUE === undefined) return { channels, labs };
  for (let red = 0; red < 256; red++)
    for (let green = 0; green < 256; green++) {
      const [lr, lg] = [LIGHT[red] ?? 0, LIGHT[green] ?? 0];
      const x = lr * RED.x + lg * GREEN.x;
      const y = lr * RED.y + lg * GREEN.y;
      const z = lr * RED.z + lg * GREEN.z;
      const sum = { x, y, z };
      // X, Y and Z each leave a span of blues, so few colours outside the box are looked at.
      let [least, most] = [0, 1];
      for (const { of, low, high } of spans) {
        least = Math.max(least, (low - sum[of]) / BLUE[of]);
        most = Math.min(most, (high - sum[of]) / BLUE[of]);
      }
      if (least > most + slack) continue;
      for (let blue = firstAt(least - slack); blue < 256; blue++) {
        const lb = LIGHT[blue] ?? 0;
        if (lb > most + slack) break;
        const fy = curve(y + lb * BLUE.y);
        const lab: Lab = [
          116 * fy - 16,
          500 * (curve(x + lb * BLUE.x) - fy),
          200 * (fy - curve(z + lb * BLUE.z)),
        ];
        const colourful = Math.hypot(lab[1], lab[2]);
        if (Math.abs(lab[0] - l0) > l + slack || Math.abs(colourful - c0) > c + slack) continue;
        const away = Math.abs(Math.atan2(lab[2], lab[1]) - turn);
        if (
          colourful >= HUELESS &&
          c0 >= HUELESS &&
          (Math.min(away, 2 * Math.PI - away) * 180) / Math.PI > h + slack
        )
          continue;
        channels.push((red << 16) | (green << 8) | blue);
        labs.push(lab);
      }
    }
  return { channels, labs };
}

/** At most so many of them, spread evenly: those on a grid of channel steps through the centre. */
export function thinned(
  { channels, labs }: Candidates,
  centre: Hex | undefined,
  most: number,
): Candidates {
  if (channels.length <= most) return { channels, labs };
  const middle = centre === undefined ? 0 : chroma(centre).num();
  for (let step = 1; ; step++) {
    const kept = channels.flatMap((colour, i) =>
      [16, 8, 0].every(
        (shift) => (((colour >> shift) & 255) - ((middle >> shift) & 255)) % step === 0,
      )
        ? [i]
        : [],
    );
    if (kept.length <= most) return pick({ channels, labs }, kept);
  }
}

/** Those within so many steps of a colour on every channel. */
export const near = ({ channels, labs }: Candidates, to = 0, steps: number): Candidates =>
  pick(
    { channels, labs },
    channels.flatMap((colour, i) =>
      [16, 8, 0].every(
        (shift) => Math.abs(((colour >> shift) & 255) - ((to >> shift) & 255)) <= steps,
      )
        ? [i]
        : [],
    ),
  );

const pick = ({ channels, labs }: Candidates, places: readonly number[]): Candidates => ({
  channels: places.flatMap((i) => channels[i] ?? []),
  labs: places.flatMap((i) => {
    const lab = labs[i];
    return lab === undefined ? [] : [lab];
  }),
});
