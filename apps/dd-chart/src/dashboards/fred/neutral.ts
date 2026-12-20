/**
 * A neutral that stands for data: `share` percent of the palette's ink in its ground. Unlike `ink`,
 * it keeps its value in a white tooltip, so the swatch there matches the mark.
 */
export const neutral = (share: number): string =>
  `color-mix(in srgb, var(--palette-ink) ${String(share)}%, var(--palette-ground))`;

/** The small groups folded together, or left as context, beside the coloured ones. */
export const OTHERS = neutral(36);
