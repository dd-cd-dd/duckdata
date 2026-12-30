import { textWidth } from "../format";

// Where the chart's words go. Everything is in px of the plot: x from its left, y from its top, and
// a slot is the width one quarter takes.

/** The height of a line of mark-label text, and the space a note keeps from what is under it. */
export const LINE = 15;
const GAP = 12;
/** The space a note keeps from what is beside it. */
const BESIDE = 8;
/** The most of the plot's width a note may take: a wider wording gives way to the next. */
const WIDEST = 0.6;

/** Words about one quarter, to stand above it. */
export interface Note {
  /** The quarter it points at, counted from the first. */
  readonly slot: number;
  /** Which way the text runs from that quarter. */
  readonly anchor: "start" | "end";
  /** The same thing said in fewer or narrower lines each time: the first that fits is drawn. */
  readonly wordings: readonly (readonly string[])[];
}

export interface PlacedNote {
  readonly x: number;
  readonly anchor: "start" | "end";
  readonly lines: readonly string[];
  /** The baseline of its first line. */
  readonly y: number;
  /** A rule from under the text down to what it points at; `from` is `to` where they touch. */
  readonly leader: { readonly x: number; readonly from: number; readonly to: number };
}

/**
 * Stands each note on whatever is under it, in the order given, so the first has the pick of the
 * room: `sky` is the top of what is drawn in each slot, and a placed note becomes part of it for the
 * next. Of a note's wordings that fit between the plot's sides and under `ceiling`, the first that
 * keeps off the `barrier` slot is drawn, or the first of all where none does; a note with no wording
 * that fits is left out. Also gives the sky as it is with the notes in it.
 */
export function placeNotes(
  notes: readonly Note[],
  sky: readonly number[],
  slot: number,
  ceiling: number,
  barrier: number,
): { readonly placed: readonly PlacedNote[]; readonly roof: readonly number[] } {
  const roof = [...sky];
  const plot = roof.length * slot;
  const placed = notes.flatMap((note): PlacedNote[] => {
    const x = (note.slot + (note.anchor === "start" ? 0 : 1)) * slot;
    const fits = note.wordings.flatMap((lines) => {
      const width = Math.max(...lines.map(textWidth));
      const [left, right] = note.anchor === "start" ? [x, x + width] : [x - width, x];
      const [a, b] = [
        Math.max(0, Math.floor((left - BESIDE) / slot)),
        Math.min(roof.length, Math.ceil((right + BESIDE) / slot)),
      ];
      const top = Math.min(...roof.slice(a, b)) - GAP - lines.length * LINE;
      return left < 0 || right > plot || width > WIDEST * plot || top < ceiling
        ? []
        : [{ lines, a, b, top, crosses: a <= barrier && barrier < b }];
    });
    const fit = fits.find((f) => !f.crosses) ?? fits[0];
    if (fit === undefined) return [];
    roof.fill(fit.top, fit.a, fit.b);
    const [bottom, to] = [fit.top + fit.lines.length * LINE, (sky[note.slot] ?? 0) - 2];
    return [
      {
        x,
        anchor: note.anchor,
        lines: fit.lines,
        y: fit.top + LINE - 3,
        leader: { x: (note.slot + 0.5) * slot, from: Math.min(bottom + 3, to), to },
      },
    ];
  });
  return { placed, roof };
}

/**
 * Where `text` lies level inside a band, between slots `from` and `to`: the middle of the tallest
 * stretch that is clear over its whole width, as [x of its centre, its baseline], or nothing where
 * no stretch is tall enough. `floor` and `roof` are the band's lower and upper edge in each slot.
 */
export function placeInside(
  text: string,
  slot: number,
  floor: readonly number[],
  roof: readonly number[],
  from = 0,
  to = floor.length,
): readonly [x: number, y: number] | undefined {
  const span = Math.ceil((textWidth(text) + 12) / slot);
  let best: { readonly clear: number; readonly at: readonly [number, number] } | undefined;
  for (let s = from; s + span <= to; s++) {
    const [low, high] = [
      Math.min(...floor.slice(s, s + span)),
      Math.max(...roof.slice(s, s + span)),
    ];
    if (low - high >= LINE + 5 && low - high > (best?.clear ?? 0))
      best = { clear: low - high, at: [(s + span / 2) * slot, (low + high) / 2 + 4] };
  }
  return best?.at;
}
