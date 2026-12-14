# show_columns

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

| File              | What it is                                                                                                                                                             |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tool.ts`         | The definition: `tables` and `columns`                                                                                                                                 |
| `columns.ts`      | The work, with no DOM: the catalog read, selection, type trees, the answer's text                                                                                      |
| `view.ts`         | `run`: `readListing`, then `listingText`                                                                                                                               |
| `View.svelte`     | Every table selected, folded to a line when there are more than three, its columns a table                                                                             |
| `columns.test.ts` | The published lake (Node fixtures), odd names in a lake of its own, DuckDB's own type names, made-up listings past the limit, and the View rendered by `svelte/server` |

State: implemented and reviewed (2026-12-13). Checked in Node against the published lake, with the
official MCP client against `wrangler pages dev`, and drawn in headless Chromium under `vp dev`
(driven over the DevTools protocol, not Playwright) before the review; the View is now also
rendered in a unit test. Not yet seen in Claude.

## Contract

**`tables`** (required, one or more): tables or schemas of the lake, written as SQL and show_tables
write them, with or without `lake.`. An entry selects every table whose path it matches whole, or
that is under a schema it matches whole:

| Entry                      | Selects                                            |
| -------------------------- | -------------------------------------------------- |
| `lake.data.bls.ces.annual` | that table                                         |
| `data.bls.ces`             | the four tables under `data.bls.ces`               |
| `data`, `raw.bls`          | every table under them, at any depth               |
| `lake`                     | every table of the lake                            |
| `data.bls.*.annual`        | `annual` in each schema under `data.bls`           |
| `data.**.*_annual`         | every table under `data` whose name ends `_annual` |

`*` matches any run of characters within one name and `?` one character; `**` as a whole name
matches any number of names. A name in double quotes, as SQL writes one (`lake."odd.schema"."select"`,
`""` for a quote inside), is taken as written, globs and dots included, so every path the answer
prints can be passed back. Case is ignored, as DuckDB ignores it in names, quoted or not. The JSON
Schema refuses an empty name (`data..bls`) or a space outside quotes. An entry given twice counts
once (the schema's transform), as does a column glob.

It reads show_tables' `schemas` (a schema's dotted name, `data`, `raw.bls`, as its definition
takes them today) the same way, widened to tables and globs, so a schema given to show_tables, a
table from its tree, or a name from SQL can be passed as it is. It is one field,
not `tables` and `schemas`: a table and a schema are both a path, and the matching rule (the whole
path, or a prefix of whole names) needs no field to say which was meant.

**`columns`** (default `["*"]`): globs of column names (`*`, `?`, case ignored; a quoted name as
written). Only matching
columns are listed, and a table with none is left out. This is for questions across a schema:
"which tables have `state_fips`" is `{tables: ["lake"], columns: ["*fips*"]}`, 7 kB instead of the
whole lake.

**The answer** starts with a line for each entry that selected nothing, saying what is there
instead: the names under the longest leading run of the entry that does select something (no
further than a `**`), or that the run is a table and its columns go in `columns`:

```
data.bls.cess names no table. Under lake.data.bls are ces, oews, qcew, sae.
data.bls.ces.annual.year names no table: lake.data.bls.ces.annual is a table, and its columns are picked with columns.
nope names no table. Under the lake are data, main, raw.
```

The call answers with the tables that were selected, and fails only when none was.

Then one block per table, in path order:

```
lake.data.bls.ces.annual (33,152 rows, 40 columns)
  -- Quote BLS's official yearly jobs, hours and pay by industry
  -- Use for annual figures, never a mean of monthly: BLS weights hours and pay
  ...
  year SMALLINT NOT NULL -- Key with industry_code; a year has no row until the January release
  supersector_industry_code VARCHAR -- Roll-up key, null on levels 0-1; filter display_level too or sums double count
```

- The header is the path as SQL writes it, the table's `count(*)`, and the column count (`3 of 40
  columns` when `columns` left some out).
- The table's comment follows, a line each, blank lines dropped. A table or column with no comment
  gets nothing, not a placeholder.
- Paths and column names are double-quoted only where SQL must quote them: a name that is not a
  plain identifier (`"a b"`, `"odd.schema"`), or one of DuckDB's reserved or type-and-function-only
  keywords (`"select"`, `"inner"`, `"left"`; `duckdb_keywords()` categories `reserved` and
  `type_function`, read with the catalog). Other keywords work bare as names (`year`, `between`;
  checked with native DuckDB), so they stay bare. Mixed case stays bare too (`Year`), as DuckDB
  matches names regardless of case. No name in the lake needs quoting today.
- A column is its name, DuckDB's type, `NOT NULL`
  where the catalog says so (1,159 of the lake's 2,126 columns), and its comment after `--`.
  The format is DDL-like so the agent can read it as SQL. It is not padded into aligned columns:
  padding spends characters of the answer, and the view is where a person reads a table.
- A nested type is taken apart: the column's line names each STRUCT or UNION by its kind alone,
  and its fields follow, indented, each on its own line, as deep as they go:

  ```
    a STRUCT
      x INTEGER
      "Y z" VARCHAR[]
      "inner" STRUCT
        p DATE
        q MAP(VARCHAR, STRUCT)
          key VARCHAR
          value STRUCT
            r INTEGER
    f STRUCT[][]
      a INTEGER
  ```

  A list of structs is `STRUCT[]` with the struct's fields under it. A MAP is taken apart into its
  `key` and `value` only when one of them holds a struct; `MAP(VARCHAR, INTEGER)` stays as it is.
  Field names are written as DuckDB writes them in the type, so quoted where SQL must quote them.
  Every other type is DuckDB's name as is: `DECIMAL(18,2)[3]`, `TIMESTAMP WITH TIME ZONE`, an ENUM
  with its values. A type the reader cannot take apart is printed as DuckDB wrote it.

The view draws the same, every table selected: the header, the comment's first line as a title
and the rest as a list, and a table of columns (name, type, `not null`, comment) with a struct's
fields as indented rows under its column. With more than three tables each is folded to its
header and title.

## Where the answer stops, and why

An answer reaches the agent only up to `ANSWER_CHARS` (100,000 characters; Claude drops the rest of
an app tool's result without saying so). The whole lake with every comment is about 212,000, and
all of `data` about 133,000, so the answer gives way in steps, each said in the answer:

1. Every table whole, if that fits.
2. Otherwise the tables from the end of the path order go in brief: each column's name, type and
   `NOT NULL`, the table comment's first line, no column comments. As many tables from the start
   as fit keep every comment. A note names the brief run ("the 19 tables from
   lake.data.bls.sae.metro_monthly to lake.data.fred.series.series are shown without column
   comments …"), so the agent can ask for those again.
3. If even every table brief does not fit, the tables from the end are named instead ("Not shown:
   N more tables: …"), for another call.
4. If not even the first table fits brief (none in the lake: the widest, `raw.ffiec.hmda.lar`, is
   12,441 characters whole), it goes in up to the last column that fits, and the answer names its
   remaining columns, to ask for with `columns`.

Measured on the published lake, 2026-12-13:

| Call                                    | Answer                                    |
| --------------------------------------- | ----------------------------------------- |
| `lake.data.bls.ces.annual` (40 columns) | 5,189, whole                              |
| `raw.fanniemae.sflp.performance` (118)  | 5,681, whole                              |
| `data.ffiec.hmda` (8 tables)            | 19,168, whole                             |
| `raw` (64 tables)                       | 74,880, whole                             |
| `data` (47 tables)                      | 98,959: 28 tables with comments, 19 brief |
| `lake` (111 tables)                     | 99,855: 9 tables with comments, 102 brief |
| `lake` with `columns: ["*fips*"]`       | 7,208, whole                              |

So every column of every table in the lake reaches the agent in one call today, and comments are
what give way, from the end. With every table brief the whole lake is 76,945 characters (`data`
37,191), about 36 a column, so step 3 starts only once the lake has some 600 more columns.
Building the answer takes 1 to 3 ms: it measures candidate answers by summing their parts'
lengths, and halves its way to step 4's column count.

Paging by an offset was rejected: the agent rarely wants "the next page" of a schema, it wants
particular tables, and the names let it ask for exactly those. `columns` is the other way to keep
a schema-wide call small. The view is not limited, and says what the agent's answer left out.

## What the lake gives it (measured 2026-12-13)

- Three catalog reads and no scan: `duckdb_keywords()` (for quoting), `duckdb_tables()` with each
  table's names, then `duckdb_columns()` of the selected tables, one row per table with its columns
  as a list. In Node against the published lake, the first call took 2.3 to 2.6 s (start-up, the
  attach and the first catalog read), later ones 42 to 58 ms for anything from one table to the
  whole lake. In headless Chromium under `vp dev`, with the lake through the dev relay, a view's first
  call answered in 6.3 to 6.5 s, most of it DuckDB's start-up and the first catalog read.
- The lake's schemas nest (`lake.data.bls.ces`) and `duckdb_tables().schema_name` is only the leaf
  (`ces` is under both `raw.bls` and `data.bls`), so each table's names are built as a list by
  walking `duckdb_schemas().parent_schema_oid` down from the top in a recursive CTE, and columns
  are joined by `table_oid`. Entries are matched against that list name by name, so a quoted name
  holding a dot is one name.
- Row counts are `count(*)` (`countRows` in `src/catalog/catalog.ts`, shared with show_tables),
  which DuckLake answers from its catalog with deletes subtracted, so they are exact;
  `duckdb_tables().estimated_size` never subtracts deletes (show_tables' README).
- `duckdb_columns().data_type` is DuckDB's own type name, so UUID, JSON and ENUM are named as such
  (a query result's `Column.type` comes from Arrow and calls them VARCHAR).
- Column comments: 1,305 of 2,126 have one, all one line, at most 80 characters. Table comments:
  67 of 111, each several lines. Both are split into lines, so a multi-line column comment would
  print its later lines as `--` lines under the column.
- `is_nullable` is false for 1,159 columns; `column_default` is NULL for all, and no column is
  generated, so neither is shown.
- Types in the lake today are flat but for five `VARCHAR[]` columns. The type trees are tested
  against the type names the same duckdb-wasm writes for a table made in the test (STRUCT with
  quoted and keyword field names, nested STRUCT in a MAP, UNION, DECIMAL arrays, ENUMs with commas
  and quotes in their values, lists of lists of structs).
- `duckdb_views()` of the lake is empty. A view would have columns in `duckdb_columns()` but no row
  in `duckdb_tables()`, so show_columns would not list it; if the lake gains views, they need a
  branch of their own (no row count).

## Not done

- Saved files (`name.parquet` from run_sql) are not described: show_columns reads the lake's
  catalog. `describe from 'name.parquet'` in run_sql does it.
- No name or comment search beyond the column globs: a search of comments is SQL over
  `duckdb_columns()` in run_sql.
