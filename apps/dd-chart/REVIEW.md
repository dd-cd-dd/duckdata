# Review: categorical palette dashboard

Reviewed 2026-12-19 at `#/palette`, since split into `#/categorical-palette-builder` and `#/categorical-palette-examples`, on a dev server and a local production build of the commit that adds this text. Nothing has been deployed since the review before it.

## Verdict

**The page does what was asked.** The bubble plot has no overlap and no opacity, the report shows where the averages come from, and a solver window replaces one colour at a time with HiGHS from a CDN. `package.json` and `pnpm-lock.yaml` are unchanged since 59cf573.

One thing limits it as a lab: the default objective, used again and again, makes the palette less spread out. A reload losing the work was the other, and is fixed since.

"Checked" below means checked in this review. "Earlier" means measured by whoever built that part and not repeated.

## What was asked

### Bubble plot: met

The state bubbles are now "Home buyers, by age and sex": 14 bubbles, one row per age band, median income across, area for loans.

- Checked: the smallest gap between two bubbles is 4.8 px at 390 px wide, 16.4 at 820 and 10.3 at 1280. Fills are the palette's exact colours and fully opaque.
- Fixed in this review: in the production build the tooltips of this chart, the violins and the stacked areas had no background, so their text lay on the marks. All charts now share one solid tooltip, `tooltip.ts`.
- Earlier: all 14 rows match the lake, and no two bubbles touch at 17 widths from 320 to 1440 px.

### Report on the colours: met

| Asked                                                    | Where                                                                                                                                 |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| More detail on the average distance                      | "Distance to the other colours" shows the six distances behind each average. "As colours are added" shows what each did to the whole. |
| Average of the distances from white                      | "Distance to the page", from whatever the page colour is, and the tables under the 5, 6 and 7 colour charts.                          |
| Each colour's average distance from the others           | The same chart and tables. The lowest value is inverted.                                                                              |
| Better illustration against white and against the marker | "On the page" and "Under the marker": fills, lines, dots, text and greys of the same lightness, weakest first, with the WCAG limits.  |
| Fix any issues                                           | ΔE is no longer cut off at 100. The page has its own CIEDE2000.                                                                       |

Checked: for four palettes, every ΔE, ΔL and average in the builder, charts, grid and tables agrees with a second CIEDE2000 written for this review.

### Solver: met

"Fill a missing colour…" or "Replace…" under a swatch opens the window.

- **HiGHS** 1.16.1 comes from cdn.jsdelivr.net when the window opens, with its hash checked, and runs in a worker. A plain JavaScript hook, `window.paletteSolver`, is in the page only while the window is open.
- **The space** is a set of sampled screen colours with their CIEDE2000 distances worked out beforehand. HiGHS chooses one, and the samples are refined down to single screen colours.
- **The default** is the closest hue in steps of 5°, then the smallest average distance to the other six.
- **To explore:** up to three more colours near that hue and four of other hues, the effect on all seven, what each restriction costs, undo, and going on to the next weakest colour.

Checked:

- On four problems the best colour is the one found by going through all 16.7 million colours: the starting palette with the smallest and the largest average, and Tableau's colours on a grey and on a dark page.
- A candidate goes into its slot and nothing else moves; undo restores colours and locks.
- With the CDN blocked the window says so, and "Try again" works once it is back.
- Closing the window, or leaving the page with it open, takes the hook away.

Earlier: the first colour appears about 0.4 s after a cold opening and 0.2 s after a change, on a fast connection. The defaults were chosen on 78 palettes and find a colour in 543 of 546 slots.

## Problems

Paths are under `src/dashboards/`: `categorical-palette-builder/`, `categorical-palette-examples/` and, for what both use, `palette/`.

### Medium

1. **A reload resets the colour space.** `builder/Section.svelte`. Leaving for "All dashboards" and coming back does too. Fixed since the review: the colours, their order and locks are in the URL, and each change of colour is a browser history entry, which "Undo" goes back through.
2. **The default objective pulls the palette together.** `solver/model.ts`. It is the one asked for. Earlier: replacing the three weakest colours in a row took the median average distance from 37.5 to 35.4, and to 44.4 with "As large as possible", which gives much more vivid colours. The closest two end up further apart either way. Changed since the review: the default is now the greatest average distance, whatever the hue.
3. **The weekday chart tests five colours, not seven.** `states-weekdays/WeekdayBars.svelte`. Saturday's bar is tiny and Sunday's barely shows, so no chart of real data really tests colours 6 and 7.

### Low

4. **Two meanings of weakest.** The report names the colour with the lowest average distance, the solver the one with the smallest distance to anything. They can differ: for one palette made here they were 7 and 6. Each says what it measures.
5. **The middle half of each violin is a 30% layer of the marker colour.** `distributions/Violins.svelte`. It is LayerChart's default and was left, as the request was about the bubbles.
6. **A typed limit is silently cut at the other end.** `builder/AxisRange.svelte`. With L at 60–90, typing 95 as the least gives 89. The solver's window has the same control.
7. **Numbers on a colour near the marker colour are hard to read,** as on a dark page with pale colours. "Under the marker" is there to show this.
8. **On a phone the solver is a long page.** The settings come below the candidates and the figures.
9. **In the averages charts, exact distances on a disc show only on hover,** not on touch. The pair grid has the same numbers.

## Readings the author may want to change

- The bubble plot shows age bands instead of states, as 102 bubbles cannot be kept apart on a phone.
- Using a solved or typed colour locks it and does not sort the palette again.
- "Distance from white" is distance from the page colour, white at the start.
- "% 5" on the map is modulo five, in tens of dollars.
- Weekday of release is that of each series' latest update.

## How it was checked

The same scripted session ran in headless Chromium on both builds with the same random numbers: the starting palette, one changed through the solver, a newly made one, and that one on a dark page, each at 390, 820 and 1280 px. The text was identical in both builds. There was no sideways scroll, no cut-off or overlapping chart text, and no page or console error. The two Tableau palettes had no sideways scroll at nine more widths from 320 to 1440 px. `dd-chart#check` and the production build pass.

## Not checked

- Firefox, Safari, a real phone or touch, and screen readers.
- A slow connection, and the solver's speed, which was not measured again.
- The map's and charts' data against the lake, which did not change apart from the bubbles.
- The browser's own colour picker.
- The deployed site.
