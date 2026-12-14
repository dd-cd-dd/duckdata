// show_tables: the tree drawn from a catalog made up here (every shape the drawing has), which
// names pick which schemas, the arguments refused, the answer that will not fit, and the tool run
// on the published lake in Node, checked against what DuckDB itself says of the catalog.

import { expect, test } from "vite-plus/test";
import { z } from "zod";
import { CATALOG_SQL, CatalogRow, countRows, readCatalog } from "../../catalog/catalog";
import { inputSchemaOf } from "../../tool";
import { nextCalls, toolContext } from "../../test/fixtures";
import definition from "./tool";
import { catalogTree, drawTrees, pickSchemas, type Table } from "./tree";
import tool from "./view";

/** A call as the agent makes it, its Next pointers checked. */
const call: typeof tool.call = async (args, context) => {
  const outcome = await tool.call(args, context);
  nextCalls(outcome.text);
  return outcome;
};

const rows: { path: string[]; tables: Table[] }[] = [
  { path: ["data"], tables: [] },
  { path: ["data", "bls"], tables: [] },
  {
    path: ["data", "bls", "ces"],
    tables: [
      { name: "monthly", rows: 810_560n, comment: [] },
      { name: "annual", rows: 1n, comment: ["Yearly figures", "One row per year", "Nests"] },
    ],
  },
  { path: ["data", "fred"], tables: [{ name: "series", rows: 0n, comment: ["FRED"] }] },
  { path: ["main"], tables: [] },
  { path: ["raw"], tables: [] },
  { path: ["raw", "bls"], tables: [{ name: "file", rows: 12n, comment: [] }] },
];
const plain = (name: string): string => name;
const lake = catalogTree(rows, plain);
const pick = (paths: string[]) => pickSchemas(lake, paths).picked;

test("a comment is kept as its lines, blank ones left out, and none is no lines", () => {
  expect(
    CatalogRow.parse({
      path: ["data"],
      tables: [
        { oid: 1n, name: "a", comment: "Yearly figures\r\n\r\nOne row per year\n  \nNests\n" },
        { oid: 2n, name: "b", comment: null },
      ],
    }).tables,
  ).toEqual([
    { oid: 1n, name: "a", comment: ["Yearly figures", "One row per year", "Nests"] },
    { oid: 2n, name: "b", comment: [] },
  ]);
});

test("a part of the catalog is a tree of its own", () => {
  const part = rows.filter((row) => row.path[0] === "data" && row.path.length > 1);
  expect(catalogTree(part, plain, ["data", "bls"])).toEqual(pick(["data.bls"])[0]);
  expect(catalogTree(part, plain, ["data"]).count).toBe(3);
});

test("a tree is drawn as tree draws one, comments as SQL comments under their tables", () => {
  expect(drawTrees(pick(["lake"]), [], plain)).toBe(
    [
      "lake (4 tables)",
      "├── data (3 tables)",
      "│   ├── bls (2 tables)",
      "│   │   └── ces (2 tables)",
      "│   │       ├── annual (1 row) -- Yearly figures",
      "│   │       │   -- One row per year",
      "│   │       │   -- Nests",
      "│   │       └── monthly (810,560 rows)",
      "│   └── fred (1 table)",
      "│       └── series (0 rows) -- FRED",
      "├── main (0 tables)",
      "└── raw (1 table)",
      "    └── bls (1 table)",
      "        └── file (12 rows)",
    ].join("\n"),
  );
});

test("schemas are picked by lake path: lake. and quotes optional, any case, globs", () => {
  const names = (wanted: string[]): string[] => pick(wanted).map((schema) => schema.path.join("."));
  expect(names(["data"])).toEqual(["data"]);
  expect(names(["lake.data.bls", "RAW.Bls", '"raw"'])).toEqual(["data.bls", "raw"]);
  expect(names(['"lake"."data"."fred"'])).toEqual(["data.fred"]);
  expect(names(["lake"])).toEqual([""]);
  expect(names(["data.*"])).toEqual(["data.bls", "data.fred"]);
  expect(names(["**.bls"])).toEqual(["data.bls", "raw.bls"]);
  // A quoted name is taken as written, dot and all.
  expect(names(['"data.bls"'])).toEqual([]);
  // One named twice, or under another named too, is drawn once, inside the other.
  expect(names(["data.bls.ces", "data", "data", "raw"])).toEqual(["data", "raw"]);
  expect(pickSchemas(lake, ["data", "nope", "data.bls.ces.annual"]).unpicked).toEqual([
    "nope",
    "data.bls.ces.annual",
  ]);
  expect(drawTrees(pick(["data.fred", "main"]), ["nope names no schema."], plain)).toBe(
    "nope names no schema.\n\nlake.data.fred (1 table)\n└── series (0 rows) -- FRED\n\nlake.main (0 tables)",
  );
});

test("a misspelt key or a malformed path is refused, and the JSON Schema says what is taken", () => {
  const { input } = definition;
  expect(input.parse({})).toEqual({ schemas: ["data"] });
  expect(input.parse({ schemas: ['"data"."bls"', "lake", "lake"] }).schemas).toHaveLength(2);
  expect(input.parse({ schemas: [" data "] }).schemas).toEqual(["data"]);
  for (const bad of [{ schema: "raw" }, { schema: ["raw"] }, { schemas: [] }, { schemas: "raw" }]) {
    expect(input.safeParse(bad).success).toBe(false);
  }
  for (const path of ["", ".", "data.", "data..bls", ".data", "data bls", '"data']) {
    const result = input.safeParse({ schemas: [path] });
    expect(result.error?.issues[0]?.message).toBe(
      "a lake path is dot-separated names, such as data.bls.ces or lake.data.bls.ces.annual",
    );
  }
  expect(inputSchemaOf(input)).toMatchObject({
    additionalProperties: false,
    properties: { schemas: { default: ["data"] } },
  });
});

test("a tree longer than an answer carries is answered with as many levels of schemas as fit", () => {
  const trees = pick(["lake"]);
  const full = drawTrees(trees, [], plain);
  expect(drawTrees(trees, [], plain, full.length)).toBe(full);
  const over = `The tree is ${full.length.toLocaleString("en-US")} characters, longer than one answer (100,000 characters)`;
  const answer = (depth: string, schemas: string[]): string =>
    `${over}, so here are its schemas alone, ${depth} down, each with how many tables it ` +
    `holds.\nNext: show_tables {"schemas":["lake.data"]}\n\n${schemas.join("\n")}`;
  // Every level of schemas fits.
  const all = [
    "lake (4 tables)",
    "├── data (3 tables)",
    "│   ├── bls (2 tables)",
    "│   │   └── ces (2 tables)",
    "│   └── fred (1 table)",
    "├── main (0 tables)",
    "└── raw (1 table)",
    "    └── bls (1 table)",
  ];
  expect(drawTrees(trees, [], plain, full.length - 1)).toBe(answer("3 levels", all));
  // Only the first level fits.
  const first = [
    "lake (4 tables)",
    "├── data (3 tables)",
    "├── main (0 tables)",
    "└── raw (1 table)",
  ];
  const limit = answer("1 level", first).length;
  expect(drawTrees(trees, [], plain, limit)).toBe(answer("1 level", first));
  // Not even that: the catalog query, for run_sql to page through.
  expect(drawTrees(trees, [], plain, limit - 1)).toBe(
    `${over}, and not even its schemas fit.\nNext: run_sql ${JSON.stringify({ sql: CATALOG_SQL })}`,
  );
});

test("a schema with more children than an answer carries is answered with the catalog query", () => {
  const wide = catalogTree(
    [
      { path: ["data"], tables: [] },
      ...Array.from({ length: 5000 }, (_, i) => ({
        path: ["data", `source_${String(i)}`],
        tables: [{ name: "t", rows: 1n, comment: [] }],
      })),
    ],
    plain,
  );
  const answer = drawTrees(pickSchemas(wide, ["data"]).picked, [], plain);
  expect(answer.length).toBeLessThanOrEqual(100_000);
  expect(answer).toContain("not even its schemas fit");
  expect(answer.endsWith(JSON.stringify({ sql: CATALOG_SQL }))).toBe(true);
});

test("on the published lake: data by default, exact counts, nesting as the catalog has it", async () => {
  const context = await toolContext();
  const one = async <T>(text: string, row: z.ZodType<T>): Promise<T> => {
    const found = await context.lake.rows(text, row);
    expect(found).toHaveLength(1);
    const [first] = found;
    if (first === undefined) throw new Error(`no row from ${text}`);
    return first;
  };

  // countRows quotes the names it counts, and counts each table.
  const catalog = await readCatalog(context.lake, {});
  const annual = catalog.tables.find(({ names }) => names.join(".") === "data.bls.ces.annual");
  if (annual === undefined) throw new Error("no lake.data.bls.ces.annual");
  const { n } = await one(
    "select count(*) n from lake.data.bls.ces.annual",
    z.object({ n: z.bigint() }),
  );
  expect(await countRows(context.lake, [annual], {})).toEqual(new Map([[annual.oid, n]]));

  const whole = await call({ schemas: ["lake"] }, context);
  const { tables, views } = await one(
    "select (select count(*) from duckdb_tables() where database_name = 'lake') tables, " +
      "(select count(*) from duckdb_views() where database_name = 'lake' and not internal) views",
    z.object({ tables: z.bigint(), views: z.bigint() }),
  );
  expect(whole.text).toMatch(new RegExp(`^lake \\(${String(tables)} tables\\)\n├── data \\(`));
  // The tree lists tables only: if the lake ever publishes a view, it must learn to list it.
  expect(views).toBe(0n);

  const data = await call({}, context);
  const [, size] = /^lake\.data \((\d+) tables\)\n/.exec(data.text) ?? [];
  expect(whole.text).toContain(`\n├── data (${String(size)} tables)\n`);
  expect(data.text).not.toContain("lake.raw");
  // A table's line has its own count(*) and its comment's first line.
  for (const [source, name] of [
    ["ces", "annual"],
    ["qcew", "county_quarterly"],
  ] as const) {
    const { rows, comment } = await one(
      `select (select count(*) from lake.data.bls.${source}.${name}) "rows", comment ` +
        `from duckdb_tables() where database_name = 'lake' and schema_name = '${source}' ` +
        `and table_name = '${name}'`,
      z.object({ rows: z.bigint(), comment: z.string() }),
    );
    const about = comment.split("\n")[0] ?? "";
    expect(data.text).toContain(`── ${name} (${rows.toLocaleString("en-US")} rows) -- ${about}\n`);
  }

  const two = await call({ schemas: ["raw.fred", "data.bls.ces"] }, context);
  expect(two.text).toMatch(/^lake\.raw\.fred \(\d+ tables\)\n[^]*\n\nlake\.data\.bls\.ces \(/);
  // A path that picks nothing is a note first, and fails the call only when nothing was picked.
  const some = await call({ schemas: ["data.bls.nope", "data.bls.ces"] }, context);
  expect(some.kind).toBe("answered");
  expect(some.text).toMatch(
    /^data\.bls\.nope names no schema\. Under lake\.data\.bls are [\w, ]*\bces\b.*\n\nlake\.data\.bls\.ces \(/,
  );
  const nope = await call(
    { schemas: ["data.bls.ces.annual", "data.bls.ces.annual.year", "x.parquet"] },
    context,
  );
  expect(nope).toMatchObject({
    kind: "failed",
    text:
      'data.bls.ces.annual is a table, not a schema.\nNext: show_columns {"tables":["lake.data.bls.ces.annual"]}\n' +
      'data.bls.ces.annual.year names no schema: lake.data.bls.ces.annual is a table.\nNext: show_columns {"tables":["lake.data.bls.ces.annual"],"columns":["year"]}\n' +
      'x.parquet is a saved file, not a lake schema.\nNext: run_sql {"sql":"describe from \'x.parquet\'"}',
  });
}, 60_000);
