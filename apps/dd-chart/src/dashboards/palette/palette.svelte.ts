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

/** The builder's side of the same state; charts only read `palette`. */
export const editor = {
  get swatches(): Seven<Swatch> {
    return swatches;
  },
  set swatches(next: readonly Swatch[]) {
    swatches = seven(next);
  },
  /** The swatches that are not locked, in their order. */
  get free(): readonly Swatch[] {
    return swatches.filter((s) => !s.locked);
  },
  /** Changes one swatch where it stands. A colour chosen for it locks it: it is there to be kept. */
  change(id: number, change: { readonly hex: Hex } | { readonly locked: boolean }): void {
    swatches = seven(
      swatches.map((s) =>
        s.id === id ? { ...s, ...("hex" in change ? { ...change, locked: true } : change) } : s,
      ),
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
