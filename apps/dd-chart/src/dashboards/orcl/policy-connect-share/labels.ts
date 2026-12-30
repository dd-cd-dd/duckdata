import { textWidth } from "../format";

// Where the chart's words go. Everything is in px of the plot: x from its left, y from its top, and
// a slot is the width one quarter takes.

/** The height of a line of mark-label text, as Annotation.svelte leads it. */
export const LINE = 14;
/** The space an annotation keeps from what is under it, and from what is beside it. */
const GAP = 12;
const BESIDE = 8;
/** How far inside its own quarter's slot an annotation starts. */
const INSET = 4;

/** A phrase about one quarter, to stand above it. */
export interface Note {
  /** The quarter it points at, counted from the first. */
  readonly slot: number;
  /** Which way the text runs from that quarter. */
  readonly side: "left" | "right";
  /** The same thing said in more and narrower lines each time: the first that fits is drawn. */
  readonly wordings: readonly (readonly string[])[];
}

export interface PlacedNote {
  /** The left of its text and the baseline of its first line. */
  readonly x: number;
  readonly y: number;
  readonly lines: readonly string[];
  /** What it points at: the top of its quarter's column. */
  readonly to: { readonly x: number; readonly y: number };
}

/**
 * Stands each note on whatever is under it, in the order given, so the first has the pick of the
 * room: `sky` is the top of what is drawn in each slot (−Infinity where nothing may stand), and a
 * placed note becomes part of it for the next. A wording starts just inside its quarter's slot and,
 * where it does not fit there, is slid back a slot at a time for as long as its quarter stays under it. It
 * fits between 0 and `right` and under `ceiling`; a note with no wording that fits is left out.
 */
export function placeNotes(
  notes: readonly Note[],
  sky: readonly number[],
  slot: number,
  ceiling: number,
  right: number,
): PlacedNote[] {
  const roof = [...sky];
  return notes.flatMap((note): PlacedNote[] => {
    const point = (note.slot + 0.5) * slot;
    for (const lines of note.wordings) {
      const width = Math.max(...lines.map(textWidth));
      const slides = Math.max(0, Math.floor((width - slot / 2) / slot));
      for (let slide = 0; slide <= slides; slide++) {
        const x =
          note.side === "right"
            ? (note.slot - slide) * slot + INSET
            : (note.slot + 1 + slide) * slot - INSET - width;
        if (x < 0 || x + width > right) continue;
        // On the side it starts from it keeps to its own slot; on the other it keeps its distance.
        const [a, b] =
          note.side === "right"
            ? [note.slot - slide, Math.ceil((x + width + BESIDE) / slot)]
            : [Math.floor((x - BESIDE) / slot), note.slot + 1 + slide];
        const top = Math.min(...roof.slice(Math.max(0, a), b)) - GAP - lines.length * LINE;
        if (top < ceiling) continue;
        roof.fill(top, Math.max(0, a), b);
        return [{ x, y: top + LINE - 3, lines, to: { x: point, y: sky[note.slot] ?? 0 } }];
      }
    }
    return [];
  });
}

/** How many slots `text` takes with a little room either side. */
export const spanOf = (text: string, slot: number): number =>
  Math.ceil((textWidth(text) + 12) / slot);

/** The room a line of mark-label text takes over and under its baseline, with a little air. */
const OVER = 12;
const UNDER = 5;

/**
 * Where `text` lies level inside a band, between slots `from` and `to`: the middle of the tallest
 * stretch that is clear over its whole width, as [x of its centre, its baseline], or nothing where
 * no stretch is tall enough. `floor` and `roof` are the band's lower and upper edge in each slot.
 * A gridline drawn over the band at one of the `levels` would strike the text through, so there
 * the text moves the least way, up or down, that takes it clear of the line and keeps it in the band.
 */
export function placeInside(
  text: string,
  slot: number,
  floor: readonly number[],
  roof: readonly number[],
  levels: readonly number[],
  from = 0,
  to = floor.length,
): readonly [x: number, y: number] | undefined {
  const span = spanOf(text, slot);
  const struck = (y: number): number | undefined =>
    levels.find((level) => level > y - OVER && level < y + UNDER);
  let best: { readonly clear: number; readonly at: readonly [number, number] } | undefined;
  for (let s = from; s + span <= to; s++) {
    const [low, high] = [
      Math.min(...floor.slice(s, s + span)),
      Math.max(...roof.slice(s, s + span)),
    ];
    if (low - high < LINE + 6 || low - high <= (best?.clear ?? 0)) continue;
    const middle = (low + high) / 2 + 4;
    const line = struck(middle);
    const [y] =
      line === undefined
        ? [middle]
        : [line - UNDER, line + OVER]
            .filter((y) => y - OVER >= high && y + UNDER <= low && struck(y) === undefined)
            .toSorted((a, b) => Math.abs(a - middle) - Math.abs(b - middle));
    best = { clear: low - high, at: [(s + span / 2) * slot, y ?? middle] };
  }
  return best?.at;
}
