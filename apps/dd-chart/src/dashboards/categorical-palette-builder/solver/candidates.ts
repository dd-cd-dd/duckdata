import chroma from "chroma-js";
import { LIMIT, type Axis, type Space } from "../../palette/space";
import { labOf, parseHex, type Hex } from "../../palette/colour";

// The colours the solver chooses from. CIEDE2000 gives a distance between two colours but no space
// to walk through, so the solid of colours a screen shows is sampled, at points about equally far
// apart in CIEDE2000 itself: an even grid in CIELAB would crowd the vivid colours, which the
// formula holds closer together than CIELAB does.

/** A hue in degrees, 0 up to 360, or that of a colour too grey to have one. */
export type Hue = number | "none";

/** A colour as a screen shows it: its figures are those of `hex`, not of the point it was rounded from. */
export interface Sampled extends Readonly<Record<Axis, number>> {
  readonly hex: Hex;
}

/**
 * Below this chroma a colour counts as grey: one step of one sRGB channel turns the hue of such a
 * colour by 8 degrees or more, further than the hues the solver tells apart.
 */
export const GREY = 5;

export const hueOf = ({ h, c }: Sampled): Hue => (c < GREY ? "none" : h);

/**
 * Degrees between two hues, the short way round: 0 to 180. A grey is as far as can be from every
 * hue and at 0 from another grey, so it cannot pass for a near hue.
 */
export function hueBetween(a: Hue, b: Hue): number {
  if (a === "none" || b === "none") return a === b ? 0 : 180;
  const turn = Math.abs(a - b) % 360;
  return Math.min(turn, 360 - turn);
}

export function sampled(hex: Hex): Sampled {
  const [l, a, b] = labOf(hex);
  const c = Math.hypot(a, b);
  // Rounding leaves a pure grey with a trace of a* and b*, and so with any hue at all. It is given
  // 0, as in the builder's own grid, so that a hue range has the same greys in both.
  const h = c < 1e-6 ? 0 : ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360;
  return { hex, h, c, l };
}

/** How much CIELAB lightness, chroma, and length along a hue circle one CIEDE2000 unit covers, about. */
export const unit = {
  l: (l: number): number => 1 + (0.015 * (l - 50) ** 2) / Math.sqrt(20 + (l - 50) ** 2),
  c: (c: number): number => 1 + 0.045 * c,
  h: (c: number): number => 1 + 0.015 * c,
} as const;

/** Values from 0 to the axis's limit, each `spacing` CIEDE2000 units from the next. */
function ladder(axis: "l" | "c", spacing: number): readonly number[] {
  const steps: number[] = [];
  for (let at = 0; at < LIMIT[axis]; at += spacing * unit[axis](at)) steps.push(at);
  return [...steps, LIMIT[axis]];
}

/** The turn in hue that moves a colour of that chroma by so many CIEDE2000 units, about. */
export const degrees = (distance: number, c: number): number =>
  Math.max(-180, Math.min(180, ((180 / Math.PI) * distance * unit.h(c)) / Math.max(c, 0.01)));

/** The hues of one circle, the first at `from` degrees. */
function circle(c: number, spacing: number, from: number): readonly number[] {
  const count = Math.max(1, Math.round((2 * Math.PI * c) / (spacing * unit.h(c))));
  return Array.from({ length: count }, (_, i) => (from + (360 * i) / count) % 360);
}

/**
 * Adds the screen's colour at a point. Past the most vivid colour of its hue and lightness that is
 * the one its channels are cut off to, unless the chroma `inside` is past it too: so just one layer
 * of the points outside the solid is laid on its surface, where the colours furthest from the
 * others are. Two points may be one colour.
 */
function add(to: Map<Hex, Sampled>, h: number, c: number, l: number, inside = c): void {
  const colour = chroma.hcl(h, c, l);
  if (colour.clipped() && (inside === c || chroma.hcl(h, inside, l).clipped())) return;
  const hex = parseHex(colour.hex());
  if (hex !== undefined && !to.has(hex)) to.set(hex, sampled(hex));
}

/**
 * The twelve edges of the cube of screen colours, from white and black to the six most vivid ones.
 * These are the furthest from all others, and the circles need not touch them.
 */
const EDGES: readonly Hex[] = Array.from({ length: 18 }, (_, i) => 15 * i).flatMap((along) =>
  [0, 255].flatMap((x) =>
    [0, 255].flatMap((y) =>
      [chroma.rgb(along, x, y), chroma.rgb(x, along, y), chroma.rgb(x, y, along)].flatMap(
        (colour) => parseHex(colour.hex()) ?? [],
      ),
    ),
  ),
);

const solids = new Map<number, ReadonlyMap<Hex, Sampled>>();

/** The whole solid, the same for every palette and space, so made once for each spacing. */
function solid(spacing: number): ReadonlyMap<Hex, Sampled> {
  const made = solids.get(spacing);
  if (made !== undefined) return made;
  const out = new Map(EDGES.map((hex) => [hex, sampled(hex)]));
  const cs = ladder("c", spacing);
  for (const [i, l] of ladder("l", spacing).entries())
    for (const [j, c] of cs.entries()) {
      // Every other circle is turned by half a step, so that its points face the gaps of the next.
      const turn = (i + j) % 2 === 0 ? 0 : degrees(spacing / 2, c);
      for (const h of circle(c, spacing, turn)) add(out, h, c, l, cs[j - 1]);
    }
  solids.set(spacing, out);
  return out;
}

/**
 * The whole solid of colours, and more of them where an answer is likely to lie: on the limits of
 * the space, which a range narrower than the spacing might otherwise hold no sample of, and at the
 * hue to stay close to. Colours outside the space are kept, as restrictions and not the sampling
 * rule them out: that is how the solver can tell which limit is in the way.
 */
export function sampleSolid(space: Space, hue: Hue, spacing: number): readonly Sampled[] {
  const out = new Map(solid(spacing));
  const ls = ladder("l", spacing);
  const cs = ladder("c", spacing);
  for (const l of space.l)
    for (const [j, c] of cs.entries())
      for (const h of circle(c, spacing, 0)) add(out, h, c, l, cs[j - 1]);
  for (const c of space.c)
    for (const l of ls) for (const h of circle(c, spacing, 0)) add(out, h, c, l);
  for (const h of [...space.h, ...(hue === "none" ? [] : [hue])])
    for (const l of [...ls, ...space.l])
      for (const [j, c] of [...cs, ...space.c].entries()) add(out, h, c, l, cs[j - 1]);
  return [...out.values()];
}

/** Around each colour, the 26 others of a grid with a third of the spacing the colours had. */
export function sampleAround(colours: readonly Sampled[], spacing: number): readonly Sampled[] {
  const out = new Map<Hex, Sampled>();
  const third = [-spacing / 3, 0, spacing / 3] as const;
  for (const { h, c, l } of colours)
    for (const dl of third)
      for (const dc of third)
        for (const dh of third) {
          const to = Math.max(0, c + dc * unit.c(c));
          // Past the surface of the solid is close by here, so every such point is laid on it.
          add(out, (h + degrees(dh, c) + 360) % 360, to, l + dl * unit.l(l), 0);
        }
  return [...out.values()];
}

/** Every colour a screen shows within so many steps of this one on each channel, itself included. */
export function neighbours({ hex }: Sampled, steps: number): readonly Sampled[] {
  const [red, green, blue] = chroma(hex).rgb();
  const near = (channel: number): readonly number[] =>
    Array.from({ length: 2 * steps + 1 }, (_, i) => channel - steps + i).filter(
      (value) => value >= 0 && value <= 255,
    );
  return near(red).flatMap((r) =>
    near(green).flatMap((g) =>
      near(blue).flatMap((b) => {
        const colour = parseHex(chroma.rgb(r, g, b).hex());
        return colour === undefined ? [] : [sampled(colour)];
      }),
    ),
  );
}
