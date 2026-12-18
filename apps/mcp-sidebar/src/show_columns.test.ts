// show_columns on a made-up catalog, answered as lake.ts reads the real one: a table's text,
// paths and column globs, the notes for what picks nothing, and an answer too long for one reply.
// `pnpm loop --call show_columns=…` runs it against the published lake.

import { expect, test } from "vite-plus/test";
import type { Cell } from "./protocol";
import showColumns from "./tools/show_columns";

type Column = readonly [name: string, type: string, nullable: boolean, comment: string | null];

/** A context whose engine answers lake.ts's two queries from `tables` (path, comment, columns). */
const lake = (tables: readonly (readonly [string, string | null, readonly Column[]])[]) => ({
  signal: new AbortController().signal,
  call: () => Promise.reject(new Error("show_columns calls no tool")),
  query: (sql: string) => {
    const counts = [...sql.matchAll(/count\(\*\)/g)].map((_, i) => BigInt(i + 1));
    const rows: Cell[][] = sql.includes("with recursive")
      ? tables.map(([path, comment, columns]) => [
          path.split("."),
          comment,
          columns.map(([name, type, nullable, note]) => ({ name, type, nullable, comment: note })),
          ["select"],
        ])
      : [[counts]];
    return Promise.resolve({ columns: [], rows, truncated: false });
  },
});

const LAKE = [
  [
    "data.bls.ces.annual",
    "Yearly figures\n\nOne row per year",
    [
      ["year", "SMALLINT", false, "Key\nwith industry"],
      ["state_fips", "VARCHAR", true, null],
    ],
  ],
  ["data.bls.ces.monthly", null, [["select", "INTEGER", true, null]]],
  ["raw.bls.file", null, [["Odd Name", "VARCHAR[]", true, null]]],
] as const;

const answer = async (args: unknown, context = lake(LAKE)) => {
  const outcome = await showColumns.call(args, context).catch((error: unknown) => ({
    text: error instanceof Error ? error.message : String(error),
    isError: true,
  }));
  return outcome.isError ? `error: ${outcome.text}` : outcome.text;
};

test("a schema's tables, each a header, its comment and a line per column, quoted as SQL", async () => {
  expect(await answer({ tables: ["data.bls.ces"] })).toBe(
    [
      "lake.data.bls.ces.annual (1 row, 2 columns)",
      "  -- Yearly figures",
      "  -- One row per year",
      "  year SMALLINT NOT NULL -- Key",
      "      -- with industry",
      "  state_fips VARCHAR",
      "",
      'lake.data.bls.ces.monthly (2 rows, 1 column)\n  "select" INTEGER',
    ].join("\n"),
  );
  expect(await answer({ tables: ["lake.raw.*.file"] })).toBe(
    'lake.raw.bls.file (1 row, 1 column)\n  "Odd Name" VARCHAR[]',
  );
});

test("column globs keep the tables with a match, and say so", async () => {
  expect(await answer({ tables: ["lake"], columns: ["*FIPS", '"Odd Name"'] })).toBe(
    [
      'Columns matching *FIPS, "Odd Name": in 2 of 3 tables selected.',
      "",
      "lake.data.bls.ces.annual (1 row, 1 of 2 columns)\n  -- Yearly figures\n  -- One row per year\n  state_fips VARCHAR",
      "",
      'lake.raw.bls.file (2 rows, 1 column)\n  "Odd Name" VARCHAR[]',
    ].join("\n"),
  );
  expect(await answer({ tables: ["data"], columns: ["zzz"] })).toBe(
    "No column of the 2 tables selected matches zzz.",
  );
});

test("a path that names nothing says what is there; none at all is an error", async () => {
  expect(await answer({ tables: ["data.bls.ce", "data.bls.ces.annual.year", "raw"] })).toMatch(
    /^data\.bls\.ce names no table\. Under lake\.data\.bls are ces\.\n\ndata\.bls\.ces\.annual\.year names no table: lake\.data\.bls\.ces\.annual is a table\.\nNext: show_columns \{"tables":\["lake\.data\.bls\.ces\.annual"\],"columns":\["year"\]\}\n\nlake\.raw\.bls\.file/,
  );
  expect(await answer({ tables: ["nope"] })).toBe(
    "error: nope names no table. Under the lake are data, raw.",
  );
});

test("an answer too long for one reply gives whole tables, then the call for the rest", async () => {
  const wide = (i: number) =>
    [`data.wide.t${String(i)}`, null, [["c", "VARCHAR", true, "x".repeat(40_000)]]] as const;
  const text = await answer({ tables: ["data.wide"] }, lake([wide(1), wide(2), wide(3)]));
  expect(text.length).toBeLessThan(100_000);
  expect(text.split("\n\n")[0]).toBe(
    '1 more table did not fit in one answer.\nNext: show_columns {"tables":["lake.data.wide.t3"]}',
  );
  const one = await answer(
    { tables: ["data.wide"] },
    lake([
      [
        "data.wide.t",
        null,
        Array.from(
          { length: 3 },
          (_, i) => [`c${String(i)}`, "VARCHAR", true, "x".repeat(40_000)] as const,
        ),
      ],
    ]),
  );
  expect(one.split("\n\n")[0]).toBe(
    '1 more column of lake.data.wide.t did not fit in one answer.\nNext: show_columns {"tables":["lake.data.wide.t"],"columns":["c2"]}',
  );
});

test("the answer is the tables as data, and says when some did not fit", async () => {
  const outcome = await showColumns.call({ tables: ["raw"] }, lake(LAKE));
  if (outcome.isError) throw new Error(outcome.text);
  expect(outcome.output).toEqual({
    notes: [],
    complete: true,
    tables: [
      {
        path: "lake.raw.bls.file",
        rows: 1,
        comment: [],
        column_count: 1,
        columns: [{ name: '"Odd Name"', type: "VARCHAR[]", not_null: false, comment: [] }],
      },
    ],
  });
  const wide = (i: number) =>
    [`data.wide.t${String(i)}`, null, [["c", "VARCHAR", true, "x".repeat(40_000)]]] as const;
  const cut = await showColumns.call({ tables: ["data.wide"] }, lake([wide(1), wide(2), wide(3)]));
  if (cut.isError) throw new Error(cut.text);
  expect(cut.output).toMatchObject({ complete: false, tables: [{}, {}] });
});
