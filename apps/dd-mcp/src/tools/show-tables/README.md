# show_tables

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

| File                  | What it is                                                                                 |
| --------------------- | ------------------------------------------------------------------------------------------ |
| `tool.ts`             | The name, description and input                                                            |
| `tree.ts`             | The catalog queries, the tree they become, picking schemas by name, and the tree as text   |
| `view.ts`             | The run: the catalog, the schemas asked for, then their tables' counts                     |
| `View.svelte`         | The same tree for the user, as nested lists whose schemas and comments open and close      |
| `show-tables.test.ts` | Drawing, picking and refusals on a made-up catalog, and the tool run on the published lake |

## Contract

**Input.** `schemas`: one or more lake paths (the shared grammar, `LakePath` in
`src/catalog/path.ts`), default `["data"]`: `data`, `raw.bls`, `lake.data.fred.series`, `raw.*`.
`lake` is the whole lake. Case does not matter, as it does not to DuckDB; SQL's double quotes keep
a name as written; `*` and `?` match within one name and `**` any number. A schema named twice, or
under another one named too, is drawn once, inside the other.

The input is a strict object, so a misspelt key (`{schema: "raw"}`) is refused with zod's
`Unrecognized key` rather than quietly listing `data`, and the listed JSON Schema carries
`additionalProperties: false`. Each path must be dot-separated names, so `data.`, `data..bls` or
`data bls` are refused with "a lake path is dot-separated names, such as data.bls.ces or
lake.data.bls.ces.annual" before anything runs.

Narrower paths are accepted because they cost nothing (the tree is built whole either way) and an
agent that has seen `lake.data` usually wants one source next. A table's path selects no schema,
and its line says so with a `Next: show_columns` for it, which answers a table's row count and
comment along with its columns.

**Answer.** A tree per schema, drawn as `tree` draws directories; a table's full name is its path:

```
lake.data (47 tables)
├── bls (33 tables)
│   ├── ces (4 tables)
│   │   ├── annual (33,152 rows) -- Quote BLS's official yearly jobs, hours and pay by industry
│   │   │   -- Use for annual figures, never a mean of monthly: BLS weights hours and pay
│   │   │   -- …
…
```

- Each schema says how many tables it holds at any depth; each level lists its schemas, then its
  tables, each by name.
- A table's comment is written whole, each line as a SQL comment (`-- `). Its first line, which in
  this lake always says what the table is for, sits beside the table; its other lines sit under it, as a tree draws a directory's
  entries, so they never break the tree's lines. Blank lines are left out (every comment has one
  after its first line). A table with no comment (44 of 111) gets nothing, not a placeholder.
- Counts are written with thousands separators, in en-US whatever the browser's locale, so the
  agent always reads the same digits.

**A name that selects no schema** is a line before the trees, saying what exists where it went
wrong: `data.bls.nope names no schema. Under lake.data.bls are ces, oews, qcew, sae.`, or that it
is a table, with a `Next: show_columns`. The call answers with the schemas that were selected, and
fails only when none was.

**Structured content.** None reaches the agent: the view sends an app tool's result and model
context as text only (`src/view/main.ts`). The tree the text is drawn from is the run's `shown`,
which `View.svelte` draws. The view gives each table's first comment line beside it and keeps the
other lines in a closed `<details>`, so the user sees the tree's shape first; the agent's text
keeps every line.

**Size.** The whole lake is 40,556 characters, `data` 26,202 (2026-12-13), against the 100,000 of
an app tool's result that Claude keeps (`ANSWER_CHARS`). A tree longer than that is answered,
with its full length, by its schemas alone (no tables), as many levels down as fit, and a
`Next: show_tables` for the first schema left out below. If not even the first level of schemas
fits (a schema with thousands of children), the answer is a `Next: run_sql` of `CATALOG_SQL`,
which pages its answer.
So the answer never passes the limit and nothing is cut: every step down says what it left out.

## How it is built

One query reads the lake's whole catalog (`CATALOG_SQL` in `tree.ts`): every schema with its path
from the top and the tables it holds itself, as a list of structs per schema. The run builds the
whole tree from it and picks the schemas asked for; reading it whole is cheap (24 schemas, 111
tables) and is what lets an unknown name be answered with what does exist. A second query,
written from the picked trees (`countedSql`), returns the rows of those schemas again with each
table's `count(*)`, and the trees are grown again from them (`catalogTree(rows, path)`), so only
the tables shown are counted.

What the lake gives it (measured 2026-12-13 against the live catalog):

- **Schemas nest** (`lake.data.bls.ces`). `duckdb_tables().schema_name` is only the leaf, so `ces`
  is the name under both `raw.bls` and `data.bls`: the query walks `duckdb_schemas().parent_schema_oid`
  down from the top with a recursive CTE and joins `duckdb_tables()` on `schema_oid`, as
  dd-console's `SCHEMAS_SQL` does. No schema has a comment, so none is drawn.
- **Row counts** are `count(*)`, which DuckLake answers from its catalog: the plan of
  `select count(*) from lake.data.bls.qcew.county_quarterly` is a single-row Column Data Scan, the
  same in native DuckDB 2.0.0 and in duckdb-wasm, and it returns 318,334,911 without reading a
  data file. Counting all 111 tables after the catalog read made 3 more HTTP requests (catalog
  pages) in native DuckDB with HTTP logging on, and none for data.
- **Why not `estimated_size`.** `duckdb_tables().estimated_size` is DuckLake's `record_count`,
  which counts rows as inserted and never subtracts deletes. On a local DuckLake 1.1 with a delete
  file, an inlined insert and inlined deletes, and a table with every row deleted, it read 1,505,
  5 and 5 where `count(*)` read 1,484, 4 and 0, still as one-row constant plans. The published
  lake has no delete files today, so the two agree on all 111 tables, but its change log records
  1,164 snapshots that deleted rows, and 10 small tables (43 rows) are inlined in the catalog, so
  deletes are a normal part of publishing. Using `count(*)` makes the counts exact whatever
  DuckLake does with deletes, with no guard to keep.
- **Cost.** DuckLake looks each table's count up in its catalog. In Node, once the engine is up,
  a call for `data` (47 tables) takes about 0.28 s, `lake` (111) 0.63 s and `data.bls.ces` (4)
  40 ms; with `estimated_size` every call took about 20 ms. In headless Chromium through `vp dev`,
  a fresh view drew its tree about 1.1 s later than with `estimated_size` whatever was asked
  (7.4 to 8.4 s from navigation against 6.2 to 6.5 s, start-up included): DuckLake's first count
  reads 3 more catalog pages through the relay (25 lake requests against 22), the same 3 as
  native DuckDB. That is the price of counts that stay exact.
- **Comments** are in `duckdb_tables().comment`; 67 of 111 tables have one, each a title line,
  a blank line, then three to five lines of use, at most 454 characters.
- **Views.** The tree lists tables only. The lake publishes no views today (`ducklake_view` is
  empty); the published-lake test fails if one appears, so the tree can learn to list it.
- **Signal and progress.** The run passes its signal to both queries and its progress to the
  counting.

## Testing

`show-tables.test.ts` draws a made-up catalog (nested and empty schemas, a multi-line CRLF
comment, a table with none, one row) and checks the exact text, the picking of names (prefix,
case, quotes, overlap, the whole lake) and the errors, the arguments refused (a misspelt key,
malformed paths) and the JSON Schema, and each step of the answer that will not fit, down to a
schema with 5,000 children. It then runs the tool on the published lake through `toolContext()`,
checking against what DuckDB itself says rather than against today's numbers: the whole lake's
table count against `duckdb_tables()`, `data` by default, two tables' lines against their own
`count(*)` and comment, `countedSql`'s quoting, no views, several schemas, and an unknown name.

Checked by hand (2026-12-13): the official MCP client against the built site under
`wrangler pages dev`, in both protocol eras, lists `show_tables` with its schema
(`additionalProperties: false`, the path pattern), accepts `{}` and `{schemas: ['"data"."bls"',
"lake"]}`, and refuses `{schema: "raw"}`, `schemas: ["data..bls"]` and `schemas: []` with
`isError` and zod's message; and the view, opened through `vp dev` as `?tool=show_tables&args=…`
in headless Chromium over the DevTools protocol (not Playwright), drew `data.bls.ces` and
`raw.fred` from the real lake with every commented table closed, and the lake requests and draw
times above were counted the same way.
