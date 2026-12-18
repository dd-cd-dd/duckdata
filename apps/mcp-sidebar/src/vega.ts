// A chart is a Vega-Lite spec drawn over the rows of a query (https://vega.github.io/vega-lite/).
// build_chart draws it headless first, so the model hears what is wrong with it before the user
// sees anything; its View then draws the same thing in the sidebar with an SVG.

import { logger, parse, View, Warn } from "vega";
import { compile, type TopLevelSpec } from "vega-lite";
import type { Result } from "./protocol";

/** The most rows a chart draws: more is a table, so it is aggregated in SQL. */
export const CHART_ROWS = 5000;

/** What a model's spec must have to be one: a mark or a composition. Vega-Lite checks the rest. */
export const isSpec = (
  spec: Record<string, unknown>,
): spec is Record<string, unknown> & TopLevelSpec =>
  ["mark", "layer", "facet", "repeat", "concat", "hconcat", "vconcat"].some((key) => key in spec);

/**
 * The rows as Vega-Lite reads them: objects keyed by column name. BIGINTs become numbers, and a
 * DATE or TIMESTAMP becomes the local Date of the same wall-clock time, so axes read as the lake
 * does (its times are UTC) wherever the user is.
 */
export function toData({ columns, rows }: Result): Record<string, unknown>[] {
  return rows.map((row) =>
    Object.fromEntries(
      columns.map(({ name, type }, i): [string, unknown] => {
        const cell = row[i] ?? null;
        if (typeof cell === "bigint") return [name, Number(cell)];
        if (typeof cell === "string" && /^(DATE|TIMESTAMP)\b/.test(type)) {
          const [y = 0, mo = 1, d = 1, h = 0, mi = 0, s = 0, ms = 0] = cell
            .split(/[-: .]/)
            .map((part, at) => (at === 6 ? Number(part.padEnd(3, "0").slice(0, 3)) : Number(part)));
          return [name, new Date(y, mo - 1, d, h, mi, s, ms)];
        }
        return [name, cell];
      }),
    ),
  );
}

/** Text and lines take the page's colour, so a chart reads in the host's light and dark themes. */
const INK = "currentColor";
const CONFIG = {
  background: "transparent",
  view: { stroke: "transparent" },
  axis: { labelColor: INK, titleColor: INK, domainColor: INK, tickColor: INK, gridOpacity: 0.15 },
  legend: { labelColor: INK, titleColor: INK },
  header: { labelColor: INK, titleColor: INK },
  title: { color: INK, subtitleColor: INK },
  text: { color: INK },
};

/**
 * Draws `spec` over `result` into `container` (headless without one, which still runs every
 * transform and scale). Resolves with what Vega-Lite and Vega warned about, and `finalize`, which
 * stops a drawn chart's listeners (window resize, hover); rejects with the first error, in their
 * words. A headless view is finalized before it resolves.
 */
export async function draw(
  spec: TopLevelSpec,
  result: Result,
  container?: HTMLElement,
): Promise<{ readonly warnings: string[]; readonly finalize: () => void }> {
  const said: { error: string[]; warn: string[] } = { error: [], warn: [] };
  // Vega logs a failed transform rather than throwing it, so both kinds are kept and the
  // first error thrown once it has run.
  const log = logger(Warn, undefined, (method, _, args) => {
    if (method !== "log") said[method].push(args.map(String).join(" "));
  });
  const values = toData(result);
  // A drawn chart of one view (or its layers) is as wide as the sidebar, unless the spec says
  // otherwise; Vega-Lite takes "container" for no other, so a facet or concat keeps its sizes.
  const encoding: unknown = "encoding" in spec ? spec.encoding : undefined;
  const composed =
    ["facet", "repeat", "concat", "hconcat", "vconcat"].some((key) => key in spec) ||
    (typeof encoding === "object" &&
      encoding !== null &&
      ["row", "column", "facet"].some((key) => key in encoding));
  const width: { width?: "container" } =
    container === undefined || composed || "width" in spec ? {} : { width: "container" };
  const { spec: vega } = compile(
    { ...spec, ...width, data: { values } },
    { config: CONFIG, logger: log },
  );
  const view = new View(parse(vega), {
    logger: log,
    renderer: container === undefined ? "none" : "svg",
    ...(container !== undefined && { container }),
    hover: true,
  });
  // Kept only when it is drawn and drew without error.
  let kept = false;
  try {
    await view.runAsync();
    const [error] = said.error;
    if (error !== undefined) throw new Error(error);
    kept = container !== undefined;
  } finally {
    if (!kept) view.finalize();
  }
  return { warnings: said.warn, finalize: () => void view.finalize() };
}
