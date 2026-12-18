// show_tables on a made-up catalog, answered as lake.ts reads the real one: the tree's text and
// data, the picking of paths, the notes for paths that pick nothing, and the answer too long for
// one reply.
// `pnpm loop --call show_tables=…` runs it against the published lake.

import { expect, test } from "vite-plus/test";
import type { Cell } from "./protocol";
import showTables from "./tools/show_tables";

/** A context whose engine answers lake.ts's two queries from `tables` (names, comment). */
const lake = (tables: readonly (readonly [string, string | null])[]) => ({
  signal: new AbortController().signal,
  call: () => Promise.reject(new Error("show_tables calls no tool")),
  query: (sql: string) => {
    const counts = [...sql.matchAll(/count\(\*\)/g)].map((_, i) => BigInt(i + 1));
    const rows: Cell[][] = sql.includes("with recursive")
      ? tables.map(([path, comment]) => [path.split("."), comment, [], ["select"]])
      : [[counts]];
    return Promise.resolve({ columns: [], rows, truncated: false });
  },
});

const answer = async (args: unknown, context = lake(LAKE)) => {
  const outcome = await showTables.call(args, context).catch((error: unknown) => ({
    text: error instanceof Error ? error.message : String(error),
    isError: true,
  }));
  return outcome.isError ? `error: ${outcome.text}` : outcome.text;
};

const LAKE = [
  ["data.bls.ces.annual", "Yearly figures\n\nOne row per year"],
  ["data.bls.ces.monthly", null],
  ["data.fred.series", "FRED"],
  ["raw.bls.file", null],
  ["raw.select.odd", null],
] as const;

test("data by default, drawn as tree draws it, comments as SQL comments", async () => {
  expect(await answer({})).toBe(
    [
      "lake.data (3 tables)",
      "├── bls (2 tables)",
      "│   └── ces (2 tables)",
      "│       ├── annual (1 row) -- Yearly figures",
      "│       │   -- One row per year",
      "│       └── monthly (2 rows)",
      "└── fred (1 table)",
      "    └── series (3 rows) -- FRED",
    ].join("\n"),
  );
});

test("paths pick schemas by glob, any case, once; misses say what is there", async () => {
  const text = await answer({ schemas: ["RAW.*", "raw.bls", "data.nope", "data.fred.series"] });
  expect(text).toBe(
    [
      "data.nope names no schema. Under lake.data are bls, fred.",
      'data.fred.series names no schema: lake.data.fred.series is a table.\nNext: show_columns {"tables":["lake.data.fred.series"]}',
      'lake.raw.bls (1 table)\n└── file (1 row)\n\nlake.raw."select" (1 table)\n└── odd (2 rows)',
    ].join("\n\n"),
  );
  expect(await answer({ schemas: ["lake", "data"] })).toMatch(/^lake \(5 tables\)\n├── data /);
  expect(await answer({ schemas: ["nope"] })).toBe(
    "error: nope names no schema. Under the lake are data, raw.",
  );
});

test("a tree longer than one answer is its schemas alone, with the next call", async () => {
  const wide = Array.from(
    { length: 3000 },
    (_, i) => [`data.s${String(i % 3)}.t${String(i)}`, "x".repeat(40)] as const,
  );
  expect(await answer({}, lake(wide))).toMatch(
    /^Its tables would take [\d,]+ characters, more than one answer holds, so here are the schemas alone, each with how many tables it holds\.\nNext: show_tables \{"schemas":\["lake\.data\.s0"\]\}\n\nlake\.data \(3,000 tables\)\n├── s0 \(1,000 tables\)\n├── s1 \(1,000 tables\)\n└── s2 \(1,000 tables\)$/,
  );
});

test("the answer is the trees as data, which the text is printed from", async () => {
  const outcome = await showTables.call({ schemas: ["data.fred"] }, lake(LAKE));
  if (outcome.isError) throw new Error(outcome.text);
  expect(outcome.output).toEqual({
    notes: [],
    complete: true,
    trees: [
      {
        name: "fred",
        path: "lake.data.fred",
        table_count: 1,
        schemas: [],
        tables: [{ name: "series", path: "lake.data.fred.series", rows: 1, comment: ["FRED"] }],
      },
    ],
  });
  expect(outcome.text).toBe("lake.data.fred (1 table)\n└── series (1 row) -- FRED");
  const wide = Array.from(
    { length: 3000 },
    (_, i) => [`data.s${String(i % 3)}.t${String(i)}`, null] as const,
  );
  // Its text would fit, but not its JSON, which has each table's path besides.
  const cut = await showTables.call({}, lake(wide));
  if (cut.isError) throw new Error(cut.text);
  expect(cut.output).toMatchObject({ complete: false });
  expect(JSON.stringify(cut.output).length).toBeLessThan(180_000);
});
