// The six tools the duckdata sidebar offers as app tools, so the agent has them only while a
// sidebar is open (infra/mcp-sidebar.ts says why; its INSTRUCTIONS and open-duckdata name them).
// TOOLS is what onlisttools answers, one constant list: Claude asks again for approval when a
// definition changes. Each `input` checks a call's arguments; a z.strictObject, so a key a tool does
// not take is refused by name rather than dropped. No DOM here: the tests read it in Node.
//
// Claude lists an app tool by its name and the first line of its description (200 characters at
// most), and reads the rest only when it looks the tool up, so each first line stands alone.

import { z } from "zod";

/**
 * One name of a lake path or a column glob: SQL-quoted ("odd.name", "" for a quote inside) and
 * taken as written, or bare, where * matches any run of characters and ? one.
 */
const NAME = String.raw`"(?:[^"]|"")+"|[^."\s]+`;
const LakePath = z
  .string()
  .trim()
  .regex(
    new RegExp(`^(?:${NAME})(?:\\.(?:${NAME}))*$`),
    "a lake path is dot-separated names, such as data.bls.ces or lake.data.bls.ces.annual",
  );
const ColumnGlob = z
  .string()
  .trim()
  .regex(new RegExp(`^(?:${NAME})$`), "a column glob is one name, such as *_fips");
const Sql = z.string().trim().min(1);
const DocPaths = z.array(z.string().trim().min(1)).min(1);

/** Each tool by name; `DEFINITIONS[name].input.safeParse(args)` checks a call. */
export const DEFINITIONS = {
  show_tables: {
    title: "Show the lake's tables",
    description:
      "List the lake's tables as a tree under each schema given, with every table's exact row count and comment.\n\n" +
      "Counts come from DuckLake's catalog, so no data is read. show_columns gives a table's columns.",
    input: z.strictObject({
      schemas: z
        .array(LakePath)
        .min(1)
        .default(["data"])
        .describe(
          "Schema paths: lake.data, lake.raw.bls, lake.data.fred.series, lake.raw.* (each raw source), or lake for every table; the leading lake. may be left out",
        ),
    }),
  },
  show_columns: {
    title: "Show the lake's columns",
    description:
      "List the columns of lake tables, or of every table under a schema: each column's type, NOT NULL and comment, and each table's exact row count and comment.",
    input: z.strictObject({
      tables: z
        .array(LakePath)
        .min(1)
        .describe(
          'Table or schema paths: lake.data.bls.ces.annual, lake.data.bls.ces (every table under it), lake.data.**.*_annual; the leading lake. may be left out. * matches within one name, ** any number of names; SQL\'s "quotes" keep a name as written',
        ),
      columns: z
        .array(ColumnGlob)
        .min(1)
        .default(["*"])
        .describe("Column-name globs, such as *_fips; a table with no matching column is left out"),
    }),
  },
  run_sql: {
    title: "Run SQL on the lake",
    description:
      "Run DuckDB SQL on the lake in the user's browser and return its rows as a markdown table, at most 1,000 of them.\n\n" +
      "The lake is attached read-only as `lake` (select … from lake.data.bls.ces.annual). DuckDB in UTC, with parquet, json and icu; nothing outside the lake can be read. Tables you create last until the sidebar closes or a query is stopped. Each column is headed name (TYPE), the result's own types (show_columns gives the catalog's). NULL reads NULL; a string that would read as something else is quoted ('NULL', ''); a value over 1,000 characters is cut. An answer that leaves rows out (past 1,000, or past about 90,000 characters) says so in its first line: aggregate, or page with LIMIT and OFFSET.",
    input: z.strictObject({
      sql: Sql.describe(
        "DuckDB SQL; statements run in order, and the last one's rows are the answer",
      ),
    }),
  },
  build_chart: {
    title: "Build a chart",
    description: `Chart the rows of DuckDB SQL with a Vega-Lite spec: it is checked in the sidebar, and the answer is the draw_chart call that draws it inline for the user.

A chart is two calls with the same arguments. build_chart runs sql and draws spec over its rows out of sight, then answers with what to fix, or with the rows' columns and "Next: draw_chart {...}". draw_chart then draws it in the conversation: pass it that answer's arguments unchanged, and fix and rebuild after an error rather than drawing.
- sql: as run_sql takes it; the last statement's rows are the data, at most 5,000, so aggregate or filter in SQL. Alias columns to plain names: Vega-Lite reads a dot or bracket in a field as a path.
- spec: Vega-Lite 6 with no data: the rows are its data and their columns its fields. Give every field a type. Long rows, one per point with the series in a column on color, chart most easily: {"mark":"line","encoding":{"x":{"field":"month","type":"temporal"},"y":{"field":"jobs","type":"quantitative"},"color":{"field":"state","type":"nominal"}}}
- Integers and DECIMALs are numbers, a year column too: make_date(year, 1, 1) AS year puts it on a temporal axis. DATE and TIMESTAMP are the times as stored, read as the user's local time: use timeUnits such as yearmonth, never utc ones.
- The chart is as wide as the conversation and Vega-Lite's height, in the user's theme: leave out width, config and background unless asked.`,
    input: z.strictObject({
      sql: Sql.describe("DuckDB SQL on the lake; its rows, at most 5,000, are the chart's data"),
      spec: z
        .record(z.string(), z.unknown())
        .refine((spec) => !Object.hasOwn(spec, "data"), {
          error: "leave data out: the rows of sql are the chart's data",
        })
        .describe("A Vega-Lite 6 spec without data, whose fields are the query's column names"),
    }),
  },
  ls_docs: {
    title: "List the docs",
    description:
      "List the docs' markdown files (docs.mallard.fish) under paths or globs, as `ls -p` lists them, with each file's size in bytes and title.\n\n" +
      "Read a file with grep_docs, pattern ^ and its path.",
    input: z.strictObject({
      paths: DocPaths.default(["docs"]).describe(
        "Paths or globs under docs/, or docs.mallard.fish page URLs: docs (or .), docs/dev, docs/*/README.md, docs/**/*.md (every file). * and ? match within a name, ** across directories, [a-z] and {a,b} as in bash, and a trailing / only directories. A glob with no / matches at any depth: README.md is every README",
      ),
    }),
  },
  grep_docs: {
    title: "Search the docs",
    description:
      "Search the docs' markdown files (docs.mallard.fish) for a regex, printed as `rg -n` prints: path:N:text, context lines path-N-text.\n\n" +
      "JavaScript regex syntax; a match is within one line. Output comes in pages of at most 400 lines: a longer one says so first and gives the next page's call.",
    input: z.strictObject({
      pattern: z
        .string()
        .min(1)
        .describe(
          "A JavaScript regex (no slashes or flags), or literal text with fixed_strings. ^ matches every line, so it prints whole files",
        ),
      paths: DocPaths.default(["docs"]).describe(
        "Paths or globs under docs/, or page URLs, as ls_docs takes them; a directory is searched with everything under it (docs/dev)",
      ),
      case: z
        .enum(["smart", "sensitive", "insensitive"])
        .default("smart")
        .describe(
          "smart (-S): case-insensitive unless the pattern has an uppercase letter; sensitive (-s); insensitive (-i)",
        ),
      fixed_strings: z.boolean().default(false).describe("-F: the pattern is literal text"),
      context: z.int().min(0).default(0).describe("-C: lines before and after each match"),
      output: z
        .enum(["lines", "files_with_matches", "count"])
        .default("lines")
        .describe(
          "lines: path:N:text (rg -n); files_with_matches (-l); count (-c): path:N per file",
        ),
      offset: z
        .int()
        .min(0)
        .default(0)
        .describe("The output line to start at; a long answer ends with the next page's call"),
    }),
  },
} as const;

export type ToolName = keyof typeof DEFINITIONS;

export const isToolName = (name: string): name is ToolName => Object.hasOwn(DEFINITIONS, name);

/** An object's JSON Schema as plain JSON, which is what an app tool's listing takes. */
const InputSchema = z.looseObject({
  type: z.literal("object"),
  properties: z.record(z.string(), z.json()).optional(),
  required: z.array(z.string()).optional(),
});

/** What onlisttools answers: the six, never changing while the sidebar is open. */
export const TOOLS = Object.entries(DEFINITIONS).map(([name, { title, description, input }]) => ({
  name,
  title,
  description,
  // zod writes z.int()'s safe-integer bound into the schema, which no argument reaches.
  inputSchema: InputSchema.parse(
    z.toJSONSchema(input, {
      io: "input",
      override: ({ jsonSchema }) => {
        if (jsonSchema.maximum === Number.MAX_SAFE_INTEGER) delete jsonSchema.maximum;
      },
    }),
  ),
  // Every tool reads the lake or its docs in the user's browser and changes nothing.
  annotations: { readOnlyHint: true },
}));
