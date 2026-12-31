// Classes and placement every chart's markup shares.

/** The focus ring of every chart that takes the keyboard. */
export const FOCUS = "block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink";

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  head: "border-b border-axis",
  row: "border-b border-hairline",
  th: "px-2 py-1.5 text-left font-medium",
  thNum: "px-2 py-1.5 text-right font-medium",
  td: "px-2 py-1",
  num: "px-2 py-1 text-right tabular-nums",
  /** A figure's share or base after it, in the secondary ink. */
  aside: "text-secondary",
} as const;

/** One line of a tooltip: "Denial rate" · "14%"; a strong one is the figure the chart plots. */
export interface Fact {
  readonly label: string;
  readonly value: string;
  readonly strong?: boolean;
  /** The mark's colour, as a swatch before the label. */
  readonly colour?: string;
  /** The value's share or base after it, in the secondary ink. */
  readonly aside?: string;
}

/** A tooltip beside a mark at `x` in a box `within` wide: to its right in the left half, else its left. */
export const beside = (x: number, within: number, gap = 12) =>
  x <= within / 2 ? { left: x + gap } : { right: within - x + gap };

/** Facts as a sentence, for a screen reader. */
export const spoken = (facts: readonly Fact[]): string =>
  facts
    .map((f) => `${f.label} ${f.value}${f.aside === undefined ? "" : ` (${f.aside})`}`)
    .join("; ");

/**
 * How a chart's marks are picked and let go: `read` on a move and on a tap, with the pointer's place
 * in the svg and the element under it; `clear` when a mouse leaves, the focus does or Escape is
 * pressed. What a finger picked stays until it picks again.
 */
export function pointing(
  clear: () => void,
  read: (x: number, y: number, target: EventTarget | null) => void = () => undefined,
) {
  const point = (e: PointerEvent & { currentTarget: SVGSVGElement }) => {
    const box = e.currentTarget.getBoundingClientRect();
    read(e.clientX - box.left, e.clientY - box.top, e.target);
  };
  return {
    onpointerdown: point,
    onpointermove: point,
    onpointerleave: (e: PointerEvent) => {
      if (e.pointerType === "mouse") clear();
    },
    onblur: clear,
    onkeyup: (e: KeyboardEvent) => {
      if (e.key === "Escape") clear();
    },
  };
}

const STEPS: Readonly<Record<string, number>> = {
  ArrowLeft: -1,
  ArrowRight: 1,
  Home: -Infinity,
  End: Infinity,
};

/**
 * Which of `length` marks a key moves to: the arrows step from the one `at`, or from `start` when
 * none is, and any other key leaves it.
 */
export function stepped(
  e: KeyboardEvent,
  at: number | undefined,
  length: number,
  start = -1,
): number | undefined {
  const step = STEPS[e.key];
  if (step === undefined) return at;
  e.preventDefault();
  return Math.min(length - 1, Math.max(0, (at ?? start) + step));
}
