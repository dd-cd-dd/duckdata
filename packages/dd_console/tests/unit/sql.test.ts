import { describe, expect, it } from "vitest";
import type { CatalogNode } from "../../src/shared/protocol";
import {
  attachSql,
  buildCatalog,
  classifySql,
  type ColumnRow,
  explainedStatement,
  firstCodeLine,
  qualifiedName,
  quoteIdent,
  splitStatements,
  sqlString,
} from "../../src/shared/sql";

describe("firstCodeLine", () => {
  it.each([
    ["select 1", "select 1"],
    ["-- top series\nselect * from t limit 10", "select * from t limit 10"],
    ["\n\n  -- a\n-- b\n  select 1\nfrom t", "select 1"],
    ["/* a /* nested */ b */ select 2", "select 2"],
    ["/* a */\n-- b\ncreate temp table t as select 1", "create temp table t as select 1"],
    ["select 1 -- trailing comment kept", "select 1 -- trailing comment kept"],
    ["-- only a comment", ""],
  ])("of %j is %j", (statement, expected) => {
    expect(firstCodeLine(statement)).toBe(expected);
  });
});

describe("explainedStatement", () => {
  it.each([
    ["explain select 1", "select 1"],
    ["EXPLAIN ANALYZE select 1", "select 1"],
    ["-- why slow\nexplain\nselect 1", "select 1"],
    ["explain (format json) select 1", "select 1"],
    ["explain analyze create table t as select 1", "create table t as select 1"],
  ])("finds the statement %j explains", (sql, statement) => {
    expect(explainedStatement(sql)).toEqual({ kind: "explain", statement });
  });

  it.each(["select 1", "select explain from t", "explained", "create table explain(x int)"])(
    "finds no EXPLAIN in %j",
    (sql) => {
      expect(explainedStatement(sql)).toEqual({ kind: "other" });
    },
  );
});

// A slice of duckdb_keywords() in the reserved, type_function and column_name categories.
const QUOTE_WORDS = ["select", "order", "from", "table", "between", "int"];

describe("sqlString", () => {
  it.each([
    ["select 1", "'select 1'"],
    ["it's", "'it''s'"],
    ["''", "''''''"],
    ["", "''"],
    ['say "hi"', "'say \"hi\"'"],
    ["line\nbreak; --", "'line\nbreak; --'"],
  ])("quotes %j", (text, expected) => {
    expect(sqlString(text)).toBe(expected);
  });

  it("embeds user text in classifySql as one literal", () => {
    const sql = classifySql("select 'a'; drop table x");
    expect(sql).toContain("json_serialize_sql('select ''a''; drop table x')");
  });

  it("builds the ATTACH statement with the catalog and data path under the lake URL", () => {
    expect(attachSql("http://localhost:5173/")).toBe(
      "ATTACH 'ducklake:http://localhost:5173/catalog.duckdb' AS lake " +
        "(READ_ONLY, DATA_PATH 'http://localhost:5173/duckdata/', OVERRIDE_DATA_PATH true)",
    );
  });
});

describe("quoteIdent", () => {
  it.each([
    ["series", "series"],
    ["series_id", "series_id"],
    ["_x1", "_x1"],
    ["oews", "oews"],
  ])("leaves the plain name %s bare", (name, expected) => {
    expect(quoteIdent(name, QUOTE_WORDS)).toBe(expected);
  });

  it.each([["select"], ["order"], ["from"]])("quotes the reserved word %s", (name) => {
    expect(quoteIdent(name, QUOTE_WORDS)).toBe(`"${name}"`);
  });

  it.each([["data"], ["value"], ["type"], ["year"]])(
    "leaves the unreserved word %s bare",
    (name) => {
      expect(quoteIdent(name, QUOTE_WORDS)).toBe(name);
    },
  );

  it.each([
    ["Series", '"Series"'],
    ["a.b", '"a.b"'],
    ['say "hi"', '"say ""hi"""'],
    ["", '""'],
    ["1st", '"1st"'],
    ["two words", '"two words"'],
    ["café", '"café"'],
  ])("quotes %j", (name, expected) => {
    expect(quoteIdent(name, QUOTE_WORDS)).toBe(expected);
  });
});

describe("qualifiedName", () => {
  it("joins the parts with dots, leaving unreserved words bare", () => {
    expect(qualifiedName(["lake", "data", "bls", "ces", "x"], QUOTE_WORDS)).toBe(
      "lake.data.bls.ces.x",
    );
  });

  it("quotes only the parts that need it", () => {
    expect(qualifiedName(["lake", "raw", "order", "My Table"], QUOTE_WORDS)).toBe(
      'lake.raw."order"."My Table"',
    );
  });
});

describe("buildCatalog", () => {
  const col = (
    schema_oid: string,
    table_name: string,
    column_name: string,
    data_type = "VARCHAR",
    is_nullable = true,
  ): ColumnRow => ({ schema_oid, table_name, est_rows: "10", column_name, data_type, is_nullable });

  it("nests schemas by path, keeps empty schemas, sorts schemas before tables, keeps column order", () => {
    const schemas = [
      { schema_oid: "1", path: ["data"] },
      { schema_oid: "2", path: ["main"] },
      { schema_oid: "3", path: ["raw"] },
      { schema_oid: "4", path: ["raw", "bls"] },
      { schema_oid: "5", path: ["raw", "bls", "oews"] },
      { schema_oid: "6", path: ["raw", "bls", "ces"] },
      { schema_oid: "7", path: ["data", "empty"] },
    ];
    const columns = [
      { ...col("5", "series", "series_id", "VARCHAR", false), est_rows: "6000000" },
      { ...col("5", "series", "value", "DOUBLE"), est_rows: "6000000" },
      { ...col("5", "series", "area"), est_rows: "6000000" },
      col("5", "data", "x", "BIGINT"),
      col("4", "zeta", "z"),
      col("1", "alpha", "a"),
    ];
    const expected: CatalogNode[] = [
      {
        kind: "schema",
        name: "data",
        path: ["data"],
        children: [
          { kind: "schema", name: "empty", path: ["data", "empty"], children: [] },
          {
            kind: "table",
            name: "alpha",
            path: ["data", "alpha"],
            estimatedRows: "10",
            columns: [{ name: "a", type: "VARCHAR", nullable: true }],
          },
        ],
      },
      { kind: "schema", name: "main", path: ["main"], children: [] },
      {
        kind: "schema",
        name: "raw",
        path: ["raw"],
        children: [
          {
            kind: "schema",
            name: "bls",
            path: ["raw", "bls"],
            children: [
              { kind: "schema", name: "ces", path: ["raw", "bls", "ces"], children: [] },
              {
                kind: "schema",
                name: "oews",
                path: ["raw", "bls", "oews"],
                children: [
                  {
                    kind: "table",
                    name: "data",
                    path: ["raw", "bls", "oews", "data"],
                    estimatedRows: "10",
                    columns: [{ name: "x", type: "BIGINT", nullable: true }],
                  },
                  {
                    kind: "table",
                    name: "series",
                    path: ["raw", "bls", "oews", "series"],
                    estimatedRows: "6000000",
                    columns: [
                      { name: "series_id", type: "VARCHAR", nullable: false },
                      { name: "value", type: "DOUBLE", nullable: true },
                      { name: "area", type: "VARCHAR", nullable: true },
                    ],
                  },
                ],
              },
              {
                kind: "table",
                name: "zeta",
                path: ["raw", "bls", "zeta"],
                estimatedRows: "10",
                columns: [{ name: "z", type: "VARCHAR", nullable: true }],
              },
            ],
          },
        ],
      },
    ];
    expect(buildCatalog(schemas, columns)).toEqual(expected);
    // Row order does not matter for schemas or tables.
    expect(
      buildCatalog([...schemas].reverse(), [...columns.slice(3), ...columns.slice(0, 3)]),
    ).toEqual(expected);
  });

  it("creates a parent schema that the rows did not list", () => {
    expect(buildCatalog([{ schema_oid: "9", path: ["raw", "bls"] }], [])).toEqual([
      {
        kind: "schema",
        name: "raw",
        path: ["raw"],
        children: [{ kind: "schema", name: "bls", path: ["raw", "bls"], children: [] }],
      },
    ]);
  });

  it("returns an empty tree for an empty catalog", () => {
    expect(buildCatalog([], [])).toEqual([]);
  });

  it("throws when a table's schema is missing", () => {
    expect(() => buildCatalog([{ schema_oid: "1", path: ["main"] }], [col("2", "t", "c")])).toThrow(
      "catalog inconsistent: table t is in schema oid 2",
    );
  });
});

describe("splitStatements", () => {
  it.each([
    ["select 1", ["select 1"]],
    [
      "create temp table t as select 42 x;\nselect * from t",
      ["create temp table t as select 42 x", "select * from t"],
    ],
    ["select ';' a; select \"b;c\" from t", ["select ';' a", 'select "b;c" from t']],
    ["select 'it''s; fine'; select 2", ["select 'it''s; fine'", "select 2"]],
    ["select E'it\\'s;' x; select 2", ["select E'it\\'s;' x", "select 2"]],
    ["select $$a;b$$; select $q$;$q$", ["select $$a;b$$", "select $q$;$q$"]],
    ["select a$b; select 2", ["select a$b", "select 2"]],
    ["select 1 -- a; b\n; select 2", ["select 1 -- a; b", "select 2"]],
    ["select 1; /* a; /* b; */ c; */ select 2", ["select 1", "/* a; /* b; */ c; */ select 2"]],
  ])("splits %j at its top-level semicolons", (sql, statements) => {
    expect(splitStatements(sql)).toEqual(statements);
  });

  it.each(["", "  ;  ", "-- just a comment", "/* a */ ; -- b"])(
    "finds no statement in %j",
    (sql) => {
      expect(splitStatements(sql)).toEqual([]);
    },
  );

  it("drops a trailing comment-only part", () => {
    expect(splitStatements("select 1; -- done")).toEqual(["select 1"]);
  });
});
