import { describe, expect, it } from "vite-plus/test";
import type { CatalogNode } from "../../src/shared/protocol";
import {
  buildCatalog,
  type ColumnRow,
  explainedStatement,
  firstCodeLine,
  qualifiedName,
  quoteIdent,
  splitStatements,
} from "../../src/shared/sql";

it.each([
  ["\n\n  -- a\n-- b\n  select 1\nfrom t", "select 1"],
  ["/* a /* nested */ b */ select 2", "select 2"],
  ["select 1 -- trailing comment kept", "select 1 -- trailing comment kept"],
  ["-- only a comment", ""],
])("firstCodeLine of %j is %j", (statement, expected) => {
  expect(firstCodeLine(statement)).toBe(expected);
});

it.each([
  ["-- why slow\nEXPLAIN ANALYZE\nselect 1", { kind: "explain", statement: "select 1" }],
  [
    "explain (format json) create table t as select 1",
    { kind: "explain", statement: "create table t as select 1" },
  ],
  ["select explain from t", { kind: "other" }],
  ["explained", { kind: "other" }],
])("explainedStatement of %j", (sql, expected) => {
  expect(explainedStatement(sql)).toEqual(expected);
});

it.each([
  ["select 1", ["select 1"]],
  ["select ';' a; select \"b;c\" from t", ["select ';' a", 'select "b;c" from t']],
  ["select 'it''s; fine'; select 2", ["select 'it''s; fine'", "select 2"]],
  ["select E'it\\'s;' x; select 2", ["select E'it\\'s;' x", "select 2"]],
  ["select $$a;b$$; select $q$;$q$", ["select $$a;b$$", "select $q$;$q$"]],
  ["select a$b; select 2", ["select a$b", "select 2"]],
  ["select 1 -- a; b\n; select 2; -- done", ["select 1 -- a; b", "select 2"]],
  ["select 1; /* a; /* b; */ c; */ select 2", ["select 1", "/* a; /* b; */ c; */ select 2"]],
  ["/* a */ ; -- b", []],
])("splitStatements splits %j at its top-level semicolons", (sql, statements) => {
  expect(splitStatements(sql)).toEqual(statements);
});

it("quotes only identifiers that need it, reserved words included and unreserved ones not", () => {
  // A slice of duckdb_keywords() in the reserved, type_function and column_name categories.
  const words = ["select", "order", "int"];
  const names = [
    "series_id",
    "_x1",
    "data",
    "year",
    "order",
    "Series",
    'say "hi"',
    "",
    "1st",
    "café",
  ];
  expect(names.map((name) => quoteIdent(name, words))).toEqual([
    "series_id",
    "_x1",
    "data",
    "year",
    '"order"',
    '"Series"',
    '"say ""hi"""',
    '""',
    '"1st"',
    '"café"',
  ]);
  expect(qualifiedName(["lake", "raw", "order", "My Table"], words)).toBe(
    'lake.raw."order"."My Table"',
  );
});

describe("buildCatalog", () => {
  const col = (
    schema_oid: string,
    table_name: string,
    column_name: string,
    data_type = "VARCHAR",
    is_nullable = true,
  ): ColumnRow => ({
    schema_oid,
    table_name,
    est_rows: table_name === "series" ? "6000000" : "10",
    column_name,
    data_type,
    is_nullable,
  });
  const table = (
    path: string[],
    estimatedRows: string,
    columns: [string, string, boolean][],
  ): CatalogNode => ({
    kind: "table",
    name: path.at(-1) ?? "",
    path,
    estimatedRows,
    columns: columns.map(([name, type, nullable]) => ({ name, type, nullable })),
  });
  const schema = (path: string[], children: CatalogNode[]): CatalogNode => ({
    kind: "schema",
    name: path.at(-1) ?? "",
    path,
    children,
  });

  it("nests schemas by path, keeps empty ones, puts schemas before tables, and keeps each column as DuckDB listed it", () => {
    // raw is never listed itself: it is created as bls's parent.
    const schemas = [
      { schema_oid: "1", path: ["data"] },
      { schema_oid: "2", path: ["main"] },
      { schema_oid: "4", path: ["raw", "bls"] },
      { schema_oid: "5", path: ["raw", "bls", "oews"] },
      { schema_oid: "6", path: ["raw", "bls", "ces"] },
    ];
    const columns = [
      col("5", "series", "series_id", "BIGINT", false),
      col("5", "series", "value", "DOUBLE"),
      col("5", "series", "area"),
      col("5", "data", "x"),
      col("4", "zeta", "z"),
      col("1", "alpha", "a"),
    ];
    const expected = [
      schema(["data"], [table(["data", "alpha"], "10", [["a", "VARCHAR", true]])]),
      schema(["main"], []),
      schema(
        ["raw"],
        [
          schema(
            ["raw", "bls"],
            [
              schema(["raw", "bls", "ces"], []),
              schema(
                ["raw", "bls", "oews"],
                [
                  table(["raw", "bls", "oews", "data"], "10", [["x", "VARCHAR", true]]),
                  table(["raw", "bls", "oews", "series"], "6000000", [
                    ["series_id", "BIGINT", false],
                    ["value", "DOUBLE", true],
                    ["area", "VARCHAR", true],
                  ]),
                ],
              ),
              table(["raw", "bls", "zeta"], "10", [["z", "VARCHAR", true]]),
            ],
          ),
        ],
      ),
    ];
    expect(buildCatalog(schemas, columns)).toEqual(expected);
    // Row order does not matter for schemas or tables.
    expect(
      buildCatalog([...schemas].reverse(), [...columns.slice(3), ...columns.slice(0, 3)]),
    ).toEqual(expected);
  });

  it("throws when a table's schema is missing", () => {
    expect(() => buildCatalog([{ schema_oid: "1", path: ["main"] }], [col("2", "t", "c")])).toThrow(
      "catalog inconsistent: table t is in schema oid 2",
    );
  });
});
