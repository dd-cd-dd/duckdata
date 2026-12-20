// The fonts are named once, in app.css's @theme.
const family = (name: "--font-sans" | "--font-chart"): string =>
  getComputedStyle(document.documentElement).getPropertyValue(name);

/** The charts' font-family, for a canvas that measures their labels. */
export const chartFont = (): string => family("--font-chart");

/**
 * The three sizes of text inside a chart, in px. main.ts hands them to app.css's classes of the same
 * names; a chart that measures or places its text reads them here.
 */
export const TEXT = { axisTitle: 14, tick: 12, markLabel: 12 } as const;

/**
 * Settles once both fonts are in, or have failed to load. Charts measure their labels as they
 * mount, so one mounted sooner would be laid out to the fallback font's widths.
 */
export const fontsSettled = (): Promise<unknown> =>
  Promise.allSettled(
    [family("--font-sans"), chartFont()].map((f) => document.fonts.load(`1em ${f}`)),
  );
