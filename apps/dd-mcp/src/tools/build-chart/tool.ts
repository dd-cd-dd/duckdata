import { z } from "zod";
import { SqlOrFile } from "../../data/protocol";
import { defineTool } from "../../tool";

export default defineTool({
  name: "build_chart",
  title: "Build a chart",
  description: `Chart the rows of DuckDB SQL with a Svelte 5 component you write using LayerChart, drawn in the view, and also returned as SVG with output svg.

\`chart\` is one Svelte 5 file, compiled in runes mode: <script lang="ts"> works; Svelte 4 syntax and template \`await\` do not. Its props:
- data: every row of \`sql\`, as objects keyed by column name (alias repeated names apart). Integers and DECIMALs are numbers, DATE and TIMESTAMP are Dates (UTC); strings, booleans, null, lists and structs are as they are. Every row is drawn, so aggregate in SQL.
- columns: [{ name, type }], with DuckDB's type names.
It may import these and nothing else (no npm, no network): svelte and svelte/{animate,attachments,easing,events,motion,reactivity,store,transition}; layerchart and layerchart/{svg,canvas,html,geo,hierarchy,force,graph} (LayerChart 2); d3-array, d3-color, d3-format, d3-geo, d3-hierarchy, d3-interpolate, d3-scale, d3-scale-chromatic, d3-shape, d3-time, d3-time-format, and d3 (those together); and duckdata: { rows(sql) (more rows, converted as data is), sql (a template that quotes values as SQL), palette ({ categorical, sequential, diverging, ink }), lake, host, site, valueText, LakeError }. Static imports and import() both work. To read after the chart is drawn (on a click, say), use rows(sql): a lake.query result is released when the answer goes.
LayerChart's Chart fills its parent, so give the parent a height (class="h-[300px]"). Tailwind classes work, and LayerChart's theme colours are the lake dashboards'.
The answer gives an error with its Chart.svelte line, or describes what was drawn (size, layers, marks, text), so you can check a chart without svg.`,
  input: z.strictObject({
    sql: SqlOrFile.describe(
      "DuckDB SQL whose rows are `data`, or a saved file's name (result-ab12.parquet) for all its rows",
    ),
    chart: z.string().min(1).describe("The component's source (Chart.svelte)"),
    output: z
      .enum(["view", "svg"])
      .default("view")
      .describe(
        "view: draw it in the conversation. svg: also return it as SVG text, styles inlined, light colours; one too long for an answer is saved as a file, read in parts with run_sql. Only svg and canvas layers reach the SVG, not HTML (LayerChart's Legend, a title in a div): draw what it needs in a Svg layer, with Text and Rect",
      ),
  }),
  annotations: { readOnlyHint: true },
});
