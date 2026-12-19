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

/** CIEDE2000 colour difference: 0 for the same colour, 100 from black to white. The page's one distance. */
export const deltaE = (a: Hex, b: Hex): number => chroma.deltaE(a, b);

/** CIELAB lightness L*, 0 (black) to 100 (white): the L of the builder's H, C and L. */
export const lightness = (colour: Hex): number => chroma(colour).lab()[0];

/** Mean CIEDE2000 over every pair of the colours; 0 for fewer than two. */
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
