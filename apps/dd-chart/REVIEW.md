# Review: categorical palette dashboard

Reviewed 2026-12-19 at https://chart.mallard.fish/#/palette, commits eda1b27, 5c6a794, 40b6535 and 24418b7. The deployed scripts are byte-identical to the local build in `dist/`.

## Verdict

**It does what was asked.** All three requirements are met, the numbers are right, and every chart follows the palette, its order and the two page colours. No defect blocks using it. Two things limit it as a tool for settling a reusable palette: a reload loses the work, and the weekday chart barely shows colours 6 and 7. Two readings of the request need the user's word: "% 5" and "released".

## Requirements

### 1. Builder: met

| Asked                                                                | Status | How I know                                                                                                                                                                                                               |
| -------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Broadly iwanthue's picker, same parameters and HCL inputs            | Met    | Compared with the live page and its source: presets, H/C/L strips with number inputs, colourblind option, soft/hard algorithm, 50 steps, locks, sorts and exports are there. Omissions are listed under Interpretations. |
| Seven colours                                                        | Met    | Fixed at seven, no count field.                                                                                                                                                                                          |
| Default restricts lightness only, 60 to 90                           | Met    | Opens at H 0–360, C 0–134 (iwanthue's slider end), L 60–90. 21 palettes in that space stayed within L 59.5–90.5.                                                                                                         |
| Font & marker (black) and page (white) selectors, applied throughout | Met    | Set red on navy and white on black, then scanned computed styles: no visible mark or text kept the old colours. Tooltips follow too.                                                                                     |
| Sorted so the average distance falls with each colour                | Met    | Recomputed for 26 palettes (both algorithms, six spaces): no rise.                                                                                                                                                       |
| Drag to reorder                                                      | Met    | Mouse, emulated touch and arrow keys all work, and every chart and key follows. A manual order that breaks the rule is marked "▲ rises".                                                                                 |

### 2. Comparisons: met

| Asked                                                               | Status | How I know                                                                                                                                                      |
| ------------------------------------------------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pairwise grid: CIE2000, lightness difference, against page and font | Met    | 936 displayed pairs recomputed with my own CIEDE2000 (checked on published test vectors). All ΔL and 935 ΔE agree to the decimal shown; the other is problem 4. |
| Three bubble plots with 5, 6, 7 bubbles, random, minimum distance   | Met    | 78 plots: the smallest gap between edges was 0.39 of a radius, and none touched the frame.                                                                      |
| Three bar charts below, heights 40–60%                              | Met    | 468 bars, 40.0% to 60.0%.                                                                                                                                       |
| Table: average distance, average lightness delta, worst two         | Met    | All 78 tables recomputed. The worst pair was right every time; the only wrong averages come from problem 4.                                                     |

### 3. Charts: met, with two readings to confirm

| Asked                                            | Status                | How I know                                                                                                             |
| ------------------------------------------------ | --------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| States by software developers' median salary % 5 | Met as modulo         | All 50 salaries and fills match `bls.oews.state`, May 2025. Alaska has no published figure and is drawn as an outline. |
| FRED series by weekday                           | Met with a substitute | The seven counts match the lake exactly. They are last updates, not releases.                                          |
| Violins of 4–5 normal distributions              | Met                   | Five occupations across 384–393 metros each, skew 0.21–0.42. Medians, quartiles and counts match the lake.             |
| Area chart of 3–5 things over time               | Met                   | Five sectors, 1939–2025. Both end years match `bls.ces.annual`.                                                        |
| Bubble plot split by gender                      | Met                   | I re-ran the HMDA query: all 102 rows of the static extract match.                                                     |

There were no page errors, console errors or failed requests, and no sideways scroll at 390 or 820 px. `pnpm run check` passes. Over three cold loads the builder was up in 0.8 s and the last chart in 6.6–8.1 s.

## Problems

Paths are under `src/dashboards/palette/`.

### Medium

1. **A reload loses the palette.** `palette.svelte.ts:14`, `builder/Section.svelte:22`. Nothing is saved or put in the URL, so colours, order, locks and page colours go back to the start, and a palette can only be shared as copied hex codes. Going to "All dashboards" and back keeps the colours but resets the colour space: set L from 60 to 40, leave, return, and it reads 60 beside a palette made at 40.
2. **The weekday chart tests five colours, not seven.** `states-weekdays/WeekdayBars.svelte:20`. Saturday's bar is 8 px high and Sunday's 1 px, against 280 px for Monday. The data is right, but colours 6 and 7 then appear in no chart of real data, only in the random bubbles and bars.

### Low

3. **Some state labels sit on another state's bubble.** `distributions/Bubbles.svelte:17`. Labels are drawn above all bubbles and only avoid each other. At 1280 px, 11 of 39 sit over a different state's bubble. The clearest is "FL" at $109k and $385k: it belongs to Florida men but reads as the name of the pink bubble, which is New York women.
4. **ΔE is capped at 100.** `colour.ts:34`. chroma-js clamps its result, but CIEDE2000 can exceed 100. Type `#ff2ade` and `#15ff42` as colours 1 and 2: the page says 100.0, the true value is 106.5, and the averages are low to match. The default k-means never reached it in 100 seeds; force vector did in 2 of 100 at the default space and 27 of 100 over all colours.
5. **A typed limit is silently cut at the other end.** `builder/AxisRange.svelte:45`. With L at 60–90, typing 95 as the least gives 89. Moving to 95–100 works only if the greatest is set first.
6. **The gender bubbles are not the palette's exact colours.** `distributions/Bubbles.svelte:50`. They are 85% opaque, so they shift towards the page colour and mix where they overlap, while the key shows the solid colour.

## Interpretations the user may want to change

- **"% 5" is read as modulo five, in tens of dollars.** BLS rounds to $10, so plain dollars % 5 gives 0 for every state. The page explains this. If five salary bands were meant, the map needs a different grouping.
- **"Released" is read as last updated.** Each series counts once, on the weekday of its latest update. Single batches dominate: one date holds 103,232 of the 853,468 series.
- **The table is `raw.fred.catalog.release_series`.** No `data.fred._category` exists. `data.fred.series._catalog`, probably the one meant, is in the docs but not in the lake the page reads.
- **Left out of iwanthue:** its colour-vision report (pair distances for three kinds of colour blindness), the "Fit to color space" slider, the dark-background tick (the page colour replaces it) and the JavaScript snippet. The report is the one most relevant to choosing a palette.
- **Sorting happens only when a palette is made.** Editing a colour locks it and leaves the order alone; "Sort by average distance" reapplies the rule.
- **Gender means women and men only.** Joint loans are left out, and the chart says so. The chart uses only colours 1 and 2.

## Not checked

- Firefox, Safari and a real touch device; touch was emulated in Chromium.
- The browser's own colour-picker popup; I typed colours into the text fields instead.
- Screen readers, and keyboard access to the tooltips.
