// Where the dots of a timeline stand when some would overlap. Marks of one height that would
// overlap make a block: a row where the band is wide, else a rectangle or a column, its rows centred
// on the height they share, so that it reads at that height and near its day. Blocks keep to their
// band, with a gap wider than the one between a block's own dots.

/** A mark at its true place, and the band (a year) it must stay in. */
export interface Mark<T> {
  readonly of: T;
  readonly x: number;
  readonly y: number;
  readonly lo: number;
  readonly hi: number;
}
/** Where its dot is drawn. */
export interface Spot<T> {
  readonly of: T;
  readonly cx: number;
  readonly cy: number;
}
/** A block as laid out: each mark's place about its middle, and half its width between centres. */
interface Shape<T> {
  readonly marks: readonly [Mark<T>, ...Mark<T>[]];
  readonly want: number;
  readonly cells: readonly { readonly dx: number; readonly dy: number }[];
  readonly half: number;
}

/** The shares of the gap between blocks to settle for, in turn, before a block is made narrower. */
const SHARES = [1, 0.9, 0.8, 0.7, 0.6, 0.5] as const;

/**
 * A dot of radius `r` for each mark, `pad` from its neighbours in a block. The blocks of one height
 * are `between` apart where the band has the room, and half that before a block is made narrower.
 * Dots of different heights are moved apart only where they would touch.
 */
export function dodge<T>(
  marks: readonly Mark<T>[],
  r: number,
  pad: number,
  between: number,
): Spot<T>[] {
  const pitch = 2 * r + pad;
  // Marks of one band and one height whose dots would overlap, in the order of their days.
  const blocks = marks
    .toSorted((a, b) => a.x - b.x)
    .reduce<[Mark<T>, ...Mark<T>[]][]>((all, m) => {
      const own = all.findLast((b) => b[0].y === m.y && b[0].lo === m.lo);
      return own !== undefined && m.x - (own.at(-1)?.x ?? m.x) < 2 * r
        ? all.map((b) => (b === own ? [...b, m] : b))
        : [...all, [m]];
    }, []);
  /** The widest number of columns under `cols` that leaves a block of `n` a full rectangle. */
  const narrower = (n: number, cols: number): number =>
    Array.from({ length: cols - 1 }, (_, i) => cols - 1 - i).find((c) => n % c === 0) ?? 1;
  const shape = (block: [Mark<T>, ...Mark<T>[]], cols: number): Shape<T> => ({
    marks: block,
    want: block.reduce((sum, m) => sum + m.x, 0) / block.length,
    cells: block.map((_, i) => ({
      dx: ((i % cols) - (cols - 1) / 2) * pitch,
      dy: (Math.floor(i / cols) - (block.length / cols - 1) / 2) * pitch,
    })),
    half: ((cols - 1) / 2) * pitch,
  });
  /** How far right of `a`'s middle `b`'s must be for each dot of one to clear each of the other by `pad`. */
  const apart = (a: Shape<T>, b: Shape<T>): number =>
    Math.max(
      -Infinity,
      ...a.cells.flatMap((p) =>
        b.cells.flatMap((q) => {
          const dy = a.marks[0].y + p.dy - b.marks[0].y - q.dy;
          return Math.abs(dy) < pitch ? [p.dx - q.dx + Math.sqrt(pitch ** 2 - dy ** 2)] : [];
        }),
      ),
    );

  /**
   * The middles of one band's blocks, left to right, `gap` between those of one height and `pad`
   * between the pairs of `crossing`: as near their days as that allows, or nothing if the band
   * cannot hold them.
   */
  function settle(
    shapes: readonly Shape<T>[],
    gap: number,
    crossing: readonly (readonly [number, number])[] = [],
  ): number[] | undefined {
    const need = (i: number, j: number): number => {
      const [a, b] = [shapes[i], shapes[j]];
      if (a === undefined || b === undefined) return -Infinity;
      // Blocks of one height stand clear of each other as boxes, so that each reads as its own.
      if (a.marks[0].y === b.marks[0].y) return a.half + b.half + 2 * r + gap;
      return crossing.some(([k, l]) => k === i && l === j) ? apart(a, b) : -Infinity;
    };
    const lo = shapes.map((s) => s.marks[0].lo + gap / 2 + s.half + r);
    const hi = shapes.map((s) => s.marks[0].hi - gap / 2 - s.half - r);
    const rightward = (from: readonly number[]): number[] =>
      from.reduce<number[]>(
        (done, p, j) => [...done, Math.max(lo[j] ?? p, p, ...done.map((q, i) => q + need(i, j)))],
        [],
      );
    const leftward = (from: readonly number[]): number[] =>
      from.reduceRight<number[]>(
        (done, p, i) => [
          Math.min(hi[i] ?? p, p, ...done.map((q, k) => q - need(i, i + 1 + k))),
          ...done,
        ],
        [],
      );
    const wants = shapes.map((s) => s.want);
    // Each block at its day or later, then at its day or earlier: both fit if either does, and so
    // does their mean, which shares a shift between the blocks that cause it.
    const late = leftward(rightward(wants));
    if (late.some((p, i) => p < (lo[i] ?? p) - 0.01)) return undefined;
    const early = rightward(leftward(wants));
    const at = late.map((p, i) => (p + (early[i] ?? p)) / 2);
    // Dots of two heights that touch there are held apart, and the band settled again.
    const touching = shapes
      .flatMap((a, i) => shapes.slice(i + 1).map((b, k) => [a, b, i, i + 1 + k] as const))
      .find(
        ([a, b, i, j]) =>
          a.marks[0].y !== b.marks[0].y &&
          !crossing.some(([k, l]) => k === i && l === j) &&
          a.cells.some((p) =>
            b.cells.some(
              (q) =>
                Math.hypot(
                  (at[i] ?? 0) + p.dx - (at[j] ?? 0) - q.dx,
                  a.marks[0].y + p.dy - b.marks[0].y - q.dy,
                ) <
                2 * r + pad / 2,
            ),
          ),
      );
    return touching === undefined
      ? at
      : settle(shapes, gap, [...crossing, [touching[2], touching[3]]]);
  }

  /** One band's blocks with `cols[i]` columns each, made narrower one at a time until they fit. */
  function fit(band: readonly [Mark<T>, ...Mark<T>[]][], cols: readonly number[]): Spot<T>[] {
    const shapes = band.map((b, i) => shape(b, cols[i] ?? 1));
    // The block of fewest marks first, as its column is the shortest.
    const next = band
      .map((b, i) => ({ i, n: b.length, cols: cols[i] ?? 1 }))
      .filter((b) => b.cols > 1)
      .toSorted((a, b) => a.n - b.n || b.i - a.i)[0];
    // Columns that still do not fit give up the gap between blocks.
    const settled = (next === undefined ? [...SHARES, 0.25, 0] : SHARES)
      .map((share) => settle(shapes, between * share))
      .find((at) => at !== undefined);
    if (settled === undefined && next !== undefined)
      return fit(
        band,
        cols.map((c, i) => (i === next.i ? narrower(next.n, c) : c)),
      );
    return shapes.flatMap((s, i) =>
      s.marks.map((m, k) => ({
        of: m.of,
        // Where even columns do not fit, each block at its own day, inside the band.
        cx:
          (settled?.[i] ?? Math.max(m.lo + r, Math.min(m.hi - r, s.want))) + (s.cells[k]?.dx ?? 0),
        cy: m.y + (s.cells[k]?.dy ?? 0),
      })),
    );
  }

  return [...new Set(blocks.map((b) => b[0].lo))].flatMap((lo) => {
    const band = blocks.filter((b) => b[0].lo === lo);
    return fit(
      band,
      band.map((b) => {
        // A row where it takes up to half the band, and two columns anywhere.
        const most = Math.max(2, Math.floor(((b[0].hi - b[0].lo) / 2 - 2 * r) / pitch) + 1);
        return narrower(b.length, Math.min(b.length, most) + 1);
      }),
    );
  });
}
