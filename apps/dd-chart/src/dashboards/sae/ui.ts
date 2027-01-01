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

const ARROWS: Readonly<Record<string, readonly [x: number, y: number]>> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

/**
 * The handlers that move a chart's reading from the keyboard. `next` is where an arrow leads, by its
 * step right and down, or undefined if it leads nowhere, which leaves the key to the page. Esc and
 * leaving the chart `set` no reading, if `now` is one: a press on the panel beside reads there before
 * focus leaves this one.
 */
export const stepping = <T>(
  now: () => T | undefined,
  next: (x: number, y: number) => T | undefined,
  set: (to: T | undefined) => void,
) => ({
  onkeydown: (e: KeyboardEvent) => {
    // With a modifier the arrows are the browser's: Alt and left goes back a page.
    const arrow = e.altKey || e.ctrlKey || e.metaKey ? undefined : ARROWS[e.key];
    const to = arrow && next(...arrow);
    if (to === undefined && (e.key !== "Escape" || now() === undefined)) return;
    e.preventDefault();
    set(to);
  },
  onblur: () => {
    if (now() !== undefined) set(undefined);
  },
});

/** The item `by` after `now`, held at the ends; from none, the first for a step on, the last for one back. */
export function along<T>(items: readonly T[], now: T | undefined, by: number): T | undefined {
  const at = now === undefined ? -1 : items.indexOf(now);
  return at < 0
    ? items.at(by > 0 ? 0 : -1)
    : items[Math.max(0, Math.min(items.length - 1, at + by))];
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
