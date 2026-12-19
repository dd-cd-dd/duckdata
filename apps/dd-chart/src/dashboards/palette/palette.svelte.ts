import { byAverageDistance, seven, type Hex, type Seven } from "./colour";
import { START, generate } from "./builder/space";

export interface Swatch {
  /** Stays with the swatch as it is moved or recoloured: two swatches may hold the same colour. */
  readonly id: number;
  readonly hex: Hex;
  /** Kept by the next palette made. */
  readonly locked: boolean;
}

const START_SEED = 1;

let swatches = $state.raw<Seven<Swatch>>(
  seven(
    byAverageDistance(
      generate(START, [], { seed: START_SEED }).map((hex, id) => ({ id, hex, locked: false })),
    ),
  ),
);
const colors = $derived(seven(swatches.map((s) => s.hex)));
/** A palette as it was before its colours changed. */
interface Step {
  readonly before: Seven<Swatch>;
  /** The one swatch changed, unless it was the whole palette. */
  readonly slot: number | undefined;
  readonly at: number;
}
let steps = $state.raw<readonly Step[]>([]);
let ink = $state<Hex>("#000000");
let page = $state<Hex>("#ffffff");

/**
 * What every chart draws from, reactive wherever it is read in markup, $derived or $effect. A chart
 * of n categories uses `palette.colors.slice(0, n)`.
 */
export const palette: {
  /** The seven colours in their current order. */
  readonly colors: Seven<Hex>;
  /** The colour of text and of marks that are no category (labels, outlines, medians). */
  readonly ink: Hex;
  /** The colour behind everything. */
  readonly page: Hex;
} = {
  get colors() {
    return colors;
  },
  get ink() {
    return ink;
  },
  get page() {
    return page;
  },
};

/**
 * Sets the palette, and remembers the one before if a colour changed: order and locks are put back
 * as easily by hand. A picker being dragged changes one swatch many times a second, as one step.
 */
function put(next: Seven<Swatch>, slot?: number): void {
  const before = swatches;
  const at = performance.now();
  const last = steps.at(-1);
  if (next.some(({ id, hex }) => before.find((s) => s.id === id)?.hex !== hex)) {
    const same = slot !== undefined && last?.slot === slot && at - last.at < 500;
    steps = same ? [...steps.slice(0, -1), { ...last, at }] : [...steps, { before, slot, at }];
  }
  swatches = next;
}

/** The builder's side of the same state; charts only read `palette`. */
export const editor = {
  get swatches(): Seven<Swatch> {
    return swatches;
  },
  set swatches(next: readonly Swatch[]) {
    put(seven(next));
  },
  /** How many changes of colour `undo` can take back. */
  get steps(): number {
    return steps.length;
  },
  /** Puts back the palette from before the last change of colour; gives the id of the one changed. */
  undo(): number | undefined {
    const last = steps.at(-1);
    if (last === undefined) return undefined;
    steps = steps.slice(0, -1);
    swatches = last.before;
    return last.slot;
  },
  /** The swatches that are not locked, in their order. */
  get free(): readonly Swatch[] {
    return swatches.filter((s) => !s.locked);
  },
  /** Changes one swatch where it stands. A colour chosen for it locks it: it is there to be kept. */
  change(id: number, change: { readonly hex: Hex } | { readonly locked: boolean }): void {
    put(
      seven(
        swatches.map((s) =>
          s.id === id ? { ...s, ...("hex" in change ? { ...change, locked: true } : change) } : s,
        ),
      ),
      id,
    );
  },
  get ink(): Hex {
    return ink;
  },
  set ink(next: Hex) {
    ink = next;
  },
  get page(): Hex {
    return page;
  },
  set page(next: Hex) {
    page = next;
  },
};
