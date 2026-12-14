// build_chart's machinery: read the rows, compile the agent's Svelte component in the browser,
// link its imports to the view's own modules, draw it, and describe or serialize what it drew.
// view.ts loads this module only when the tool runs, so the compiler (900 kB), Tailwind and
// LayerChart never load for another tool.

import { originalPositionFor, TraceMap } from "@jridgewell/trace-mapping";
import { parse } from "es-module-lexer/js";
import { type Component, flushSync, mount, unmount } from "svelte";
import { compile } from "svelte/compiler";
import { compile as tailwind } from "tailwindcss";
import themeCss from "tailwindcss/theme.css?raw";
import utilitiesCss from "tailwindcss/utilities.css?raw";
import { z } from "zod";
import { type Lake, LakeError, type Result, ROWS_PAGE, type Run, sql } from "../../data/client";
import { type Column, ownName, type Value, valueText } from "../../data/protocol";
import { type Answer, type ToolContext } from "../../view/tool";
import { ANSWER_CHARS, count, next, ONE_ANSWER, textParts } from "../../answer";
import Frame from "./Frame.svelte";
import { IMPORTABLE, MODULES, type Namespace, palette } from "./modules";
import { svgOf } from "./svg";
import type definition from "./tool";

/** The name a chart's source goes by in every message about it. */
export const FILENAME = "Chart.svelte";

/** A value as a chart gets it: the wire value, with numbers and instants ready for scales. */
export type ChartValue = Value | Date;
export type ChartRow = Readonly<Record<string, ChartValue>>;
/** What the agent's component is given. */
export interface ChartProps {
  readonly data: readonly ChartRow[];
  readonly columns: readonly Column[];
}

/** What the View draws: the drawn chart, moved into place, and what ends it. */
export interface Shown {
  readonly box: HTMLElement;
  readonly release: () => void;
  readonly host: ToolContext["host"];
}

/**
 * A value for a scale, by its column's type: every integer (bigint on the wire) and DECIMAL
 * (exact digits on the wire) becomes a number, and DATE and TIMESTAMP (ISO text ending in Z) a
 * Date. Past 2^53 a number rounds, which a chart cannot show anyway; infinite dates become Invalid
 * Date. Everything else, nested values included, is as the data layer gives it.
 */
export function chartValue(type: string, value: Value): ChartValue {
  if (typeof value === "bigint") return Number(value);
  if (typeof value !== "string") return value;
  if (type.startsWith("DECIMAL")) return Number(value);
  if (type === "DATE" || type.startsWith("TIMESTAMP")) return new Date(value);
  return value;
}

/** Every row of `text`, keyed by column name, converted for a chart. Rows are read in pages. */
export async function chartRows(lake: Lake, text: string, run: Run): Promise<ChartProps> {
  const result = await lake.query(text, run);
  try {
    const { columns } = result;
    const names = columns.map((column) => column.name);
    const repeated = [...new Set(names.filter((name, i) => names.indexOf(name) !== i))];
    if (repeated.length > 0) {
      throw new LakeError(
        "request",
        `a chart's rows are keyed by column name, and ${repeated.join(", ")} repeat: alias the columns apart`,
      );
    }
    const data: ChartRow[] = [];
    // A page comes back short only at the end, and `stored` is then the whole count.
    for (
      let page = await result.read(0, ROWS_PAGE);
      ;
      page = await result.read(data.length, ROWS_PAGE)
    ) {
      for (const values of page.rows) {
        data.push(
          Object.fromEntries(
            columns.map(({ name, type }, i) => [name, chartValue(type, values[i] ?? null)]),
          ),
        );
      }
      if (page.done && data.length >= page.stored) return { data, columns };
    }
  } finally {
    result.release().catch(() => undefined);
  }
}

/**
 * Line `line` of `source` (1-based) and the two before it, numbered, with a caret under `column`
 * (0-based), as the compiler shows a place.
 */
export function excerpt(source: string, line: number, column: number): string {
  const first = Math.max(1, line - 2);
  const gutter = String(line).length;
  return source
    .split("\n")
    .slice(first - 1, line)
    .map((text, i) => `${String(first + i).padStart(gutter)}: ${text}`)
    .concat(`${" ".repeat(gutter + 2 + column)}^`)
    .join("\n");
}

/** What svelte/compiler throws: a CompileError, whose class it does not export. */
const CompileFailure = z.object({
  message: z.string(),
  code: z.string(),
  start: z.object({ line: z.number(), column: z.number() }).optional(),
});

/** One import of the compiled module: where its specifier is, and whether it sits in quotes. */
interface Import {
  readonly specifier: string;
  readonly start: number;
  readonly end: number;
  readonly quoted: boolean;
}

export interface Compiled {
  /** The component as an ES module, its imports still bare specifiers. */
  readonly code: string;
  readonly map: TraceMap;
  readonly imports: readonly Import[];
  /** The compiler's warnings, each with its line, accessibility advice left out. */
  readonly warnings: readonly string[];
}

/**
 * Compile the agent's component for the browser, in runes mode (one runtime serves the view and
 * every chart, and Svelte 4 syntax would switch that runtime into legacy mode), with its styles
 * injected. A failure throws an Error whose message is ready for the agent: where in Chart.svelte,
 * what, and the lines around it. So does an import of anything the view does not have.
 */
export function compileChart(source: string): Compiled {
  let output: ReturnType<typeof compile>;
  try {
    output = compile(source, {
      filename: FILENAME,
      generate: "client",
      css: "injected",
      runes: true,
      dev: false,
    });
  } catch (error) {
    const failure = CompileFailure.safeParse(error);
    if (!failure.success) throw error;
    const { message, code, start } = failure.data;
    const [first = message, ...rest] = message.split("\n");
    throw new Error(
      start === undefined
        ? `${FILENAME}: ${first} (${code})`
        : [
            `${FILENAME}:${String(start.line)}:${String(start.column + 1)}: ${first} (${code})`,
            excerpt(source, start.line, start.column),
            ...rest,
          ].join("\n"),
      { cause: error },
    );
  }
  const imports: Import[] = [];
  const refused: string[] = [];
  for (const found of parse(output.js.code)[0]) {
    // import.meta, and an import() of a computed name, which fails by itself when it runs.
    if (found.specifier === null || found.specifier === undefined) continue;
    // `<svelte:options runes={false} />` overrides the compile's runes mode, and the module then
    // asks for the flag that would switch the shared runtime into legacy mode.
    if (found.specifier === "svelte/internal/flags/legacy") {
      const lines = source.split("\n");
      const at = lines.findIndex((text) => text.includes("<svelte:options"));
      const column = (lines[at] ?? "").indexOf("<svelte:options");
      throw new Error(
        `${FILENAME}:${at < 0 ? "" : `${String(at + 1)}:${String(column + 1)}:`} the component compiles in legacy (Svelte 4) mode, which the view cannot run: a chart is in runes mode, so drop runes={false} from <svelte:options>.${at < 0 ? "" : `\n${excerpt(source, at + 1, column)}`}`,
      );
    }
    if (!IMPORTABLE.includes(found.specifier)) {
      const at = Math.max(
        source.indexOf(`"${found.specifier}"`),
        source.indexOf(`'${found.specifier}'`),
      );
      const line = at < 0 ? "" : `${String(source.slice(0, at).split("\n").length)}:`;
      refused.push(
        `${FILENAME}:${line} imports "${found.specifier}", which the view does not have`,
      );
      continue;
    }
    imports.push({
      specifier: found.specifier,
      start: found.start,
      end: found.end,
      quoted: found.type === "dynamic",
    });
  }
  if (refused.length > 0) {
    throw new Error(`${refused.join("\n")}\nA chart can import: ${IMPORTABLE.join(", ")}.`);
  }
  return {
    code: output.js.code,
    map: new TraceMap(output.js.map.toString()),
    imports,
    warnings: output.warnings
      .filter((warning) => !warning.code.startsWith("a11y"))
      .map((warning) => {
        const at = warning.start
          ? `${String(warning.start.line)}:${String(warning.start.column + 1)}:`
          : "";
        return `${FILENAME}:${at} ${warning.message.split("\n")[0] ?? ""} (${warning.code})`;
      }),
  };
}

/**
 * An error a chart threw, located in Chart.svelte: its message, with each module's blob: URL
 * named by its specifier again, and the first frame of its stack in the component (`url`), mapped
 * through the compiler's source map to the line the agent wrote.
 */
export function located(
  error: unknown,
  compiled: Pick<Compiled, "map">,
  source: string,
  url: string,
  named: ReadonlyMap<string, string>,
): string {
  const rename = (text: string): string =>
    [...named].reduce((said, [blob, specifier]) => said.replaceAll(blob, specifier), text);
  const message = rename(
    error instanceof Error ? `${error.name}: ${error.message}` : `thrown: ${String(error)}`,
  );
  const stack = error instanceof Error ? (error.stack ?? "") : "";
  const frame = new RegExp(`${url.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}:(\\d+):(\\d+)`).exec(
    stack,
  );
  const position =
    frame === null
      ? undefined
      : originalPositionFor(compiled.map, {
          line: Number(frame[1]),
          column: Number(frame[2]) - 1,
        });
  if (position?.line == null) {
    // A link error has no stack in the chart, but names the export it could not find (Chromium:
    // "module 'layerchart' does not provide an export named 'Nope'", Firefox: "import not found:
    // Nope"): the import statement that asks for that name is the place, the one from that module
    // if two ask for it. A default import is placed at its module's statement.
    const wanted = /export named '([\w$]+)'|import not found: ([\w$]+)/.exec(message);
    const name = wanted?.[1] ?? wanted?.[2];
    const from = /module '([^']+)'/.exec(message)?.[1];
    const statements = [...source.matchAll(/\bimport\b[^;"'`]*?\bfrom\s*(["'])([^"']+)\1/g)];
    const asking = statements.flatMap((statement) => {
      const at =
        name === undefined
          ? -1
          : statement[0].search(new RegExp(`(?<![\\w$])${name.replaceAll("$", "\\$")}(?![\\w$])`));
      return at < 0 ? [] : [{ from: statement[2], at: statement.index + at }];
    });
    const place =
      asking.find((found) => found.from === from) ??
      asking[0] ??
      statements.flatMap((s) => (s[2] === from ? [{ from, at: s.index }] : []))[0];
    if (place === undefined) {
      return `${FILENAME}: ${message}\n(no line of ${FILENAME} is on its stack: it was thrown inside a module the chart uses, from what the chart gave it)`;
    }
    const before = source.slice(0, place.at).split("\n");
    const line = before.length;
    const column = (before.at(-1) ?? "").length;
    return `${FILENAME}:${String(line)}:${String(column + 1)}: ${message}\n${excerpt(source, line, column)}`;
  }
  const { line, column } = position;
  return `${FILENAME}:${String(line)}:${String(column + 1)}: ${message}\n${excerpt(source, line, column)}`;
}

/**
 * The modules a chart imports, keyed for the shims that hand them over: a blob: module can import
 * only URLs, and the view's modules have hashed names, so each import becomes a small module that
 * re-exports one of the view's own from here.
 */
const SHARED = Symbol.for("duckdata/build-chart");
const shared = new Map<string, Namespace>();
Object.defineProperty(globalThis, SHARED, { value: shared });
let shims = 0;

/**
 * Link and run the compiled component: each specifier it imports becomes a blob: module re-exporting
 * the view's own module (`duckdata` for this call), and the component, its imports rewritten to
 * those, is imported from a blob: of its own. Claude's policy allows blob: scripts. The shims stay
 * until `dispose`, when the chart is released, since a dynamic import() in the chart loads its
 * shim only when it runs; the component's URL names its stack frames.
 */
async function load(
  compiled: Compiled,
  source: string,
  duckdata: Namespace,
): Promise<{
  readonly Chart: Component<ChartProps>;
  readonly url: string;
  readonly named: ReadonlyMap<string, string>;
  readonly dispose: () => void;
}> {
  const urls = new Map<string, string>();
  const ids: string[] = [];
  const dispose = (): void => {
    for (const id of ids) shared.delete(id);
    for (const url of urls.values()) URL.revokeObjectURL(url);
  };
  try {
    for (const specifier of new Set(compiled.imports.map((found) => found.specifier))) {
      const loader = Object.entries(MODULES).find(([name]) => name === specifier)?.[1];
      const namespace = loader === undefined ? duckdata : await loader();
      const id = String(++shims);
      shared.set(id, namespace);
      ids.push(id);
      const names = Object.keys(namespace);
      const code = [
        `const m = globalThis[Symbol.for("duckdata/build-chart")].get(${JSON.stringify(id)});`,
        ...names.map((name, i) => `const e${String(i)} = m[${JSON.stringify(name)}];`),
        `export { ${names.map((name, i) => `e${String(i)} as ${JSON.stringify(name)}`).join(", ")} };`,
      ].join("\n");
      urls.set(specifier, URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
    }
    // From the last import back, so each one's offsets still hold.
    const code = [...compiled.imports]
      .sort((a, b) => b.start - a.start)
      .reduce((text, { specifier, start, end, quoted }) => {
        const url = urls.get(specifier) ?? specifier;
        return `${text.slice(0, start)}${quoted ? JSON.stringify(url) : url}${text.slice(end)}`;
      }, compiled.code);
    const url = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
    urls.set(FILENAME, url);
    const named = new Map([...urls].map(([specifier, blob]) => [blob, specifier]));
    let module: unknown;
    try {
      module = await import(/* @vite-ignore */ url);
    } catch (error) {
      throw new Error(located(error, compiled, source, url, named), { cause: error });
    }
    const Chart = z
      .object({ default: z.custom<Component<ChartProps>>((value) => typeof value === "function") })
      .safeParse(module);
    if (!Chart.success) throw new Error(`${FILENAME} did not compile to a component`);
    return { Chart: Chart.data.default, url, named, dispose };
  } catch (error) {
    dispose();
    throw error;
  }
}

/**
 * Tailwind for the page, made on first use: its theme and utilities (no preflight, which would
 * restyle the view), with LayerChart's theme colours set to dd-chart's palette, as one <style>
 * first in <head> so it declares the order of the cascade layers LayerChart's styles use. Every
 * class anywhere in the body is built as it appears, so a tooltip's classes are styled too. Inside
 * a chart ([data-chart]) boxes are border-box, as under dd-chart's preflight, so a LayerChart
 * example's `w-full p-4` fits the view; in the base layer, so `box-content` still overrides it.
 * A failed build is not kept, so the next run tries again.
 */
let styled: Promise<(root: Element) => void> | undefined;
const styling = (): Promise<(root: Element) => void> =>
  (styled ??= (async () => {
    const sheets = new Map([
      ["tailwindcss/theme.css", themeCss],
      ["tailwindcss/utilities.css", utilitiesCss],
    ]);
    const [primary, secondary, success, warning, info] = palette.categorical;
    const compiler = await tailwind(
      `@layer theme, base, components, utilities;
@import "tailwindcss/theme.css" layer(theme);
@import "tailwindcss/utilities.css" layer(utilities);
@theme static {
  --color-primary: ${primary};
  --color-secondary: ${secondary};
  --color-success: ${success};
  --color-warning: ${warning};
  --color-danger: ${secondary};
  --color-info: ${info};
  --color-surface-100: light-dark(${palette.ink.surface}, #1f1f1e);
  --color-surface-200: light-dark(${palette.ink.wash}, #2b2b29);
  --color-surface-300: light-dark(${palette.ink.hairline}, #3d3d3a);
  --color-surface-content: light-dark(${palette.ink.primary}, #e7e7e7);
}
@layer base {
  [data-chart], [data-chart] *, [data-chart] ::before, [data-chart] ::after {
    box-sizing: border-box;
  }
}`,
      {
        loadStylesheet: (id, base) => {
          const content = sheets.get(id);
          return content === undefined
            ? Promise.reject(new Error(`no stylesheet ${id}`))
            : Promise.resolve({ path: id, base, content });
        },
      },
    );
    const sheet = document.createElement("style");
    document.head.prepend(sheet);
    const seen = new Set<string>();
    const add = (root: Element): void => {
      const before = seen.size;
      for (const element of [root, ...root.querySelectorAll("[class]")]) {
        for (const name of element.classList) seen.add(name);
      }
      if (seen.size > before || sheet.textContent === "") {
        sheet.textContent = compiler.build([...seen]);
      }
    };
    new MutationObserver((records) => {
      for (const record of records) {
        if (record.target instanceof Element) add(record.target);
        for (const node of record.addedNodes) if (node instanceof Element) add(node);
      }
    }).observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["class"],
    });
    return add;
  })().catch((error: unknown) => {
    styled = undefined;
    throw error;
  }));

/** One frame drawn, or 100 ms where the host has stopped drawing this frame (scrolled away). */
const frame = (): Promise<void> =>
  new Promise((resolve) => {
    const timer = setTimeout(resolve, 100);
    requestAnimationFrame(() => {
      clearTimeout(timer);
      resolve();
    });
  });

/**
 * What a drawn chart holds, for the agent to check it against what it meant to draw. `laidOut` is
 * whether the host lays the view out at all: a host that hides it (display: none) gives nothing in
 * it a size, however the chart is written.
 */
export interface Drawn {
  readonly laidOut: boolean;
  readonly width: number;
  readonly height: number;
  /** Each top-level svg or canvas with its size: `svg 1214×300`. */
  readonly layers: readonly string[];
  /** Marks by element: `87 circle`. */
  readonly marks: readonly string[];
  /** Whether any layer was drawn with an area. */
  readonly sized: boolean;
  /** The text of each element outside any svg that holds text of its own. */
  readonly html: readonly string[];
  /** Every distinct text label in the svg layers. */
  readonly labels: readonly string[];
}

/** What the answer says of the SVG: none asked for, there is none, inline, or saved to a file. */
export type Picture =
  | { readonly kind: "view" }
  | { readonly kind: "missing" }
  | { readonly kind: "inline"; readonly svg: string }
  | {
      readonly kind: "saved";
      readonly name: string;
      readonly bytes: number;
      readonly chars: number;
      /** The substr parts run_sql reads it in, each within one answer. */
      readonly parts: readonly { readonly start: number; readonly length: number }[];
    };

const MARKS = [
  "path",
  "line",
  "rect",
  "circle",
  "ellipse",
  "polygon",
  "polyline",
  "text",
  "image",
] as const;

function describe(box: HTMLElement, laidOut: boolean): Drawn {
  const { width, height } = box.getBoundingClientRect();
  const marks = MARKS.flatMap((mark) => {
    const count = box.querySelectorAll(`svg ${mark}`).length;
    return count === 0 ? [] : [`${String(count)} ${mark}`];
  });
  const rects = [...box.querySelectorAll("svg, canvas")]
    .filter((layer) => layer.parentElement?.closest("svg") == null)
    .map((layer) => ({ layer, rect: layer.getBoundingClientRect() }));
  return {
    laidOut,
    width,
    height,
    layers: rects.map(
      ({ layer, rect }) =>
        `${layer.localName} ${String(Math.round(rect.width))}×${String(Math.round(rect.height))}`,
    ),
    marks,
    sized: rects.some(({ rect }) => rect.width > 0 && rect.height > 0),
    html: [...box.querySelectorAll("*")]
      .filter(
        (element) =>
          element.closest("svg") == null &&
          [...element.childNodes].some(
            (node) => node.nodeType === Node.TEXT_NODE && (node.textContent ?? "").trim() !== "",
          ),
      )
      .map((element) => element.textContent.trim()),
    labels: [
      ...new Set(
        [...box.querySelectorAll("text")]
          .map((text) => text.textContent.trim())
          .filter((text) => text !== ""),
      ),
    ],
  };
}

/** The JS type a column's values reached the chart as: its first value that is not null. */
const reachedAs = (data: readonly ChartRow[], name: string): string => {
  const value = data.find((row) => (row[name] ?? null) !== null)?.[name] ?? null;
  return value === null
    ? "only nulls"
    : value instanceof Date
      ? "Date"
      : value instanceof Uint8Array
        ? "Uint8Array"
        : Array.isArray(value)
          ? "array"
          : typeof value;
};

/**
 * The answer: what was drawn, and the SVG as `picture` says, within the ANSWER_CHARS an answer
 * carries. A part that can be long (the columns, layers, warnings, HTML text, labels) is given
 * whole if the rest still fits, and otherwise as its count, earlier parts first; undefined if
 * the parts that are always whole (an inline SVG among them) do not fit, when the SVG is saved
 * instead. Labels are left out beside an inline SVG, which holds them.
 */
export function answer(
  { data, columns }: ChartProps,
  warnings: readonly string[],
  drawn: Drawn,
  picture: Picture,
): string | undefined {
  const n = count;
  const whole = (text: string): readonly [string, string] => [text, text];
  const counted = (label: string, total: number, text: string): readonly [string, string] => [
    `\n${label}: ${text}`,
    `\n${label}: ${n(total)}, left out to fit in ${ONE_ANSWER}.`,
  ];
  const quoted = (texts: readonly string[]): string =>
    `${texts.map((text) => JSON.stringify(text)).join(", ")}.`;
  const size = `${String(Math.round(drawn.width))}×${String(Math.round(drawn.height))}`;
  const parts = [
    ...(picture.kind === "missing"
      ? [
          whole(
            drawn.laidOut
              ? "There is no SVG to return: the chart drew no svg or canvas with a size.\n"
              : `There is no SVG to return: the host is not laying out the view (it is hidden), so nothing in it has a size. Call again once the view is shown, or with output "view", which draws when it is.\n`,
          ),
        ]
      : []),
    whole(
      drawn.laidOut
        ? `Drew a ${size} chart of ${n(data.length)} rows in the view.`
        : `Drew a chart of ${n(data.length)} rows in the view, which the host is not laying out (it is hidden): nothing in it has a size yet, and the chart takes the view's when it is shown.`,
    ),
    counted(
      "Columns",
      columns.length,
      `${columns.map(({ name, type }) => `${name} (${type}, reached the chart as ${reachedAs(data, name)})`).join(", ")}.`,
    ),
    counted(
      "Layers",
      drawn.layers.length,
      drawn.layers.length === 0 ? "none." : `${drawn.layers.join(", ")}.`,
    ),
    whole(`\nMarks: ${drawn.marks.length === 0 ? "none" : drawn.marks.join(", ")}.`),
    ...(drawn.laidOut && !drawn.sized
      ? [
          whole(
            `\nNothing was drawn at a size. LayerChart's Chart takes its parent's size: give the parent a height (class="h-[300px]" or style="height: 300px").`,
          ),
        ]
      : []),
    ...(warnings.length === 0
      ? []
      : [counted("Compiler warnings", warnings.length, warnings.join("; "))]),
    ...(drawn.html.length === 0
      ? []
      : [
          counted(
            picture.kind === "view"
              ? "HTML text, outside any svg"
              : "HTML text, outside any svg and so not in the SVG",
            drawn.html.length,
            quoted(drawn.html),
          ),
        ]),
    // Beside an inline SVG, which holds them.
    ...(drawn.labels.length === 0 || picture.kind === "inline"
      ? []
      : [counted("Text", drawn.labels.length, quoted(drawn.labels))]),
    ...(picture.kind === "inline"
      ? [
          whole(
            `\nThe SVG (${n(picture.svg.length)} characters; styles inlined, light colours):\n${picture.svg}`,
          ),
        ]
      : picture.kind === "saved"
        ? [
            whole(
              `\nThe SVG is ${n(picture.chars)} characters, longer than ${ONE_ANSWER}, so it is saved as ${picture.name} (${n(picture.bytes)} bytes), which the view offers as a download where the host does. run_sql reads it in ${n(picture.parts.length)} parts:\n${picture.parts
                .map(({ start, length }) =>
                  next("run_sql", {
                    sql: `select substr(content, ${String(start)}, ${String(length)}) part from read_text('${picture.name}')`,
                  }),
                )
                .join("\n")}`,
            ),
          ]
        : []),
  ];
  let left = parts.reduce((sum, [, short]) => sum + short.length, 0);
  if (left > ANSWER_CHARS) return undefined;
  let text = "";
  for (const [full, short] of parts) {
    left -= short.length;
    text += text.length + full.length + left <= ANSWER_CHARS ? full : short;
  }
  return text;
}

/** Chart URLs being drawn now, so a window error naming another call's chart is left to it. */
const drawing = new Set<string>();

/**
 * build_chart's run: the rows and the compiled component at once (a component that does not
 * compile stops the query), then the component drawn off screen at the view's width, its errors
 * caught, and what it drew described or serialized. The drawn element is what the View shows,
 * and `release` (the View going) ends everything the chart holds.
 */
export async function draw(
  { sql: text, chart: source, output }: z.output<(typeof definition)["input"]>,
  context: ToolContext,
): Promise<Answer<Shown>> {
  // The chart's own reads through `duckdata`: the answer waits for those made while it is drawn;
  // all are stopped when the run is stopped or fails, or the chart is released, and the query
  // results it kept are released with it (those made during the call already at the call's end,
  // by the scoped lake).
  const reads = new AbortController();
  let answered = false;
  context.signal.addEventListener(
    "abort",
    () => {
      if (!answered) reads.abort(context.signal.reason);
    },
    { once: true },
  );
  const own = (run?: Run): Run => ({
    ...run,
    signal: run?.signal === undefined ? reads.signal : AbortSignal.any([reads.signal, run.signal]),
  });
  const pending = new Set<Promise<unknown>>();
  const track = <T>(promise: Promise<T>): Promise<T> => {
    pending.add(promise);
    const settled = (): void => void pending.delete(promise);
    promise.then(settled, settled);
    return promise;
  };
  const kept = new Set<Result>();
  const { lake } = context;
  const duckdata: Namespace = {
    lake: {
      ...lake,
      query: (query: string, run?: Run) =>
        track(
          lake.query(query, own(run)).then((result): Result => {
            kept.add(result);
            return {
              ...result,
              read: (offset, limit) => track(result.read(offset, limit)),
              save: (name, saving) => track(result.save(name, own(saving))),
            };
          }),
        ),
      save: (query: string, name: string, run?: Run) => track(lake.save(query, name, own(run))),
      rows: <T>(query: string, row: z.ZodType<T>, run?: Run) =>
        track(lake.rows(query, row, own(run))),
      files: () => track(lake.files()),
      open: (name: string) => track(lake.open(name)),
      write: (name: string, data: Blob) => track(lake.write(name, data)),
      remove: (name: string) => track(lake.remove(name)),
    } satisfies Lake,
    rows: (query: string) => track(chartRows(lake, query, own()).then(({ data }) => data)),
    sql,
    site: context.site,
    host: context.host,
    palette,
    valueText,
    LakeError,
  };

  const stop = new AbortController();
  const reading = chartRows(context.lake, text, {
    signal: AbortSignal.any([context.signal, stop.signal]),
    progress: context.progress,
  }).catch((error: unknown) => {
    const said = error instanceof Error ? error.message : String(error);
    throw new Error(`sql: ${said}`, { cause: error });
  });
  // Handled here if the component fails first; awaited below otherwise.
  void reading.catch(() => undefined);
  const compiled = (() => {
    try {
      return compileChart(source);
    } catch (error) {
      stop.abort();
      throw error;
    }
  })();
  const linking = load(compiled, source, duckdata);
  const [props, linked, style] = await Promise.all([reading, linking, styling()]).catch(
    async (error: unknown) => {
      stop.abort();
      reads.abort();
      (await linking.catch(() => undefined))?.dispose();
      throw error;
    },
  );

  // The view's width less the Shell's padding (16 px a side), or 720 px where the page has no
  // width yet. A host that hides the view (display: none) lays nothing in it out, so even the
  // box's own set width is 0: that is how a hidden view is told from a chart with no height.
  const page = document.documentElement.clientWidth;
  const box = document.createElement("div");
  box.setAttribute("data-chart", "");
  box.style.cssText = `position: absolute; left: -100000px; top: 0; width: ${String(page > 32 ? page - 32 : 720)}px`;
  document.body.append(box);
  const laidOut = box.getBoundingClientRect().width > 0;
  let drawn: Record<string, unknown> | undefined;
  const release = (): void => {
    reads.abort();
    for (const result of kept) result.release().catch(() => undefined);
    if (drawn !== undefined) void unmount(drawn);
    drawn = undefined;
    box.remove();
    linked.dispose();
  };
  const errors = new Set<unknown>();
  // Window errors during the draw are this chart's unless their stack names another chart being
  // drawn; Chromium's "ResizeObserver loop" notice, which has no error, is no error at all.
  const ours = (error: unknown): boolean => {
    const stack = error instanceof Error ? (error.stack ?? "") : "";
    return stack.includes(linked.url) || ![...drawing].some((other) => stack.includes(other));
  };
  const caught = (event: ErrorEvent): void => {
    const error: unknown = event.error ?? event.message;
    if (event.error == null && event.message.includes("ResizeObserver loop")) return;
    if (ours(error)) errors.add(error);
  };
  const rejected = (event: PromiseRejectionEvent): void => {
    if (ours(event.reason)) errors.add(event.reason);
  };
  try {
    drawing.add(linked.url);
    window.addEventListener("error", caught);
    window.addEventListener("unhandledrejection", rejected);
    try {
      drawn = mount(Frame, {
        target: box,
        props: {
          Chart: linked.Chart,
          ...props,
          onerror: (error: unknown) => {
            errors.add(error);
          },
        },
      });
      // Effects run, LayerChart measures its box (a ResizeObserver, at the next frame), and the
      // chart redraws at that size: two frames. Then, while the chart is reading for itself (an
      // {#await} of duckdata's rows, say), wait for that and draw again. The run's signal stops
      // those reads and the wait.
      const stopped = new Promise<void>((resolve) => {
        reads.signal.addEventListener("abort", () => {
          resolve();
        });
      });
      do {
        await Promise.race([Promise.allSettled([...pending]), stopped]);
        for (let i = 0; i < 3; i++) {
          flushSync();
          style(box);
          if (i < 2) await frame();
        }
      } while (pending.size > 0 && !context.signal.aborted);
    } catch (error) {
      errors.add(error);
    } finally {
      drawing.delete(linked.url);
      window.removeEventListener("error", caught);
      window.removeEventListener("unhandledrejection", rejected);
    }
    context.signal.throwIfAborted();
    if (errors.size > 0) {
      throw new Error(
        [...errors]
          .map((error) => located(error, compiled, source, linked.url, linked.named))
          .join("\n\n"),
      );
    }

    const described = describe(box, laidOut);
    const say = (picture: Picture): string => {
      const said = answer(props, compiled.warnings, described, picture);
      if (said === undefined) {
        throw new Error(`what was drawn is longer than ${ONE_ANSWER}`);
      }
      return said;
    };
    const shown: Shown = { box, release, host: context.host };
    if (output === "view") {
      answered = true;
      return { text: say({ kind: "view" }), shown };
    }
    const svg = svgOf(box);
    if (svg === undefined) throw new Error(say({ kind: "missing" }));
    const inline = answer(props, compiled.warnings, described, { kind: "inline", svg });
    if (inline !== undefined) {
      answered = true;
      return { text: inline, shown };
    }
    // Named for the call, so drawing the same chart again replaces its file.
    const name = ownName("chart", "svg", text, source, output);
    const saved = await context.lake.write(name, new Blob([svg], { type: "image/svg+xml" }));
    answered = true;
    return {
      text: say({
        kind: "saved",
        name: saved.name,
        bytes: saved.bytes,
        chars: svg.length,
        parts: textParts(svg),
      }),
      shown,
    };
  } catch (error) {
    release();
    throw error;
  }
}
