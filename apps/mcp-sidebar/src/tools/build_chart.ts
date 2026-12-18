// build_chart: draws the chart out of sight first, so the model hears what is wrong with it this
// turn, then its View draws the same chart in the sidebar for the user. The model reads the rows'
// shape and the warnings, never the rows.

import type { TopLevelSpec } from "vega-lite";
import type { Result } from "../protocol";
import { DEFINITIONS } from "../definitions";
import { defineTool } from "../tool";
import { CHART_ROWS, draw, isSpec } from "../vega";
import View from "./BuildChart.svelte";

/** A chart that drew out of sight: what the View draws again, and what the model was warned of. */
export interface Chart {
  readonly sql: string;
  readonly spec: TopLevelSpec;
  readonly result: Result;
  readonly warnings: readonly string[];
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

export default defineTool({
  name: "build_chart",
  input: DEFINITIONS.build_chart.input,
  run: async ({ sql, spec }, { query, signal }) => {
    if (!isSpec(spec))
      throw new Error(
        'spec has no mark: give it one ("mark": "line"), or a layer, facet, repeat or concat',
      );
    const result = await query(sql, { limit: CHART_ROWS, signal });
    const columns = result.columns.map(({ name }) => name);
    if (result.truncated)
      throw new Error(
        `sql has more than ${String(CHART_ROWS)} rows, more than a chart draws: aggregate or filter in SQL`,
      );
    if (result.rows.length === 0) throw new Error("sql has no rows, so there is nothing to draw");

    // A field no column or transform (`as`) makes is drawn as nothing, silently: say so. Some
    // transforms name fields without `as` (fold's key and value), so with any transform it warns.
    // A number read as temporal is milliseconds since 1970, so a year column would chart as 1970.
    const named = new Set<string>();
    const temporal = new Set<string>();
    const made = new Set<string>(columns);
    const transforms: unknown[] = [];
    const walk = (node: unknown): void => {
      if (Array.isArray(node)) node.forEach(walk);
      if (!isRecord(node)) return;
      for (const [key, value] of Object.entries(node)) {
        if (key === "transform") transforms.push(value);
        if (key === "as")
          for (const name of [value].flat()) if (typeof name === "string") made.add(name);
        if (key === "encoding" && isRecord(value))
          for (const channel of Object.values(value).flat())
            if (isRecord(channel) && typeof channel["field"] === "string") {
              const field = channel["field"].split(/(?<!\\)[.[]/)[0]?.replaceAll("\\", "") ?? "";
              named.add(field);
              if (channel["type"] === "temporal") temporal.add(field);
            }
        walk(value);
      }
    };
    walk(spec);
    const unknown = [...named].filter((field) => !made.has(field));
    const missing =
      unknown.length === 0
        ? undefined
        : `No column is named ${unknown.join(", ")}; the columns are ${columns.join(", ")}.`;
    if (missing !== undefined && transforms.length === 0) throw new Error(missing);
    for (const { name, type } of result.columns)
      if (temporal.has(name) && /INT|DECIMAL|DOUBLE|FLOAT|REAL/.test(type))
        throw new Error(
          `${name} is ${type}, which a temporal field reads as milliseconds since 1970: make it a date in SQL (make_date(${name}, 1, 1) AS ${name} for a year), or give it type ordinal`,
        );

    // Vega-Lite checks a spec as it compiles it, so a misnamed mark can surface as its TypeError.
    const { warnings: drawn } = await draw(spec, result).catch((error: unknown) => {
      const why = error instanceof Error ? error.message : String(error);
      const hint =
        error instanceof TypeError ? " (check spec's mark, channel and property names)" : "";
      throw new Error(`Vega-Lite: ${why}${hint}`);
    });
    const warnings = [...(missing === undefined ? [] : [missing]), ...drawn];
    const shape = result.columns.map(({ name, type }) => `${name} ${type}`).join(", ");
    const text = [
      `Drawn in the duckdata sidebar for the user: ${String(result.rows.length)} row${result.rows.length === 1 ? "" : "s"} of ${shape}.`,
      ...warnings.map((warning) => `Warning: ${warning}`),
    ].join("\n");
    return { text, shown: { sql, spec, result, warnings } };
  },
  View,
});
