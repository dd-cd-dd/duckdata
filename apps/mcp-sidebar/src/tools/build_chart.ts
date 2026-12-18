// build_chart: the model's TypeScript, taken as execute takes it, but run in the page itself (the
// sidebar's iframe is the sandbox and its input is trusted), so it has the DOM: it returns the
// element to show, which its View puts in the sidebar. Its types are stripped and each import made
// a `require` (sucrase); `require` hands over the page's own module of that specifier (MODULES),
// so a LayerChart chart mounts on the page's one Svelte runtime. `tools` are the six of API, each
// run as the host's call of it runs, within this call; the console is captured as execute's is.
// The answer (DEFINITIONS.build_chart.output) is the console's entries.

// The order of the cascade layers LayerChart's component styles use, declared before them.
import "layerchart/core.css";
import type { z } from "zod";
import { API_NAMES, DEFINITIONS } from "../definitions";
import { capture, thrown } from "../sandbox";
import { defineTool } from "../tool";
import View from "./BuildChart.svelte";
import { transpile } from "./execute";

/** A module as the code sees it: its exports by name, `default` included. */
type Namespace = Readonly<Record<string, unknown>>;

/**
 * What the code can import, by the specifier it writes: each a dynamic import of the page's own
 * bundle (one module in it, loaded only when code imports it), so a chart shares the page's
 * Svelte runtime, LayerChart and d3.
 */
const MODULES = {
  svelte: () => import("svelte"),
  "svelte/animate": () => import("svelte/animate"),
  "svelte/attachments": () => import("svelte/attachments"),
  "svelte/easing": () => import("svelte/easing"),
  "svelte/events": () => import("svelte/events"),
  "svelte/motion": () => import("svelte/motion"),
  "svelte/reactivity": () => import("svelte/reactivity"),
  "svelte/store": () => import("svelte/store"),
  "svelte/transition": () => import("svelte/transition"),
  layerchart: () => import("layerchart"),
  "layerchart/svg": () => import("layerchart/svg"),
  "layerchart/canvas": () => import("layerchart/canvas"),
  "layerchart/html": () => import("layerchart/html"),
  "layerchart/geo": () => import("layerchart/geo"),
  "layerchart/hierarchy": () => import("layerchart/hierarchy"),
  "layerchart/force": () => import("layerchart/force"),
  "layerchart/graph": () => import("layerchart/graph"),
  "d3-array": () => import("d3-array"),
  "d3-color": () => import("d3-color"),
  "d3-format": () => import("d3-format"),
  "d3-geo": () => import("d3-geo"),
  "d3-hierarchy": () => import("d3-hierarchy"),
  "d3-interpolate": () => import("d3-interpolate"),
  "d3-scale": () => import("d3-scale"),
  "d3-scale-chromatic": () => import("d3-scale-chromatic"),
  "d3-shape": () => import("d3-shape"),
  "d3-time": () => import("d3-time"),
  "d3-time-format": () => import("d3-time-format"),
  // The d3 umbrella is these modules re-exported together.
  d3: async (): Promise<Namespace> =>
    Object.fromEntries(
      (
        await Promise.all([
          import("d3-array"),
          import("d3-color"),
          import("d3-format"),
          import("d3-geo"),
          import("d3-hierarchy"),
          import("d3-interpolate"),
          import("d3-scale"),
          import("d3-scale-chromatic"),
          import("d3-shape"),
          import("d3-time"),
          import("d3-time-format"),
        ])
      ).flatMap((part) => Object.entries(part)),
    ),
} satisfies Record<string, () => Promise<Namespace>>;

/** The code's parameters, on its own first line so its lines keep their numbers. */
const PREFIX = "(async (tools, console, require) => {";
/** It names the code build_chart.ts, which its stack frames carry and a thrown error's line is read from. */
const SUFFIX = "\n})\n//# sourceURL=build_chart.ts";

type Output = z.output<typeof DEFINITIONS.build_chart.output>;

/** The console's entries, one a line, as execute prints them. */
const logged = ({ logs, dropped }: Output): string[] => [
  ...logs.map(({ level, text }) => `console.${level}: ${text}`),
  ...(dropped === 0
    ? []
    : [`${dropped.toLocaleString("en-US")} more console entries were left out.`]),
];

export default defineTool({
  name: "build_chart",
  input: DEFINITIONS.build_chart.input,
  output: DEFINITIONS.build_chart.output,
  run: async ({ code }, { call, signal }) => {
    const js = transpile(code, PREFIX, SUFFIX, ["typescript", "imports"]);
    // `require` is synchronous, so every module the code names is loaded first.
    const loaders = new Map<string, () => Promise<Namespace>>(Object.entries(MODULES));
    const loaded = new Map(
      await Promise.all(
        [...new Set([...js.matchAll(/\brequire\((["'])(.+?)\1\)/g)].map(([, , name = ""]) => name))]
          .flatMap((name) => {
            const load = loaders.get(name);
            return load === undefined ? [] : [{ name, load }];
          })
          // __esModule: sucrase then reads a default import as the module's default export.
          .map(async ({ name, load }) => [name, { ...(await load()), __esModule: true }] as const),
      ),
    );
    const require = (name: string): Namespace => {
      const module = loaded.get(name);
      if (module === undefined)
        throw new Error(
          `build_chart's code cannot import "${name}": it can import ${[...loaders.keys()].join(", ")}`,
        );
      return module;
    };
    const tools = Object.fromEntries(
      API_NAMES.map((name) => [
        name,
        async (args: unknown = {}): Promise<unknown> => {
          const answer = await call(name, args, signal);
          if (answer.isError) throw new Error(answer.text);
          return answer.output;
        },
      ]),
    );
    const logs: Output["logs"] = [];
    const { console, dropped } = capture(
      (level, text) => {
        logs.push({ level, text });
      },
      () => undefined,
    );
    let element: unknown;
    try {
      // Indirect, so the code sees only globals and its three arguments.
      const ran: unknown = globalThis.eval(js);
      if (typeof ran !== "function") throw new TypeError("the code did not compile to a function");
      element = await Reflect.apply(ran, undefined, [tools, console, require]);
    } catch (error) {
      const output = { logs, dropped: dropped() };
      throw new Error(
        [`the code threw ${thrown(error, "build_chart.ts")}`, ...logged(output)].join("\n"),
        { cause: error },
      );
    }
    const output = { logs, dropped: dropped() };
    if (!(element instanceof Element))
      throw new Error(
        [
          `the code returned ${element === undefined ? "nothing" : typeof element}, not an element: return the HTMLElement to draw`,
          ...logged(output),
        ].join("\n"),
      );
    return { output, shown: element };
  },
  text: (output) => ["Drawn in the duckdata sidebar for the user.", ...logged(output)].join("\n"),
  View,
});
