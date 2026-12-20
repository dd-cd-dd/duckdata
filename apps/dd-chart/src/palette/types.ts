/** Any CSS colour. */
export type CssColor = string;

export type SequentialStep = 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14;
/** Steps either side of a midpoint at 0. */
export type DivergingStep =
  | -8
  | -7
  | -6
  | -5
  | -4
  | -3
  | -2
  | -1
  | 0
  | 1
  | 2
  | 3
  | 4
  | 5
  | 6
  | 7
  | 8;

export type SequentialDiscrete = (d: SequentialStep) => CssColor;
export type DivergingDiscrete = (d: DivergingStep) => CssColor;
export type MultiDiscrete = (d: DivergingStep) => CssColor;
/** 0 to 10; a value outside takes the colour of the nearer end. */
export type SequentialContinuous = (d: number) => CssColor;
/** -10 to 10; a value outside takes the colour of the nearer end. */
export type DivergingContinuous = (d: number) => CssColor;
/** -10 to 10; a value outside takes the colour of the nearer end. */
export type MultiContinuous = (d: number) => CssColor;
/** 0 to 36, where 36 is 0 again; a value outside wraps round. */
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
  /** The ground of a chart and its titles, axes and key: behind them only, never a mark or text. */
  readonly chart_background: CssColor;
  /** Marks that are no category: outlines, medians, reference lines. */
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
  /** For a second measure beside one already drawn in `sequential`. */
  readonly sequential_fallback: Sequential;
  readonly diverging: Diverging;
  /** For a second measure beside one already drawn in `diverging`. */
  readonly diverging_fallback: Diverging;
  readonly multi_sequential: MultiSequential;
  readonly cyclic: CyclicContinuous;
}
