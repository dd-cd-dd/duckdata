// What a chart component can import, by the bare specifier it writes. Each loader is a dynamic
// import of the view's own bundle, so a chart gets the same Svelte runtime, LayerChart and d3 as
// the view (one instance of each), served from the site under assets/, and a module is fetched
// only when a chart imports it. `duckdata`, the call's own lake and host, is made by chart.ts.

import { plotlyInk as ink, plotly } from "../../../../dd-chart/src/palette";

/** A module as a chart sees it: its exports by name, `default` included. */
export type Namespace = Readonly<Record<string, unknown>>;

/**
 * The bundle's modules a chart may import.
 *
 * Svelte's compiled output imports three of `svelte/internal/*` itself, which must be the view's
 * own runtime: the compiler's output contract, with compiler and runtime one pinned package. The
 * workspace's eslint.config.js turns svelte/no-svelte-internal off for this file alone, and says
 * why. `svelte/internal/flags/*` are left out on purpose: each switches a mode for the whole
 * runtime, and the compile forces runes mode and refuses template `await`, so none is asked for.
 */
export const MODULES = {
  svelte: () => import("svelte"),
  "svelte/internal/client": () => import("svelte/internal/client"),
  "svelte/internal/disclose-version": () => import("svelte/internal/disclose-version"),
  "svelte/internal/init-operations": () => import("svelte/internal/init-operations"),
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
  // The d3 umbrella is these modules re-exported together, so `import * as d3 from "d3"` and
  // `import { scaleLinear } from "d3"` work for the parts the view has.
  d3: async (): Promise<Namespace> => {
    const parts = await Promise.all(
      (
        [
          "d3-array",
          "d3-color",
          "d3-format",
          "d3-geo",
          "d3-hierarchy",
          "d3-interpolate",
          "d3-scale",
          "d3-scale-chromatic",
          "d3-shape",
          "d3-time",
          "d3-time-format",
        ] as const
      ).map((name) => MODULES[name]()),
    );
    return Object.fromEntries(parts.flatMap((part) => Object.entries(part)));
  },
} satisfies Record<string, () => Promise<Namespace>>;

/** Every specifier a chart may import, for the tool's description and its refusals. */
export const IMPORTABLE: readonly string[] = [...Object.keys(MODULES), "duckdata"];

/** dd-chart's palettes and inks, so a chart here can look like the dashboards. */
export const palette = { ...plotly, ink } as const;
