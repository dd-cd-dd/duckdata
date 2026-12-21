import chroma from "chroma-js";

/** A colour as "#rrggbb", lowercase. */
export type Hex = `#${string}`;
/** Seven of something, one per colour of the palette. */
export type Seven<T> = readonly [T, T, T, T, T, T, T];

const isHex = (text: string): text is Hex => /^#[0-9a-f]{6}$/.test(text);

/** Any CSS colour a person might type (alpha dropped), or undefined if it is not one. */
export function parseHex(text: string): Hex | undefined {
  if (!chroma.valid(text)) return undefined;
  const hex = chroma(text).hex("rgb").toLowerCase();
  return isHex(hex) ? hex : undefined;
}

export function seven<T>(items: readonly T[]): Seven<T> {
  const [a, b, c, d, e, f, g, ...rest] = items;
  if (
    a === undefined ||
    b === undefined ||
    c === undefined ||
    d === undefined ||
    e === undefined ||
    f === undefined ||
    g === undefined ||
    rest.length > 0
  )
    throw new Error(`expected 7 items, got ${String(items.length)}`);
  return [a, b, c, d, e, f, g];
}

/** A colour in CIELAB, white at D65: L* 0 (black) to 100 (white), a* and b* around 0 for greys. */
export type Lab = readonly [l: number, a: number, b: number];

const known = new Map<Hex, Lab>();

/** CIELAB of a colour, remembered: a search asks for the same few thousand colours again and again. */
export function labOf(colour: Hex): Lab {
  const seen = known.get(colour);
  if (seen !== undefined) return seen;
  const [l, a, b] = chroma(colour).lab();
  if (known.size >= 100_000) known.clear();
  const lab: Lab = [l, a, b];
  known.set(colour, lab);
  return lab;
}

/**
 * CIEDE2000 between two CIELAB colours, as Sharma, Wu and Dalal (2005) write it out; their 34 test
 * pairs come out to the four decimals printed. Not chroma-js's deltaE, which cuts the result at 100.
 */
export function ciede2000([l1, a1, b1]: Lab, [l2, a2, b2]: Lab): number {
  const radian = Math.PI / 180;
  const sevenths = (chroma: number) => Math.sqrt(chroma ** 7 / (chroma ** 7 + 25 ** 7));
  // a* is stretched for colours near grey, then each colour is a chroma c and a hue h in degrees.
  const stretch =
    1.5 - 0.5 * sevenths((Math.sqrt(a1 * a1 + b1 * b1) + Math.sqrt(a2 * a2 + b2 * b2)) / 2);
  const c1 = Math.sqrt((a1 * stretch) ** 2 + b1 * b1);
  const c2 = Math.sqrt((a2 * stretch) ** 2 + b2 * b2);
  const h1 = (Math.atan2(b1, a1 * stretch) / radian + 360) % 360;
  const h2 = (Math.atan2(b2, a2 * stretch) / radian + 360) % 360;
  // Hues are compared the short way round. A grey has none, but then c1 * c2 is 0 and hue drops out.
  const far = Math.abs(h1 - h2) > 180;
  const turn = h2 - h1 + (far ? (h2 > h1 ? -360 : 360) : 0);
  const hue = (h1 + h2 + (far ? (h1 + h2 < 360 ? 360 : -360) : 0)) / 2;
  const chroma = (c1 + c2) / 2;
  const light = ((l1 + l2) / 2 - 50) ** 2;
  const t =
    1 -
    0.17 * Math.cos((hue - 30) * radian) +
    0.24 * Math.cos(2 * hue * radian) +
    0.32 * Math.cos((3 * hue + 6) * radian) -
    0.2 * Math.cos((4 * hue - 63) * radian);
  const dL = (l2 - l1) / (1 + (0.015 * light) / Math.sqrt(20 + light));
  const dC = (c2 - c1) / (1 + 0.045 * chroma);
  const dH = (2 * Math.sqrt(c1 * c2) * Math.sin((turn / 2) * radian)) / (1 + 0.015 * chroma * t);
  const rotation =
    -2 * sevenths(chroma) * Math.sin(60 * Math.exp(-(((hue - 275) / 25) ** 2)) * radian);
  return Math.sqrt(Math.max(0, dL * dL + dC * dC + dH * dH + rotation * dC * dH));
}

/**
 * CIEDE2000 colour difference, the page's one distance: 0 for the same colour, 100 from black to
 * white, and a little more for a few vivid pairs such as magenta and green.
 */
export const deltaE = (a: Hex, b: Hex): number => ciede2000(labOf(a), labOf(b));

/** CIELAB lightness L*, 0 (black) to 100 (white): the L of the builder's H, C and L. */
export const lightness = (colour: Hex): number => labOf(colour)[0];

/** Mean CIEDE2000 from one colour to each of the others; 0 without others. */
export const averageFrom = (colour: Hex, others: readonly Hex[]): number =>
  others.length === 0
    ? 0
    : others.reduce((sum, other) => sum + deltaE(colour, other), 0) / others.length;

/**
 * Mean CIEDE2000 over every pair of the colours, which is also the mean of each colour's own average
 * to the others; 0 for fewer than two.
 */
export function averageDistance(colours: readonly Hex[]): number {
  const pairs = colours.flatMap((a, i) => colours.slice(i + 1).map((b) => deltaE(a, b)));
  return pairs.length === 0 ? 0 : pairs.reduce((sum, d) => sum + d, 0) / pairs.length;
}

/**
 * The items in the order in which the average distance of the first n never rises with n. Built from
 * the back: the last colour is the one closest to the others in total, then the same among the rest.
 * Dropping that one can only raise the average, which growing the order from the furthest pair
 * cannot promise.
 */
export function byAverageDistance<T extends { readonly hex: Hex }>(items: readonly T[]): T[] {
  let rest = [...items];
  // Of the last two, equally far from each other, the one further from the whole palette leads.
  const total = (item: T, among: readonly T[]) =>
    among.reduce((sum, other) => sum + deltaE(item.hex, other.hex), 0);
  const tail: T[] = [];
  while (rest.length > 2) {
    const among = rest;
    const closest = among.reduce((a, b) => (total(b, among) < total(a, among) ? b : a));
    tail.unshift(closest);
    rest = among.filter((item) => item !== closest);
  }
  return [...rest.toSorted((a, b) => total(b, items) - total(a, items)), ...tail];
}
