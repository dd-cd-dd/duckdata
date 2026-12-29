import { palette as standard } from "../../palette";
import { dark } from "../../scheme";
import { parseHex, seven, type Hex, type Seven } from "./colour";

export interface Swatch {
  /** Stays with the swatch as it is moved or recoloured: two swatches may hold the same colour. */
  readonly id: number;
  readonly hex: Hex;
  /** Kept by the next palette made. */
  readonly locked: boolean;
}

/** All that is chosen here, and what a browser history entry holds. */
interface Look {
  readonly page: Hex;
  readonly ink: Hex;
  readonly swatches: Seven<Swatch>;
}

/** The dashboards that show the palette, by their names in the address. */
const ROUTES = ["categorical-palette-builder", "categorical-palette-examples"] as const;
export type Route = (typeof ROUTES)[number];

/** Changes of one colour closer together than this, as by a picker being dragged, are one step. */
const DRAG_MS = 500;
/** Browsers drop or refuse history calls beyond some 100 in 10 seconds, which a drag would reach. */
const WRITE_MS = 200;

const here = (): Route | undefined => ROUTES.find((route) => route === location.hash.split("/")[1]);

/** #/<route>/<page>/<ink>/<seven colours joined by "-">, each "rrggbb" and a locked one "rrggbbL". */
const spell = (route: Route, { page, ink, swatches }: Look): string =>
  `#/${route}/${page.slice(1)}/${ink.slice(1)}/${swatches
    .map(({ hex, locked }) => `${hex.slice(1)}${locked ? "L" : ""}`)
    .join("-")}`;

/** What the hash spells, or undefined if that is no palette. Swatches take the ids of `known`. */
function parse(hash: string, known: readonly Swatch[]): Look | undefined {
  const read = (text: string) => (/^[0-9a-f]{6}$/i.test(text) ? parseHex(`#${text}`) : undefined);
  const [, , page = "", ink = "", list = "", ...rest] = hash.split("/");
  const [pageHex, inkHex] = [read(page), read(ink)];
  const colours = list.split("-").flatMap((text) => {
    const locked = text.endsWith("L");
    const hex = read(locked ? text.slice(0, -1) : text);
    return hex === undefined ? [] : [{ hex, locked }];
  });
  if (pageHex === undefined || inkHex === undefined || colours.length !== 7 || rest.length > 0)
    return undefined;
  // A colour still there is the same swatch; those that changed take the ids left, in order.
  const left = [...known];
  const same = colours.map(({ hex }) => {
    const at = left.findIndex((s) => s.hex === hex);
    return at < 0 ? undefined : left.splice(at, 1)[0]?.id;
  });
  return {
    page: pageHex,
    ink: inkHex,
    swatches: seven(colours.map((c, i) => ({ ...c, id: same[i] ?? left.shift()?.id ?? i }))),
  };
}

/** The history state of an entry is the number of changes of colour behind it. */
function depthHere(): number {
  const state: unknown = history.state;
  return typeof state === "number" ? state : 0;
}

/** The charts' palette for a light or a dark system, which both pages open on unless the address has another. */
function opening(): Look {
  const { figure_background, marker_color } = dark.current ? standard.dark : standard;
  const read = (colour: string): Hex => {
    const hex = parseHex(colour);
    if (hex === undefined) throw new Error(`The default palette has no colour ${colour}`);
    return hex;
  };
  return {
    page: read(figure_background),
    ink: read(marker_color),
    swatches: seven(
      standard.categorical.map((colour, id) => ({ id, hex: read(colour), locked: false })),
    ),
  };
}

let standing = opening();

/** The address of a look. The opening one is left out, so that a page kept open follows a new one. */
function address(route: Route, at: Look): string {
  const full = spell(route, at);
  return full === spell(route, standing) ? `#/${route}` : full;
}

let look = $state.raw<Look>(parse(location.hash, []) ?? standing);
const swatches = $derived(look.swatches);
const colors = $derived(seven(swatches.map((s) => s.hex)));
let depth = $state(depthHere());

/** The last change of colour: which one changed (none for the whole palette) and when. */
let last: { readonly slot: number | "ink" | "page" | undefined; readonly at: number } | undefined;
let pending: ReturnType<typeof setTimeout> | undefined;

/** Brings the current history entry up to date with the palette. */
function write(): void {
  clearTimeout(pending);
  pending = undefined;
  const route = here();
  if (route !== undefined) history.replaceState(depth, "", address(route, look));
}

/**
 * Sets the palette. A change of colour is a new history entry, so browser Back undoes it; order and
 * locks are put back as easily by hand, and only update the entry.
 */
function put(change: Partial<Look>, slot?: number | "ink" | "page"): void {
  const next = { ...look, ...change };
  const at = performance.now();
  const recoloured =
    next.page !== look.page ||
    next.ink !== look.ink ||
    next.swatches.some(({ id, hex }) => look.swatches.find((s) => s.id === id)?.hex !== hex);
  const dragging = slot !== undefined && last?.slot === slot && at - last.at < DRAG_MS;
  const route = here();
  const step = recoloured && !dragging && route !== undefined;
  // The entry about to be left may still wait for its last change.
  if (step && pending !== undefined) write();
  look = next;
  if (recoloured) last = { slot, at };
  if (step) {
    depth += 1;
    history.pushState(depth, "", address(route, look));
  } else pending ??= setTimeout(write, WRITE_MS);
}

// Back, Forward, a link or an edited address. Without colours in it, an entry written here held the
// opening palette; at any other the palette stays as it was.
addEventListener("popstate", () => {
  clearTimeout(pending);
  pending = last = undefined;
  const route = here();
  if (route === undefined) return;
  depth = depthHere();
  const opened = location.hash === `#/${route}` && typeof history.state === "number";
  look = parse(opened ? spell(route, standing) : location.hash, look.swatches) ?? look;
  write();
});
write();

// The system turned light or dark: colours that are still the opening ones turn with it.
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  const untouched = spell(ROUTES[0], look) === spell(ROUTES[0], standing);
  standing = opening();
  if (untouched) look = standing;
  write();
});

/**
 * What every chart draws from, reactive wherever it is read in markup, $derived or $effect. A chart
 * of n categories uses `palette.colors.slice(0, n)`.
 */
export const palette: {
  /** The seven colours in their current order. */
  readonly colors: Seven<Hex>;
  /** The colour of text and of marks that are no category (labels, medians). */
  readonly ink: Hex;
  /** The background of every figure. */
  readonly page: Hex;
} = {
  get colors() {
    return colors;
  },
  get ink() {
    return look.ink;
  },
  get page() {
    return look.page;
  },
};

/** The address of a dashboard with the palette as it is now. */
export const addressOf = (route: Route): string => address(route, look);

/** The builder's side of the same state; charts only read `palette`. */
export const editor = {
  get swatches(): Seven<Swatch> {
    return swatches;
  },
  set swatches(next: readonly Swatch[]) {
    put({ swatches: seven(next) });
  },
  /** How many changes of colour `undo` can take back. */
  get steps(): number {
    return depth;
  },
  /** Goes back to before the last change of colour; gives the id of the swatch changed, if one was. */
  async undo(): Promise<number | undefined> {
    if (depth === 0) return undefined;
    if (pending !== undefined) write();
    const before = swatches;
    await new Promise((done) => {
      // After the listener above, which has put the colours back by then.
      addEventListener("popstate", done, { once: true });
      history.back();
    });
    const changed = swatches.filter((s) => before.find(({ id }) => id === s.id)?.hex !== s.hex);
    return changed.length === 1 ? changed[0]?.id : undefined;
  },
  /** The swatches that are not locked, in their order. */
  get free(): readonly Swatch[] {
    return swatches.filter((s) => !s.locked);
  },
  /** Changes one swatch where it stands. A colour chosen for it locks it: it is there to be kept. */
  change(id: number, change: { readonly hex: Hex } | { readonly locked: boolean }): void {
    put(
      {
        swatches: seven(
          swatches.map((s) =>
            s.id === id ? { ...s, ...("hex" in change ? { ...change, locked: true } : change) } : s,
          ),
        ),
      },
      id,
    );
  },
  /** Changes colours where they stand and the background with them, as one step. Locks stay as they are. */
  recolour(page: Hex, colours: Seven<Hex>): void {
    put({ page, swatches: seven(swatches.map((s, i) => ({ ...s, hex: colours[i] ?? s.hex }))) });
  },
  get ink(): Hex {
    return look.ink;
  },
  set ink(next: Hex) {
    put({ ink: next }, "ink");
  },
  get page(): Hex {
    return look.page;
  },
  set page(next: Hex) {
    put({ page: next }, "page");
  },
};
