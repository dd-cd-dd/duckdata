# build_chart

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

## Contract

- `sql`: DuckDB SQL whose rows the chart draws. A file run_sql saved is read by name
  (`from 'name.parquet'`).
- `chart`: one Svelte 5 component, `Chart.svelte`, written by the agent, codepen style. It is
  compiled in the user's browser in runes mode; `<script lang="ts">` works, Svelte 4 syntax and
  template `await` do not (below). It gets two props:
  - `data`: every row of `sql`, as objects keyed by column name. Integers (bigint on the wire) and
    DECIMALs (exact digits on the wire) arrive as `number`, DATE and TIMESTAMP (ISO text ending in
    `Z`) as `Date`; everything else as the data layer gives it. Column names must be unique, as rows
    are keyed by them; a repeated name is refused with a request to alias it.
  - `columns`: `[{ name, type }]`, with DuckDB's type names.
- `output`: `view` (the default) draws it in the conversation and answers with what was drawn;
  `svg` also returns the drawing as SVG text.

What `Chart.svelte` may import, and nothing else (no network, no npm):

| Specifier                                                                                                                                                  | What                                                                |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `svelte`, `svelte/{animate,attachments,easing,events,motion,reactivity,store,transition}`                                                                  | The view's own Svelte 5.60.2                                        |
| `layerchart`, `layerchart/{svg,canvas,html,geo,hierarchy,force,graph}`                                                                                     | LayerChart 2.16.0, as dd-chart uses                                 |
| `d3-array`, `d3-color`, `d3-format`, `d3-geo`, `d3-hierarchy`, `d3-interpolate`, `d3-scale`, `d3-scale-chromatic`, `d3-shape`, `d3-time`, `d3-time-format` | The d3 modules LayerChart is built on, at the versions it resolves  |
| `d3`                                                                                                                                                       | Those d3 modules re-exported together, as the umbrella package does |
| `duckdata`                                                                                                                                                 | The rest of the app, below                                          |

`duckdata` is made for each call: `lake` (the call's data layer: `query`, `rows`, `save`, `files`,
`open`, `write`, `remove`), `rows(sql)` (more rows, converted as `data` is), `sql` (the template
that quotes values as SQL literals), `site`, `host` (the ext-apps `App`, or undefined with no host),
`palette` (dd-chart's `categorical`, `sequential`, `diverging` and `ink`), `valueText` and
`LakeError`. This is the "full access to the iframe's js sandbox alongside the rest of the mcp" the
user asked for: chart code runs in the view's own page, with the same globals as the view. Imports
may be static or `import()`, which loads its module when it runs, a click later included.

The chart's own reads through `duckdata` (`rows`, and `lake`'s `query`, `rows`, `save` and a kept
result's `read` and `save`) get a signal that fires when the call is stopped (the host's cancel,
the app tool's 40 s) or fails, and when the chart is released (the view moving on), so a read the
chart started never holds the view's one DuckDB connection after its call. The answer waits for
the reads made while the chart is drawn. A result kept from `lake.query` lasts until the answer,
as the call's lake is scoped (`scoped` in `src/data/client.ts`, a shared file): a read after it
(on a click, say) goes through `rows(sql)` or `lake.rows`. The description says so.

**Answers.** Every failure is a normal result that starts `build_chart failed:` (the view's
contract), so the agent fixes the component from it:

- a compile error: `Chart.svelte:4:16: Unterminated regular expression (js_parse_error)`, with
  the lines up to it and a caret, as Svelte frames it
- an import the view does not have: its line, and the list of what can be imported
- a runtime error: the error, and the first frame of its stack in the component mapped through the
  compiler's source map to the line the agent wrote, with the lines up to it (`Chart.svelte:4:47:
  TypeError: Cannot read properties of undefined (reading 'range')`)
- a link error (an import of a name a module does not export): placed at that name in the import
  statement that asks for it (the one from that module, if two do; a default import at its
  module's statement), with the module named by its specifier rather than its `blob:` URL
- `<svelte:options runes={false} />`: refused at its line as legacy mode, which the shared runtime
  cannot run
- SQL that fails: `sql:` and DuckDB's message

A chart that draws answers with its size, its columns and the JS type each reached the chart as,
its layers (`svg 1214×300`), its marks by element (`87 circle, 3 path, 27 text`), the compiler's
warnings (accessibility advice left out), any HTML text outside the svg (with `svg`, marked as
not in the SVG), and every distinct text label. The labels let the agent check the axes it cannot
see: a date axis reading 1970 means a conversion went wrong. With `svg` and the SVG inline, the
labels are left out, as the SVG holds them. If nothing was drawn with an area, the answer says to
give LayerChart's parent a height; if the host is not laying the view out at all (it hides the
frame, `display: none`), it says so instead, since no height would help: even the off-screen
box's own set width measures 0, which is how the two are told apart. In view mode the chart
then takes its size when the view is shown (tested); in `svg` mode there is no SVG to return.
With `svg`, the SVG follows.

Every answer is fitted to one answer (100,000 characters; `answer()` in `chart.ts`).
The parts that can be long (columns, layers, warnings, HTML text, labels) are given whole when
everything after them still fits, and otherwise as their count ("HTML text, outside any svg:
20,000, left out to fit in one answer (100,000 characters)."), earlier parts
first. The review measured a 20,000-row HTML table answering 389,744 characters before this; it
is now under the limit (tested in Node and in the framed view). This protects the answer limit:
what is left out is said, and the chart in the view is whole. The model context a server call's
view sends adds only a heading line (`Answer to build_chart (call <id>):`), not the arguments.
Measured: the answer for the employment chart in
`chart.e2e.ts` is 379 characters.

## How it works

`view.ts` imports `chart.ts` dynamically, so the compiler and Tailwind (`chart-*.js`, 1.2 MB, 0.4
MB gzipped) load on build_chart's first run only, and LayerChart only when a chart imports it.

1. **Rows and compile at once.** The query starts while the component compiles; a component that
   does not compile aborts the query, so a typo is answered at once rather than after a scan.
2. **Compile** with `svelte/compiler` (`generate: "client"`, `css: "injected"`, `runes: true`,
   `dev: false`), then list the module's imports with es-module-lexer (its JS build, so no wasm),
   refusing any specifier not in `IMPORTABLE`.
3. **Link.** A module imported from a `blob:` URL can import only URLs, and the view's modules are
   chunks with hashed names. So each specifier the chart imports becomes a small `blob:` module that
   re-exports the view's own module (`modules.ts` loads it with a dynamic `import()` of the bundle,
   then hands its namespace over through a `Symbol.for` key on `globalThis`), and the chart's
   import specifiers are rewritten to those URLs. The component itself is imported from a `blob:`.
   Claude's policy allows `blob:` scripts (`script-src … blob:`). The shims and their URLs are
   kept until the chart is released: an `import()` in the chart loads its shim only when it runs.
4. **Draw** off screen at the view's width (the page's less the Shell's 16 px padding a side), in
   a `<svelte:boundary>` (`Frame.svelte`) whose `onerror` collects errors, with window `error` and
   `unhandledrejection` events collected too: those whose stack names another chart being drawn
   at the same time are left to it (Claude can call app tools in parallel; tested with two calls
   at once), and Chromium's benign "ResizeObserver loop" notice, which carries no error, is
   ignored. Then `flushSync`, two frames (LayerChart measures its
   box with a ResizeObserver, at the next frame, and draws again at that size), and while the
   chart is reading for itself through `duckdata` (an `{#await}` of `rows`), wait for those reads
   and draw again. A frame is `requestAnimationFrame` or 100 ms, whichever comes first, as a host
   stops drawing a frame scrolled out of view. The run's signal stops the chart's reads and the
   wait.
5. **Answer**, and hand the drawn element to `View.svelte`, which moves it into the view (the
   chart keeps its state and tooltips) and unmounts it when the view moves on to another call.

**One Svelte runtime.** The chart must run on the view's own Svelte instance: LayerChart's
components are compiled into the bundle against it, and the chart mounts inside `Frame.svelte`.
Exposing that instance as a namespace keeps the whole of `svelte/internal/client` in the bundle,
where the view alone used part of it: the entry's static closure went from 280 kB (81 kB gzipped)
to 359 kB (114 kB gzipped), which every tool's view now loads. The compiled output imports
`svelte/internal/client`, `svelte/internal/disclose-version` and `svelte/internal/init-operations`
itself. ESLint's `svelte/no-svelte-internal` refuses an import of those; it is meant for app code
reaching into Svelte, and here they are the compiler's own output contract (compiler and runtime
are one pinned package). The workspace's `eslint.config.js` turns the rule off for `modules.ts`
alone, with the reason beside it, so the exception is visible where lint policy lives. (The first
version wrote the imports as template literals, which the rule does not read; the review called
that an eslint-disable in another form.)

**Runes mode only, no template `await`.** `svelte/internal/flags/legacy` and
`svelte/internal/flags/async`, which Svelte 4 syntax and a template `await` make the compiled
module import, each switch a mode for the whole runtime: the view's Shell and every later chart
would run in it. The compile forces runes mode, and `experimental.async` stays off, so the agent
gets the compiler's own refusal with its line (`legacy_export_invalid`, `experimental_async`).
`<svelte:options runes={false} />` overrides the forced mode and compiles, asking for
`svelte/internal/flags/legacy`; that import is refused with its own message at the options line.

**Considered and rejected for linking:** an import map in `index.html` onto stable-named
re-export chunks. It needs a shared build change (stable entry names in `vite.config.ts`) and a
shared page change, and an import map must be in the page before its first module loads, so a
build-chart change would mean editing both. The `blob:` re-exports need neither and are measured
to work under Claude's policy.

## Styling

LayerChart's examples, which agents learn from, size and colour charts with Tailwind classes
(`class="h-[300px] p-4 border rounded-sm"`, `fill-primary`, `stroke-surface-content/50`), and
dd-chart is a Tailwind app. A chart here gets the same: `tailwindcss` 4.3.5's own compiler
(`compile` from the package, with its `theme.css` and `utilities.css` bundled as text) builds the
CSS for every class in the page as it appears, through one MutationObserver, so a tooltip shown
later is styled too. There is no preflight, which would restyle the view, except its
`box-sizing: border-box`, set in the base layer for everything inside a chart (`[data-chart]`), so
`h-[300px] p-4 border` is 300 px in all and a LayerChart example's `w-full p-4` fits the view, as
in dd-chart (tested). A Tailwind build that fails is not kept, so the next run tries again.
LayerChart's theme
colours (`--color-primary`, `--color-surface-content`, …) are dd-chart's palette: Plotly's
categorical colours, and dd-chart's inks in light mode, with a dark counterpart (`light-dark()`).
`@tailwindcss/browser` was tried and dropped: it observes the whole document and builds
asynchronously, so a run could not tell when a chart was styled.

## SVG output

`svg.ts` serializes every top-level `<svg>` and `<canvas>` in the drawn chart into one SVG, each
placed where it was drawn; a canvas becomes a PNG `<image>`, and HTML (a legend drawn as HTML) is
not included, which the answer's "HTML text" line makes visible. Classes mean nothing outside the
page, so each element gets its computed style: the inherited properties where they differ from
its parent's (all of them on each top svg), and `opacity`, `mix-blend-mode` and `filter` where
they are not the initial value; classes, attributes that read the page's CSS variables, Svelte's
comment anchors and blank text are dropped. Colours that Chromium computes in OKLab or OKLCH
(Tailwind's colours and any `/50` mix of them) are converted to sRGB, as SVG tools other than
browsers do not all read those. It is serialized in the light colour scheme whatever the view's,
as an SVG is usually wanted on a light page (checked: a dark view's labels are `rgb(231, 231,
231)`, its SVG's `rgb(25, 25, 25)`).

**Size.** An answer carries `ANSWER_CHARS` (100,000) characters. The SVG goes inline when it fits
with every other part at least as its count; otherwise it is written to the saved files as
`chart-<hash>.svg` (`ownName`, a hash of the SQL, the chart and the output, so drawing the same
chart again replaces its file) with `lake.write`, and the answer gives its name and size, that the
view offers it as a download, and one `Next: run_sql` per part that reads it back
(`substr(content, start, length)` of `read_text('…')`), each part sized by `textParts` as
`run_sql` writes its cell, so each fits one answer.
Measured: 20 points of a line chart are 17,535 characters; 4,000 points of a scatter chart
441,361, saved and read back by SQL in `chart.e2e.ts`. This protects the answer limit and caps
nothing.

**Not an image result.** Claude's `app-tools.md`: "if you return a block of another type, such as
an image, Claude receives text for that block too". So an image content block would not show the
agent its chart, and `Answer` stays text; the answer's description of what was drawn is the
agent's check instead.

**Download.** Where the host offers downloads (`getHostCapabilities().downloadFile`; Claude asks
the user first), the view has a "Download SVG" button that serializes the chart as it is now and
sends it with `app.downloadFile`, since a sandboxed frame starts no download from a link
(`download-files.md`).

## Time

Measured in the Claude-framed harness (headless Chromium, wrangler on loopback), as app-tool
calls in one view:

| Call                                                                           | Time  |
| ------------------------------------------------------------------------------ | ----- |
| First call: 50 rows of local SQL (DuckDB's start-up, the compiler, LayerChart) | 3.2 s |
| Again                                                                          | 41 ms |
| 10,000 rows                                                                    | 85 ms |
| 10,000 rows as SVG                                                             | 82 ms |
| `ces.annual` total nonfarm through the lake relay, 87 rows                     | 2.9 s |

Most of the first call is DuckDB's start-up (README.md, "Start-up"); the chart's own chunk is 1.2
MB. A chart reads every row, so a big result is slow to draw however it is read; the description
asks for aggregation in SQL.

## Tests

- `chart.test.ts` (Node, `vp test`): the compile and its refusals (legacy mode included), runtime
  and link errors placed in Chart.svelte through the source map, the value conversion, `chartRows`
  past one page on the Node engine, the module list against the description, the sRGB conversion,
  and `answer()`: long parts counted so every answer fits, an SVG too long to inline, and a hidden
  view told from a chart with no height.
- `chart.e2e.ts` (Playwright, `vp run dd-mcp#e2e`): the view framed as Claude frames it
  (`tests/e2e/claude.ts`): a server call charting `ces.annual` from the lake through the relay,
  answered as model context and drawn in the view; `svg` output rendered alone on a page with none
  of the view's CSS; the Download SVG button; a dark view's light SVG; an SVG saved and read back
  by SQL; compile, runtime, link and SQL errors; and `duckdata`, `d3` and the palette from chart
  code; an `import()` from a click after the answer; a 20,000-row HTML table whose answer stays
  under 100,000 characters; the host cancelling a call while the chart's own slow read runs, and
  the next call answering within seconds (with the old wiring it was stopped at 40 s, as the
  review found; checked by reverting the fix); two charts drawn at once, one throwing from a
  timer, each answering for itself; a hidden view, said to be hidden, drawn once shown; and a
  click reading more rows after the answer, with a wide padded wrapper fitting the view. These
  also exercise the data layer in a browser: the worker started from a `blob:` under Claude's
  policy, the lake through `lake/`, a page `write` to OPFS and a saved file read by name.

## Not done

- No chart has been drawn in Claude itself; nothing is deployed.
- Interactions after the answer (a hover, a click that queries) are not part of the answer: an
  error then is shown in the chart's place, and the agent does not hear of it.
- The Shell shows one call at a time, so a chart goes from the view when the agent calls any
  other app tool there, and a chart whose call is superseded before it is shown is never released
  (its box stays off screen with its reads until the view closes). Both are Shell (shared)
  changes, for the cohesion round.
- A chart animated with LayerChart's `motion` is serialized where its animation is at the time.
- Maps: LayerChart's geo components are importable, but there is no geometry (us-atlas,
  topojson-client) to draw with. dd-chart has both; serving them from the site would be a few
  more entries in `modules.ts`.
