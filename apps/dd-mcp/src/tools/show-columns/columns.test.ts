// show_columns against the published lake (the Node fixtures), its type trees against the type
// names the same DuckDB writes, and its answer's paging against made-up listings past the limit.

import { render } from "svelte/server";
import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { nextCalls, toolContext } from "../../test/fixtures";
import { inputSchemaOf } from "../../tool";
import { ANSWER_CHARS } from "../../answer";
import { type Listing, listingText, type Table, typeTree } from "./columns";
import definition from "./tool";
import tool from "./view";
import View from "./View.svelte";

const context = await toolContext();
const call = async (args: unknown): Promise<string> => {
  const outcome = await tool.call(args, context);
  expect(outcome.kind).toBe("answered");
  nextCalls(outcome.text);
  return outcome.text;
};

describe("on the lake", () => {
  const tables = (text: string): string[] =>
    text.split("\n").flatMap((line) => /^(lake\.\S+) \([\d,]+ rows?, /.exec(line)?.[1] ?? []);

  test("a table: its count, comment, and every column with type, NOT NULL and comment", async () => {
    const text = await call({ tables: ["lake.data.bls.ces.annual"] });
    const [header, ...lines] = text.split("\n");
    expect(header).toMatch(/^lake\.data\.bls\.ces\.annual \(\d{2},\d{3} rows, 40 columns\)$/);
    expect(lines[0]).toMatch(/^ {2}-- Quote BLS's official yearly jobs/);
    expect(lines).toContain(
      "  year SMALLINT NOT NULL -- Key with industry_code; a year has no row until the January release",
    );
    expect(lines.filter((line) => /^ {2}[a-z]/.test(line))).toHaveLength(40);
    expect(text).toMatch(/^ {2}dd_as_at_date TIMESTAMP WITH TIME ZONE NOT NULL -- /m);
    expect(text).toMatch(/^ {2}supersector_industry_code VARCHAR -- Roll-up key/m);
  });

  test("its count is the table's count(*)", async () => {
    const text = await call({ tables: ["data.bls.ces.annual"] });
    const [counted] = await context.lake.rows(
      "select count(*) n from lake.data.bls.ces.annual",
      z.object({ n: z.bigint() }),
    );
    expect(counted).toBeDefined();
    expect(text).toContain(`annual (${counted?.n.toLocaleString("en-US") ?? "?"} rows`);
  });

  test("a schema selects every table under it; globs, quotes and lake. are read as SQL would", async () => {
    const ces = tables(await call({ tables: ["data.bls.ces"] }));
    expect(ces).toEqual([
      "lake.data.bls.ces.annual",
      "lake.data.bls.ces.collection_rates",
      "lake.data.bls.ces.diffusion",
      "lake.data.bls.ces.monthly",
    ]);
    for (const entry of [
      "lake.data.bls.ces",
      "DATA.BLS.CES",
      "data.bls.ce?",
      'lake."data".bls."CES"',
    ]) {
      expect(tables(await call({ tables: [entry] }))).toEqual(ces);
    }
    const annual = tables(await call({ tables: ["data.**.*annual"] }));
    expect(annual).toContain("lake.data.bls.ces.annual");
    expect(annual).toContain("lake.data.bls.qcew.county_annual");
    expect(annual.every((path) => /^lake\.data\..*annual$/.test(path))).toBe(true);
    expect(tables(await call({ tables: ["data.bls.*.annual"] }))).toContain(ces[0]);
    // * stays within one name: *.annual selects only a top-level table called annual, of which
    // there is none.
    expect(await tool.call({ tables: ["*.annual"] }, context)).toMatchObject({
      kind: "failed",
      text: "*.annual names no table. Under lake.* are bls, fanniemae, ffiec, fred.",
    });
    const all = tables(await call({ tables: ["lake"] }));
    for (const entry of ["lake.*", "**", "lake.**"]) {
      expect(tables(await call({ tables: [entry] }))).toEqual(all);
    }
  });

  test("columns globs keep matching columns and the tables that have one", async () => {
    const text = await call({ tables: ["data.bls"], columns: ["*_FIPS", "year"] });
    expect(text.split("\n")[0]).toMatch(
      /^Columns matching \*_FIPS, year: in \d+ of \d+ tables selected\.$/,
    );
    const columns = text.split("\n").filter((line) => /^ {2}[a-z]/.test(line));
    expect(columns.length).toBeGreaterThan(0);
    expect(columns.every((line) => /^ {2}(\w+_fips|year) /.test(line))).toBe(true);
    expect(text).toMatch(
      /^lake\.data\.bls\.qcew\.county_quarterly \([\d,]+ rows, \d of \d+ columns\)$/m,
    );
    expect(await call({ tables: ["data.bls.ces"], columns: ["nope*"] })).toMatch(
      /^No column of the 4 tables selected matches nope\*\.$/,
    );
  });

  test("an entry that selects nothing is answered once, with what is there instead", async () => {
    const text = await call({
      tables: [
        "data.bls.cess",
        "data.bls.cess",
        'data."BLS".c*.x',
        "data.bls.ces.annual.year",
        "nope",
        "result-ab12.parquet",
        "data.bls.ces.annual",
      ],
    });
    expect(text.split("\n").slice(0, 8)).toEqual([
      "data.bls.cess names no table. Under lake.data.bls are ces, oews, qcew, sae.",
      'data."BLS".c*.x names no table. Under lake.data."BLS".c* are annual, collection_rates, diffusion, monthly.',
      "data.bls.ces.annual.year names no table: lake.data.bls.ces.annual is a table.",
      'Next: show_columns {"tables":["lake.data.bls.ces.annual"],"columns":["year"]}',
      "nope names no table. Under the lake are data, main, raw.",
      "result-ab12.parquet is a saved file, not a lake table.",
      `Next: run_sql {"sql":"describe from 'result-ab12.parquet'"}`,
      "",
    ]);
    expect(tables(text)).toEqual(["lake.data.bls.ces.annual"]);
  });

  test("the whole lake fits by leaving out comments from the end, and says from where", async () => {
    const text = await call({ tables: ["lake"] });
    expect(text.length).toBeLessThanOrEqual(ANSWER_CHARS);
    const [counted] = await context.lake.rows(
      "select count(*) n from duckdb_tables() where database_name = 'lake'",
      z.object({ n: z.bigint() }),
    );
    const shown = tables(text);
    expect(shown).toHaveLength(Number(counted?.n));
    const note = /; the next (\d+), (\S+) to (\S+), are brief: no column comments/.exec(text);
    expect(note).not.toBeNull();
    expect(note?.[3]).toBe(shown.at(-1));
    expect(shown.indexOf(note?.[2] ?? "")).toBe(shown.length - Number(note?.[1]));
    expect(text).not.toContain("did not fit");
    // The Next names every brief table, and that call is answered in turn.
    const [brief] = nextCalls(text);
    expect(brief?.args["tables"]).toEqual(shown.slice(shown.length - Number(note?.[1])));
    expect(tables(await call(brief?.args ?? {}))).toEqual(brief?.args["tables"]);
  });

  test("the agent's JSON Schema shows the columns default, and repeats count once", () => {
    const schema = inputSchemaOf(definition.input);
    expect(schema.properties?.["columns"]).toMatchObject({ default: ["*"] });
    expect(definition.input.parse({ tables: ["a", "a", "b"], columns: ["x", "x"] })).toEqual({
      tables: ["a", "b"],
      columns: ["x"],
    });
  });

  test("an argument the schema refuses is answered, not run", async () => {
    const outcome = await tool.call({ tables: ["data..bls"] }, context);
    expect(outcome).toMatchObject({ kind: "refused" });
    expect((await tool.call({ tables: ["data"], schemas: ["raw"] }, context)).kind).toBe("refused");
  });
});

describe("names SQL must quote", () => {
  test("are quoted in the answer, and selected when passed back as written", async () => {
    const odd = await toolContext({ lake: false });
    await odd.lake.rows(
      `attach ':memory:' as lake;
       create schema lake."odd.schema";
       create table lake."odd.schema"."select" ("a b" INTEGER, "Year" INTEGER, "inner" INTEGER,
         "x""y" INTEGER, between INTEGER);
       select 1 x`,
      z.object({ x: z.number() }),
    );
    const text = (args: unknown) =>
      tool.call(args, odd).then((outcome) => outcome.text.split("\n"));
    expect(await text({ tables: ['"odd.schema"'] })).toEqual([
      'lake."odd.schema"."select" (0 rows, 5 columns)',
      '  "a b" INTEGER',
      "  Year INTEGER",
      '  "inner" INTEGER',
      '  "x""y" INTEGER',
      "  between INTEGER",
    ]);
    expect(
      await text({ tables: ['lake."odd.schema"."select"'], columns: ['"a b"', '"x""y"', "Y?AR"] }),
    ).toEqual([
      'Columns matching "a b", "x""y", Y?AR: in 1 of 1 table selected.',
      "",
      'lake."odd.schema"."select" (0 rows, 3 of 5 columns)',
      '  "a b" INTEGER',
      "  Year INTEGER",
      '  "x""y" INTEGER',
    ]);
    // Quoted, * is itself.
    expect(await text({ tables: ['"odd.*"'] })).toEqual([
      '"odd.*" names no table. Under the lake are "odd.schema", main.',
    ]);
  });
});

describe("type trees", () => {
  test("read every nested type the same DuckDB writes", async () => {
    const lake = (await toolContext({ lake: false })).lake;
    await lake.rows(
      `create type mood as enum ('sad', 'ok, fine', 'it''s');
       create table t (a STRUCT(x INTEGER, "Y z" VARCHAR[], "select" DOUBLE,
           "inner" STRUCT(p DATE, q MAP(VARCHAR, STRUCT(r INTEGER)))),
         b MAP(VARCHAR, INTEGER), c UNION(n INTEGER, s VARCHAR), d DECIMAL(18,2)[3], e mood,
         f STRUCT(a INTEGER)[][], g TIMESTAMP WITH TIME ZONE[], h ENUM('a,b', 'c)'));
       select 1 x`,
      z.object({ x: z.number() }),
    );
    const types = await lake.rows(
      "select data_type type from duckdb_columns() where table_name = 't' order by column_index",
      z.object({ type: z.string() }),
    );
    expect(types.map(({ type }) => typeTree(type))).toEqual([
      {
        head: "STRUCT",
        fields: [
          { name: "x", head: "INTEGER", fields: [] },
          { name: '"Y z"', head: "VARCHAR[]", fields: [] },
          { name: '"select"', head: "DOUBLE", fields: [] },
          {
            name: '"inner"',
            head: "STRUCT",
            fields: [
              { name: "p", head: "DATE", fields: [] },
              {
                name: "q",
                head: "MAP(VARCHAR, STRUCT)",
                fields: [
                  { name: "key", head: "VARCHAR", fields: [] },
                  {
                    name: "value",
                    head: "STRUCT",
                    fields: [{ name: "r", head: "INTEGER", fields: [] }],
                  },
                ],
              },
            ],
          },
        ],
      },
      { head: "MAP(VARCHAR, INTEGER)", fields: [] },
      {
        head: "UNION",
        fields: [
          { name: "n", head: "INTEGER", fields: [] },
          { name: "s", head: "VARCHAR", fields: [] },
        ],
      },
      { head: "DECIMAL(18,2)[3]", fields: [] },
      { head: "ENUM('sad', 'ok, fine', 'it''s')", fields: [] },
      { head: "STRUCT[][]", fields: [{ name: "a", head: "INTEGER", fields: [] }] },
      { head: "TIMESTAMP WITH TIME ZONE[]", fields: [] },
      { head: "ENUM('a,b', 'c)')", fields: [] },
    ]);
  });

  test("a type it cannot read is its name, untaken apart", () => {
    expect(typeTree("STRUCT(a INTEGER")).toEqual({ head: "STRUCT(a INTEGER", fields: [] });
    expect(typeTree("")).toEqual({ head: "", fields: [] });
  });
});

describe("the answer's text", () => {
  const table = (path: string, columns: number, comment = "x".repeat(70)): Table => ({
    path,
    rows: 1234567n,
    comment: ["A title", "A usage line"],
    width: columns,
    columns: Array.from({ length: columns }, (_, i) => ({
      name: `column_${String(i)}`,
      type: typeTree(i === 0 ? "STRUCT(a INTEGER, b STRUCT(c DATE))[]" : "BIGINT"),
      notNull: i % 2 === 0,
      comment: [comment],
    })),
  });
  const listing = (tables: Table[]): Listing => ({
    tables,
    unmatched: [],
    selected: tables.length,
  });
  const many = (count: number, columns: number): Table[] =>
    Array.from({ length: count }, (_, i) =>
      table(`lake.data.t${String(i).padStart(3, "0")}`, columns),
    );

  test("lays out a table, its comment, its columns and their fields", () => {
    const { text, fit } = listingText(listing([table("lake.data.t", 2)]), ["*"]);
    expect(fit).toEqual({ full: 1, listed: 1, cut: 0 });
    expect(text).toBe(
      [
        "lake.data.t (1,234,567 rows, 2 columns)",
        "  -- A title",
        "  -- A usage line",
        `  column_0 STRUCT[] NOT NULL -- ${"x".repeat(70)}`,
        "    a INTEGER",
        "    b STRUCT",
        "      c DATE",
        `  column_1 BIGINT -- ${"x".repeat(70)}`,
      ].join("\n"),
    );
  });

  test("past the limit, the tables from the end go in brief, and the answer says which", () => {
    const tables = many(40, 30);
    const { text, fit } = listingText(listing(tables), ["*"]);
    expect(text.length).toBeLessThanOrEqual(ANSWER_CHARS);
    expect(fit.listed).toBe(40);
    expect(fit.full).toBeGreaterThan(0);
    expect(fit.full).toBeLessThan(40);
    const [first, last] = [tables[fit.full]?.path ?? "", tables[39]?.path ?? ""];
    expect(text.split("\n").slice(0, 2)).toEqual([
      `${String(fit.full)} of 40 tables fit whole in one answer (100,000 characters); the next ${String(40 - fit.full)}, ${first} to ${last}, are brief: no column comments, and the table comment's first line only.`,
      `Next: show_columns ${JSON.stringify({ tables: tables.slice(fit.full).map(({ path }) => path) })}`,
    ]);
    const brief = text.slice(text.indexOf(`\n${first} (`) + 1);
    expect(brief).toMatch(
      /^lake\.data\.t\d+ \(1,234,567 rows, 30 columns\)\n {2}-- A title\n {2}column_0 STRUCT\[\] NOT NULL\n {4}a INTEGER\n/,
    );
    expect(brief).not.toContain("x".repeat(70));
    // A table's comments here add 2,238 characters (30 of 74, and a line of 18), so one more would not have fitted.
    expect(text.length).toBeGreaterThan(ANSWER_CHARS - 2238);
    expect(text.slice(0, text.indexOf(`\n${first} (`)).split("x".repeat(70)).length - 1).toBe(
      fit.full * 30,
    );
  });

  test("past the limit even brief, whole tables go in and the rest are named", () => {
    const tables = many(400, 30);
    const { text, fit } = listingText(listing(tables), ["*"]);
    expect(text.length).toBeLessThanOrEqual(ANSWER_CHARS);
    expect(fit.full).toBe(0);
    expect(fit.listed).toBeGreaterThan(0);
    expect(fit.listed).toBeLessThan(400);
    const names = tables.slice(fit.listed).map(({ path }) => path);
    expect(text).toContain(
      `${String(400 - fit.listed)} more tables did not fit.\nNext: show_columns ${JSON.stringify({ tables: names })}`,
    );
    // A brief table here is about 900 characters, so one more would not have fitted.
    expect(text.length).toBeGreaterThan(ANSWER_CHARS - 900);
  });

  test("a first table over the limit alone goes in up to a column, and the rest are named", () => {
    const tables = [table("lake.data.wide", 5000), table("lake.data.next", 3)];
    const { text, fit } = listingText(listing(tables), ["*"]);
    expect(fit.listed).toBe(0);
    expect(text.length).toBeLessThanOrEqual(ANSWER_CHARS);
    const cut =
      /^([\d,]+) more columns of lake\.data\.wide did not fit\.\nNext: show_columns \{"tables":\["lake\.data\.wide"\],"columns":\["column_(\d+)",/m.exec(
        text,
      );
    const shown = text.split("\n").filter((line) => /^ {2}column_/.test(line)).length;
    expect(fit.cut).toBe(shown);
    expect(Number(cut?.[2])).toBe(shown);
    expect(cut?.[1]).toBe((5000 - shown).toLocaleString("en-US"));
    expect(text).toMatch(
      /^1 more table did not fit\.\nNext: show_columns \{"tables":\["lake\.data\.next"\]\}$/m,
    );
    // The next column's line, less its name in the note, would not have fitted.
    const next = `  column_${String(shown)} BIGINT${shown % 2 === 0 ? " NOT NULL" : ""}\n`;
    expect(text.length + next.length - `"column_${String(shown)}",`.length).toBeGreaterThan(
      ANSWER_CHARS,
    );
  });
});

describe("the view", () => {
  test("draws every table, an entry repeated once, and what the agent's answer left out", () => {
    const tables = Array.from({ length: 40 }, (_, i) => ({
      path: `lake.data.t${String(i)}`,
      rows: i === 0 ? 1n : 2n,
      comment: ["A title"],
      width: i === 0 ? 1 : 2,
      columns: [{ name: "only", type: typeTree("STRUCT(a INTEGER)"), notNull: true, comment: [] }],
    }));
    const shown = {
      listing: { tables, unmatched: ["a selects no table", "a selects no table"], selected: 40 },
      fit: { full: 10, listed: 30, cut: 0 },
    };
    const { body } = render(View, { props: { shown } });
    expect(body.split("a selects no table")).toHaveLength(3);
    expect(body.split("<details")).toHaveLength(41);
    expect(body).toContain("1 row · 1 column");
    expect(body).toContain("2 rows · 1 of 2 columns");
    expect(body).toMatch(
      /Claude was given the first 30 of these 40 tables, 10 of them with their comments\./,
    );
  });
});
