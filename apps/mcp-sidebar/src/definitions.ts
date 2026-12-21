// The seven tools the duckdata sidebar offers as app tools, so the agent has them only while a
// sidebar is open (infra/mcp-sidebar.ts says why; its INSTRUCTIONS and open-duckdata name them):
// the six of API, which code can call too, and execute, which runs that code with API_DECLARATIONS
// in its description. TOOLS is what onlisttools answers, one constant list: Claude asks again for
// approval when a definition changes. Each `input` checks a call's arguments; a z.strictObject, so
// a key a tool does not take is refused by name rather than dropped. Each `output` is the tool's
// answer as plain JSON (structuredContent), which its text is printed from and execute's code
// receives: bounded with the text, and saying what it left out. (Claude reads structuredContent
// only when a result has no text, so its JSON may run to about twice the text's room.) No DOM
// here: the tests read it in Node.
//
// Claude lists an app tool by its name and the first line of its description (200 characters at
// most), and reads the rest only when it looks the tool up, so each first line stands alone.

import { z } from "zod";
import { declarations, jsonSchema } from "./declarations";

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

/** A cell of a result as JSON carries it (run_sql's Cell). */
export type Json = null | boolean | number | string | Json[] | { [field: string]: Json };
const Cell: z.ZodType<Json> = z
  .union([
    z.null(),
    z.boolean(),
    z.number(),
    z.string(),
    z.array(z.lazy(() => Cell)),
    z.record(
      z.string(),
      z.lazy(() => Cell),
    ),
  ])
  .meta({
    id: "Cell",
    description:
      'A value as JSON: NULL is null; integers are numbers, but one past ±9007199254740991 (Number.MAX_SAFE_INTEGER) is its digits as a string; DECIMAL, FLOAT and DOUBLE are numbers, but NaN and ±infinity are "nan", "inf", "-inf"; DATE, TIME, TIMESTAMP, INTERVAL and BLOB are text as DuckDB prints them (2024-01-31, 2024-01-31 12:30:00); a LIST is an array, a STRUCT or MAP an object',
  });
const Count = z.int().nonnegative();
const Column = z.object({
  name: z.string(),
  type: z.string().describe("DuckDB's name for it: BIGINT, VARCHAR[], STRUCT(a INTEGER)"),
});
const Comment = z
  .array(z.string())
  .describe("Its comment's lines, blank ones dropped; [] for none");
const Notes = z.array(z.string());
const Code = z.string().regex(/\S/, "code is empty: give the body of an async function");
/** The console methods execute and build_chart capture, each entry's level. */
export const LEVELS = ["log", "info", "warn", "error", "debug"] as const;
export type Level = (typeof LEVELS)[number];
const Logs = z
  .array(
    z.object({
      level: z.enum(LEVELS),
      text: z
        .string()
        .describe(
          "Its arguments, space-separated: strings as they are, other values as JSON; past 2,000 characters cut, ending …(+N chars)",
        ),
    }),
  )
  .describe("What the code wrote to the console, in order");

const LakeTable = z.object({
  name: z.string().describe("As SQL writes it, quoted only where it must be"),
  path: z.string().describe("As SQL names it: lake.data.bls.ces.annual"),
  rows: Count.describe("Its exact row count"),
  comment: Comment,
});
/** A schema of the lake and everything under it; the lake itself is the schema named lake. */
export interface LakeSchema {
  name: string;
  path: string;
  table_count: number;
  schemas: LakeSchema[];
  tables: z.output<typeof LakeTable>[];
}
const LakeSchema: z.ZodType<LakeSchema> = z
  .object({
    name: z.string().describe("Its own name as SQL writes it; lake for the lake"),
    path: z.string().describe("As SQL names it: lake.data.bls, or lake"),
    table_count: Count.describe("How many tables it holds, at any depth"),
    schemas: z.array(z.lazy(() => LakeSchema)),
    tables: z.array(LakeTable).describe("Its own tables; [] in a tree of schemas alone"),
  })
  .meta({ id: "LakeSchema", description: "A schema of the lake and everything under it" });

const DocEntry = z
  .discriminatedUnion("kind", [
    z.object({ kind: z.literal("dir"), name: z.string() }),
    z.object({
      kind: z.literal("file"),
      name: z.string().describe("As ls prints it: its path in a files block, else its name"),
      path: z.string().describe("docs/knowledge-base/bls/README.md"),
      bytes: Count,
      title: z.string().describe("Its first # heading"),
      url: z.string().describe("The docs.mallard.fish page it renders to"),
    }),
  ])
  .meta({ id: "DocEntry", description: "A directory or a markdown file of the docs" });

const Line = z.int().positive().describe("1-based");
const Cut = Count.describe("Characters left out past the first 1,000; 0 when whole");
const GrepLine = z
  .discriminatedUnion("kind", [
    z.object({
      kind: z.literal("match"),
      path: z.string(),
      line: Line,
      text: z.string(),
      cut: Cut,
      hits: z
        .array(z.tuple([Count, Count]))
        .describe("[start, end) of each match in text, in UTF-16 units"),
    }),
    z.object({
      kind: z.literal("context"),
      path: z.string(),
      line: Line,
      text: z.string(),
      cut: Cut,
    }),
    z.object({ kind: z.literal("break").describe("rg's -- between groups of context lines") }),
    z.object({
      kind: z.literal("file").describe("output files_with_matches: a file with a match"),
      path: z.string(),
    }),
    z.object({
      kind: z.literal("count").describe("output count: a file's matching lines"),
      path: z.string(),
      count: z.int().positive(),
    }),
  ])
  .meta({ id: "GrepLine", description: "An output line, as rg prints it" });

/** The tools code can call as well as the model (execute's `tools`), by name. */
const API = {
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
    output: z
      .object({
        notes: Notes.describe(
          "Paths that picked no schema, and, when the tables did not fit, that the trees are schemas alone, with the call for the first",
        ),
        complete: z
          .boolean()
          .describe("false when the trees are schemas alone, their tables left out"),
        trees: z.array(LakeSchema).describe("One per schema picked, in path order"),
      })
      .describe("The schemas picked, each as a tree of its schemas and tables"),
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
    output: z
      .object({
        notes: Notes.describe(
          "Paths that named no table, how many tables the globs kept, and the call for what did not fit",
        ),
        complete: z
          .boolean()
          .describe("false when tables or columns did not fit; the notes give the call for them"),
        tables: z.array(
          z.object({
            path: z.string().describe("As SQL names it: lake.data.bls.ces.annual"),
            rows: Count.describe("Its exact row count"),
            comment: Comment,
            column_count: Count.describe("How many columns it has in all"),
            columns: z
              .array(
                z.object({
                  name: z.string().describe("As SQL writes it, quoted only where it must be"),
                  type: z.string(),
                  not_null: z.boolean(),
                  comment: Comment,
                }),
              )
              .describe("The columns the globs pick, in the table's order"),
          }),
        ),
      })
      .describe("The tables picked, in path order, each with the columns picked"),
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
    output: z
      .object({
        note: z.string().describe("How many rows, or which were left out and how to read them"),
        complete: z.boolean().describe("Whether rows holds every row the SQL returned"),
        columns: z.array(Column).describe("The result's columns and their own types"),
        rows: z
          .array(z.array(Cell))
          .describe(
            "Each row's cells in column order: at most 1,000 rows, and no more than fit in about 90,000 characters",
          ),
        cut: z
          .array(z.object({ row: Count, column: Count, chars: z.int().positive() }))
          .describe(
            "Each value cut: a string to its first 1,000 characters, a LIST, STRUCT or MAP to its first items within 1,000 characters of JSON; its row and column (indexes into rows and columns) and how many characters were left out (of its JSON, for a LIST, STRUCT or MAP); read the rest with substr or list_slice",
          ),
      })
      .describe("The rows of the last statement, as typed values"),
  },
  build_chart: {
    title: "Build a chart",
    description: `Run TypeScript in the duckdata sidebar that returns an HTMLElement, such as a LayerChart chart it mounted, which the sidebar shows the user as this call's view.

code is taken as execute takes it: the body of an async function, its types stripped, with tools (as execute declares them) and console in scope. It runs in the sidebar's page, with the DOM, and returns the element to draw. It may import these by name (a default import is undefined):
- svelte (mount), and svelte/animate, attachments, easing, events, motion, reactivity, store and transition
- layerchart (LineChart, AreaChart, BarChart, ScatterChart, PieChart, ArcChart, or Chart and its marks), and layerchart/svg, canvas, html, geo, hierarchy, force and graph
- d3-array, d3-color, d3-format, d3-geo, d3-hierarchy, d3-interpolate, d3-scale, d3-scale-chromatic, d3-shape, d3-time and d3-time-format, or d3 for them all
The element is not in the page until the code returns: give it a height, and a chart takes the sidebar's width once shown. LayerChart's core styles are loaded but no theme, so a mark is drawn in the text's color unless given its own. Rows come as run_sql answers them (Cell), a DATE as text: make it a Date for a time axis.

The answer is what the code logged. A transpile error names its line:column; a thrown error, its line.

\`\`\`ts
import { mount } from "svelte";
import { LineChart } from "layerchart";
const { rows } = await tools.run_sql({
  sql: "select date, value from lake.data.fred.series.observations where series_id = 'FEDFUNDS' and latest order by date",
});
const data = rows.map(([date, value]) => ({ date: new Date(String(date) + "T00:00"), rate: Number(value) }));
const target = document.createElement("div");
target.style.height = "300px";
mount(LineChart, { target, props: { data, x: "date", y: "rate" } });
return target;
\`\`\``,
    input: z.strictObject({
      code: Code.describe(
        "TypeScript, as execute takes it: the body of an async function, which may import svelte, layerchart and d3 by name, may await tools.<tool>(args), and returns the HTMLElement to draw",
      ),
    }),
    output: z
      .object({
        logs: Logs,
        dropped: Count.describe("Console entries left out past about 20,000 characters"),
      })
      .describe(
        "What the code wrote to the console; the element it returned is drawn in the sidebar",
      ),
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
    output: z
      .object({
        missing: Notes.describe("What ls says of each path that names nothing, and what is there"),
        blocks: z
          .array(
            z.discriminatedUnion("kind", [
              z.object({ kind: z.literal("files"), entries: z.array(DocEntry) }),
              z.object({ kind: z.literal("dir"), dir: z.string(), entries: z.array(DocEntry) }),
            ]),
          )
          .describe("The files named by path, then each directory's contents, sorted by name"),
      })
      .describe("The listing, as ls -p lists it"),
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
    output: z
      .object({
        note: z
          .string()
          .describe(
            "Paths that named nothing, the page's place and the next page's call, or that nothing matched",
          ),
        offset: Count.describe("The page's first line's place in the output, from 0"),
        end: Count.describe("The place after the page's last line: the next page's offset"),
        total: Count.describe("How many lines the whole output has"),
        lines: z.array(GrepLine),
      })
      .describe("A page of the output, at most 400 lines of at most 1,000 characters"),
  },
} as const;

export type ApiName = keyof typeof API;
export const isApiName = (name: string): name is ApiName => Object.hasOwn(API, name);
export const API_NAMES: readonly ApiName[] = Object.keys(API).filter((name) => isApiName(name));

/** API as TypeScript: `declare const tools`, which execute's code calls. */
export const API_DECLARATIONS: string = declarations(API);

/** Each tool by name; `DEFINITIONS[name].input.safeParse(args)` checks a call. */
export const DEFINITIONS = {
  ...API,
  execute: {
    title: "Run TypeScript with the tools",
    description: `Run TypeScript in the user's browser that calls the other duckdata tools as typed async functions: for work of many steps, such as looping over queries, joining results or several charts.

code is the body of an async function: it may await, and the value it returns is the answer. Its types are stripped, not checked. It runs in a Web Worker of its own, with no DOM and no imports, and has in scope:
- tools, declared below: one method per tool, which runs it as a call of it runs and resolves with its answer as data (a call that fails rejects with an Error whose message is the text the tool would answer). Await every call: one still running when the code ends is stopped. At most 1,000 calls; past that a call throws. tools.build_chart's code runs in the sidebar's page, with the DOM and its imports: when execute answers, the element each such call returned is in the sidebar for the user; if execute fails, none is shown. The rows code reads reach you only as it returns or logs them, so return just what you need.
- console: log, info, warn, error and debug are captured, strings as they are and other values as JSON.
The whole call, its tool calls included, has 40 s: past that, or when the call is cancelled, the worker is stopped, an endless loop too.

The answer is what was left out (if anything), the console's entries (about 20,000 characters in all, as JSON, an entry cut at 2,000), the tools called and how often, then the value returned as JSON: by the rules of Cell, bigint, NaN and ±Infinity as run_sql gives them, and a Date as its ISO string, an Error as its name and message, a Map as an object (an array of [key, value] pairs if a key is not a string), a Set as an array; undefined is left out, and a function, a symbol or a cycle fails the call. A value past about 90,000 characters of answer is cut, and the answer says where. A transpile error names its line:column where it can; a thrown error, cut at 2,000 characters, its line.

\`\`\`ts
${API_DECLARATIONS}\`\`\``,
    input: z.strictObject({
      code: Code.describe(
        "TypeScript: the body of an async function, which may await tools.<tool>(args) and returns the answer",
      ),
    }),
    output: z
      .object({
        notes: Notes.describe(
          "What was left out: console entries past their room, calls still running when the code ended, the part of the value returned past its room",
        ),
        complete: z.boolean().describe("false when anything was left out; the notes say what"),
        logs: Logs,
        calls: z
          .array(
            z.object({
              tool: z.enum(API_NAMES),
              made: z.int().positive().describe("How many calls of it answered"),
              failed: Count.describe("How many of those rejected"),
              ms: Count.describe("Their time in all"),
            }),
          )
          .describe("Each tool the code called, in the order first called"),
        result: Cell.optional().describe(
          "The value returned, as JSON (Cell's rules); absent when the code returned undefined",
        ),
      })
      .describe("What the code wrote to the console, the tools it called, and what it returned"),
  },
} as const;

export type ToolName = keyof typeof DEFINITIONS;

export const isToolName = (name: string): name is ToolName => Object.hasOwn(DEFINITIONS, name);

/** An object's JSON Schema as plain JSON, which is what an app tool's listing takes. */
const ObjectSchema = z.looseObject({
  type: z.literal("object"),
  properties: z.record(z.string(), z.json()).optional(),
  required: z.array(z.string()).optional(),
});

/** What onlisttools answers: the seven, never changing while the sidebar is open. */
export const TOOLS = Object.entries(DEFINITIONS).map(
  ([name, { title, description, input, output }]) => ({
    name,
    title,
    description,
    inputSchema: ObjectSchema.parse(jsonSchema(input, "input")),
    outputSchema: ObjectSchema.parse(jsonSchema(output, "output")),
    // Every tool reads the lake or its docs in the user's browser and changes nothing.
    annotations: { readOnlyHint: true },
  }),
);
