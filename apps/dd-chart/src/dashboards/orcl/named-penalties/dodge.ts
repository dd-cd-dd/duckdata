// Where the dots of a timeline stand when some would overlap. Dots of one height (one sum) in one
// band (one year) make a row along their days, in the order of their days and inside their year.
// Where the year is too narrow for the row (a phone), the row is folded in two, one half a dot over
// the sum's height and one half a dot under it, so each dot can still be counted; only where even
// that is too long do the dots stand closer than they are wide and overlap, a fixed step apart.

/** A mark at its true place, and the band (a year) it must stay in. */
export interface Mark<T> {
  readonly of: T;
  readonly x: number;
  readonly y: number;
  readonly lo: number;
  readonly hi: number;
}
/** Where its dot is drawn, at the mark's own height, and whether the dots of its row overlap. */
export interface Spot<T> {
  readonly of: T;
  readonly cx: number;
  readonly cy: number;
  readonly lapped: boolean;
}

/**
 * A dot of radius `r` for each mark, `pad` clear of the others of its height and band where the
 * band holds them so in one row or in two, else evenly across the band. A dot alone at its height
 * stands at its day. Each row comes back from its first day to its last, so that a later dot is
 * drawn over an earlier.
 */
export function dodge<T>(marks: readonly Mark<T>[], r: number, pad: number): Spot<T>[] {
  const keyOf = (m: Mark<T>): string => `${String(m.lo)} ${String(m.y)}`;
  /** One row of marks along their days, `lift` px off their height. */
  const row = (group: readonly Mark<T>[], lift: number): Spot<T>[] => {
    const first = group[0];
    if (first === undefined) return [];
    const lo = first.lo + r + 1;
    const hi = Math.max(lo, first.hi - r - 1);
    const apart = Math.min(2 * r + pad, (hi - lo) / Math.max(1, group.length - 1));
    // Each dot at its day or later, then at its day or earlier, and the mean of the two, which
    // keeps the order and the gaps and shares a shift between the dots that cause it.
    const later = (xs: readonly number[]): number[] =>
      xs.reduce<number[]>(
        (placed, x) => [...placed, Math.max(x, lo, (placed.at(-1) ?? -Infinity) + apart)],
        [],
      );
    const earlier = (xs: readonly number[]): number[] =>
      xs.reduceRight<number[]>(
        (placed, x) => [Math.min(x, hi, (placed[0] ?? Infinity) - apart), ...placed],
        [],
      );
    const wants = group.map((m) => m.x);
    const [late, early] = [earlier(later(wants)), later(earlier(wants))];
    return group.map((m, i) => ({
      of: m.of,
      cx: ((late[i] ?? m.x) + (early[i] ?? m.x)) / 2,
      cy: m.y + lift,
      lapped: apart < 2 * r,
    }));
  };
  return [...new Set(marks.map(keyOf))].flatMap((key) => {
    const group = marks.filter((m) => keyOf(m) === key).toSorted((a, b) => a.x - b.x);
    const whole = row(group, 0);
    if (whole.every((spot) => !spot.lapped)) return whole;
    // Too long for its year: every other dot goes to a second row, and the two straddle the height.
    const lift = r + pad / 2;
    return [
      ...row(
        group.filter((_, i) => i % 2 === 0),
        -lift,
      ),
      ...row(
        group.filter((_, i) => i % 2 === 1),
        lift,
      ),
    ];
  });
}
