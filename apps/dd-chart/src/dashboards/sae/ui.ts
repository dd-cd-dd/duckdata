import { change } from "../../palette";

// What the sections and charts share in how they look.

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  row: "border-b border-hairline",
  th: "px-2 py-1.5 text-left font-medium whitespace-nowrap",
  thNum: "px-2 py-1.5 text-right font-medium whitespace-nowrap",
  td: "px-2 py-1.5",
  num: "px-2 py-1.5 text-right tabular-nums whitespace-nowrap",
} as const;

/** One line of a tooltip: "Jobs" · "1,234"; a strong one is the figure the chart plots. */
export interface Fact {
  readonly label: string;
  readonly value: string;
  readonly strong?: boolean;
}

/**
 * The handlers that read a chart under the pointer, whose place in the element goes to `at`. A mouse
 * clears the reading as it leaves; a tap's stays, to be read. Give the element touch-pan-y, so a
 * swipe over it still scrolls the page.
 */
export function pointing(at: (x: number, y: number) => void, clear: () => void) {
  const read = (e: PointerEvent & { readonly currentTarget: Element }) => {
    const box = e.currentTarget.getBoundingClientRect();
    at(e.clientX - box.left, e.clientY - box.top);
  };
  return {
    onpointerdown: read,
    onpointermove: read,
    onpointerleave: (e: PointerEvent) => {
      if (e.pointerType === "mouse") clear();
    },
  };
}

/** Where a diverging() scale and its key stop, in multiples of its `clear`: below 0, then above. */
export type Ends = readonly [low: number, high: number];

/**
 * Near white at 0 to the clearest blue at −clear and the clearest green at +clear, for marks on a
 * white field. An end past ±1 goes on darkening to there; the ends' colours are held beyond.
 */
export const diverging =
  (clear: number, [low, high]: Ends = [-1, 1]) =>
  (value: number): string =>
    change(Math.max(low, Math.min(high, value / clear)));
