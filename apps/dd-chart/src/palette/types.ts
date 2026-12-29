/** Any CSS colour. */
export type CssColor = string;

/** Bins of a sequential scale: step 5 is its 1, and step 0 is close to the figure background. */
export type SequentialStep = 0 | 1 | 2 | 3 | 4 | 5;
/** Bins either side of a midpoint at 0: step 5 is the scale's 1, and −5 its −1. */
export type DivergingStep = -5 | -4 | -3 | -2 | -1 | 0 | 1 | 2 | 3 | 4 | 5;

export type SequentialDiscrete = (d: SequentialStep) => CssColor;
export type DivergingDiscrete = (d: DivergingStep) => CssColor;
export type MultiDiscrete = (d: DivergingStep) => CssColor;
// On every scale but the cyclic one, 1 is the clearest colour, so data mapped to 0..1 or -1..1 stays
// off the dark tail past it. Where each map's tail ends is in CLAUDE.md. A value beyond the end takes
// the end's colour.
/** 0 is the light end and 1 the clearest colour; past 1, where the map has a tail, it nears black. */
export type SequentialContinuous = (d: number) => CssColor;
/** 0 is the pale middle and ±1 the clearest blue and green; past them it nears black. */
export type DivergingContinuous = (d: number) => CssColor;
/** The colours jump at 0, and ±1 are the clearest. Below −1 it nears black, above 1 the figure background. */
export type MultiContinuous = (d: number) => CssColor;
/** One turn is 0 to 1, where 1 is 0 again; a value outside wraps round. */
export type CyclicContinuous = (d: number) => CssColor;

export interface Sequential {
  readonly discrete: SequentialDiscrete;
  readonly continuous: SequentialContinuous;
}
export interface Diverging {
  readonly discrete: DivergingDiscrete;
  readonly continuous: DivergingContinuous;
}
/** Two sequential ramps that meet at 0, as sea and land do at the coast. 0 is in the upper one. */
export interface MultiSequential {
  readonly discrete: MultiDiscrete;
  readonly continuous: MultiContinuous;
}

/** Everything a chart takes its colours from. Every palette has all of it. */
export interface Palette {
  /** The background of every figure, all that is inside its dashed border: never the colour of a mark or of text. */
  readonly figure_background: CssColor;
  /** Marks that are no category: medians, reference lines. */
  readonly marker_color: CssColor;
  readonly font_color: CssColor;
  /** In order of use: a chart of five categories takes the first five. */
  readonly categorical: readonly [
    CssColor,
    CssColor,
    CssColor,
    CssColor,
    CssColor,
    CssColor,
    CssColor,
  ];
  readonly sequential: Sequential;
  readonly diverging: Diverging;
  readonly multi_sequential: MultiSequential;
  readonly cyclic: CyclicContinuous;
}

/** The maps of Crameri's that the dashboards choose from for ordered data. */
export type SequentialName = "acton" | "lapaz" | "buda";

/** The dashboards' own. `sequential` is one of its `sequentials`, and the others are there by name. */
export interface DashboardPalette extends Palette {
  /** For a chart the default does not suit, or a second measure beside one already drawn in it. */
  readonly sequentials: Readonly<Record<SequentialName, Sequential>>;
  /** What changes for a reader whose system is dark. The categorical colours are the same in both. */
  readonly dark: Pick<Palette, "figure_background" | "marker_color" | "font_color">;
}

/** Those before v1.1, which had a second ramp of each kind for a second measure beside the first. */
export interface PaletteWithFallbacks extends Palette {
  readonly sequential_fallback: Sequential;
  readonly diverging_fallback: Diverging;
}
