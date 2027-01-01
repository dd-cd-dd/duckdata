// What the arrow keys do, where more than one chart answers them alike.

/** A grid's arrow keys, as steps in [rows, columns]. */
export const ARROWS: Partial<Record<string, readonly [number, number]>> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

/** Where a key moves a slider of months: arrows a month, Page keys a year; undefined for any other key. */
export function stepMonth(e: KeyboardEvent, from: number, first: number, last: number) {
  const to = {
    ArrowLeft: from - 1,
    ArrowDown: from - 1,
    ArrowRight: from + 1,
    ArrowUp: from + 1,
    PageDown: from - 12,
    PageUp: from + 12,
    Home: first,
    End: last,
  }[e.key];
  if (to === undefined) return undefined;
  e.preventDefault();
  return Math.max(first, Math.min(last, to));
}
