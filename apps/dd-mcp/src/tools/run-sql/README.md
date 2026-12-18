# run_sql

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

## Contract

Three arguments, and the input is strict, so any other (`limit`, `format`) is refused by name
rather than ignored:

- `sql`: DuckDB SQL (the layer's `Sql`), run on the view's DuckDB: the lake attached read-only as
  `lake`, saved files read by name (`from 'name.parquet'`). Several statements run in order and the
  last one's rows are the answer. A row limit belongs in the SQL, so there is no field for one.
- `save_as`: a file name the layer's `SaveName` takes (`name.parquet`, `.csv` or `.json`). Given,
  every row goes into that file and the answer is a summary. The format is the extension, as
  DuckDB's `COPY` reads it, so no second field can disagree with the name.
- `stop`: the file an earlier answer said its work was still being saved in. That work, left going
  in this view when an earlier call's time ran out, is given up before `sql` runs, and its file is
  not written. It is the agent's only way to free the view's DuckDB from a query it regrets (a
  `select *` of a 318,000,000-row table), since every later run waits for left work first.

What the agent reads:

| Case                             | Answer                                                                                                                                                                                                                                                               |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The rows fit                     | A markdown table, each column headed `name (TYPE)`, and nothing else                                                                                                                                                                                                 |
| No rows                          | `No rows; 1 column.` and the header, so the columns and types are still known                                                                                                                                                                                        |
| The rows do not fit              | The first rows that fit, and every row saved as `result-<hash>.parquet`, with its size and the next page: `Next: run_sql {"sql":"from 'result-5f2a060f.parquet' limit 2044 offset 2272"}`; a whole saved file (`sql` its bare name) is paged where it is, not copied |
| One row alone does not fit       | Only the header, then each value too long for one answer with its length and the `Next` calls that read it in parts (`substr`, each fitting one answer), and a `Next` for the other columns; with no such value, two `Next`s of half the columns each                |
| `save_as`                        | `Saved 25 rows in numbers.csv (455 bytes).`, then the columns as SQL reads the file back and its first 10 rows (or, too wide for that, their count and a `Next` that describes it)                                                                                   |
| DuckDB refuses or fails the SQL  | `run_sql failed:` and DuckDB's message verbatim, caret lines and candidate bindings included                                                                                                                                                                         |
| An argument it does not take     | `run_sql did not run; fix its arguments:` and zod's account                                                                                                                                                                                                          |
| Time is up (an app tool's 40 s)  | `The app tool's 40 s were up.` and where the work goes on: the query or save keeps running in the view and lands in its file, with the rows shown so far, a bounded page to read on, and a `Next` with `stop`                                                        |
| Cancelled, or the view closing   | `run_sql was stopped: the host cancelled the call.`; the query is dropped                                                                                                                                                                                            |
| Work left going by earlier calls | It waits for all of this view's, and for another view's whose file the SQL names; if time runs out first, `This query has not run: …` names each with its seconds so far; a failed one the SQL reads is `run_sql failed:` with its error                             |
| `stop` given                     | `Stopped the work that was saving <file>.` (or that none was), then the answer to `sql`                                                                                                                                                                              |

**Cells.** Each value is written by the layer's `valueText` (DuckDB's spellings: `NULL`, `nan`,
`inf`; exact decimals, ISO dates and timestamps ending in `Z`). A string is bare, but a SQL
literal where bare it would read as something else: `'NULL'`, `''`, a space or tab at an end, a
leading `'`. Inside a list or struct a value reads as DuckDB 2.0 casts it to VARCHAR (checked with
its CLI): `[1.5]`, `[2024-01-01]`, `{'k': v}`, a string quoted only where it would be misread
(`['a,b', 'NULL', NULL]`, `\'` for a quote). Only what would break the table's lines is escaped:
`|` as `\|`, a line break as `\n`, a carriage return as `\r`. Backslashes are left alone, so a
value the agent copies into SQL is the value. The one ambiguity left is a string holding a literal
backslash before `n`. A multi-line value, such as an `explain` plan, reads as one line with `\n`
in it. Header types are the result's, from Arrow: an ENUM or UUID is VARCHAR there (main README,
"Values"), which the description says, pointing at show_columns for the catalog's.

**Why a markdown table.** An agent reads it as well as anything, with each value under its column,
and it is what the agent shows a user. CSV is shorter by the spaces around each `|`, but cannot
tell NULL from an empty string without quoting rules the agent would have to know; JSON repeats
every key or loses the column names. The types go in the header because the agent writes the next
query from them, and DuckDB's own type names (`DECIMAL(21,1)`, `TIMESTAMP WITH TIME ZONE`) say
what a cast would need.

## How it runs

On the data layer (main README, "The data layer"), in `view.ts`:

1. **`stop`**, if given and this view has that work going: its signal is aborted, and the data
   layer drops it.
2. **Wait for earlier work.** All of this view's left work (below) first: it holds, or is queued
   for, the view's one DuckDB connection, so the run would wait behind it anyway, and waiting here
   means the run knows its own query has not been sent and can say so. A failed one whose file the
   SQL names is thrown: the file does not hold that query's rows, and no one else would hear of it.
   Then, if the SQL mentions a saved file's name (`[\w-]+\.(parquet|csv|json)`), another view's
   work on it: its left-work Web Lock `run_sql/left/<file>`, waited for with a shared request, and
   any name under `files().changing` (another view's save in its own call), polled every 250 ms.
3. **`save_as`:** `lake.save(sql, save_as, run)`, which streams the query into the file through
   `COPY`, then `from 'save_as' limit 10` for the summary, so the columns are those later SQL reads
   (a CSV's are sniffed again, which is what the agent will get). `COPY` takes one query, so when
   it answers a Parser Error (several statements, a `describe`), nothing has run, and the SQL is run
   as a query whose kept rows are saved: the last statement's rows, as without `save_as`, and a
   genuine syntax error comes back pointing at the SQL's own lines rather than the `COPY`'s.
4. **Otherwise:** `lake.query(sql, run)`, then pages of 500 rows into the table until the next row
   would pass the answer's room (`ANSWER_CHARS`, 100,000, less 1,000 for the note and three times
   the file name). A row that does not fit is left out whole, never cut. If every row fitted and
   the query is done, that is the answer.
5. **Too long:** `result.save(name)` writes every row into `result-<hash>.parquet` from the rows
   already kept in OPFS, without running the SQL again (it waits for the last row). If those rows
   outgrow DuckDB's memory (seen as "Out of Memory Error" or "could not allocate block"), the SQL
   is run again straight into the file, which streams; the answer then says so, and points at
   offset 0, since without ORDER BY the rerun's rows may come in another order than those shown.
   The hash is FNV-1a of the SQL text: the same SQL saves to the same file, so asking again
   replaces rather than piles up files.

The suggested next page is `limit` nine tenths of the rows shown, `offset` the rows shown: rows
differ in length, and a page exactly as long as the first did not fit the next answer when tried
(271 rows of `ces.annual` shown; of the next 271, only 269 fitted). A page that
does not fit is saved and paged in turn, so the hint is only a hint. Every hint has a `limit`, so
following one never copies the whole result into a second file; where no row has been shown to
size it by, it asks for 100. When the first row on its own is longer than an answer, no page hint
is given (`limit 1 offset 0` would fail the same way forever): the answer names each value too long
to fit, by column and length, with the `substr` calls that read it in parts, and a call for the
other columns. The parts are cut from DuckDB's own text of each value, read back from the file
(`"col"::varchar`), because that is what `substr` cuts: the view's text can be shorter (a
TIMESTAMPTZ list, 186,000 characters to DuckDB's 198,000) or longer (a FLOAT list), and parts
sized on it ended early or came back empty. Each part is sized by `textParts` (`src/answer.ts`)
as the cell will be written (`|` and line breaks take two characters, and a part that comes back
as a literal its quotes), so each fits one answer; DuckDB's `substr` counts code points, as
`textParts` does (`substr('e'||chr(769)||'x', 2, 1) = chr(769)`).

### Time

An app-tool call's signal fires 40 s in (`APP_TOOL_MS` less its margin, `src/view/main.ts`), with
an `OutOfTime` reason; a cancel or the view closing fires it with a plain `Stopped`. run_sql gives
the data layer a signal of its own that only the second kind aborts, and races each step against
the call's signal (`within`):

- **Out of time** before the query answered: the query goes on, and when its result arrives it is
  saved as `result-<hash>.parquet`. Until it lands, the run holds the Web Lock
  `run_sql/left/<file>`, so a run in another view of the conversation that reads the file waits
  for it too, though no save has started. The file lands only while this view stays open, and the
  answer says so: if it is never found, run the SQL again, narrower.
- **Out of time** while rows were still coming, or while the overflow file or `save_as` was being
  written: the save goes on in the view; the answer gives the rows shown so far and the file.
- **Cancelled** or **closing**: the data layer's signal fires, the query or save is dropped, and
  implementTool answers `run_sql was stopped: …`.
- A server call's view has no time limit, so it waits for the whole save.

Work left going is kept by file name in `leftover` (a module map, so per view) with its own
`AbortController`, start time and DuckDB's estimate. It belongs to the view, whose one DuckDB
connection it holds until done, so every later run_sql in that view waits for it before sending its
query. If the later call's time runs out first, it answers that its query has not run, names the
work with its seconds so far and estimate, and gives a `Next` that runs the same SQL with `stop`; nothing more is left going,
so a regretted query cannot pile a queue up behind it. This is the cost of not throwing 40 s of a
scan away, and `stop` is the way out. Its progress, once the call that left it has answered, is no
longer passed to that call's `progress`, so it cannot overwrite a later call's.

The query's result, when it arrives after the call has ended, is not released by the call's scope
(`scoped` in `client.ts` releases only what it held when the call ended), and the save takes it
over.

### Shared-layer change

`OutOfTime` (`src/view/tool.ts`), a subclass of `Stopped`, which `main.ts`'s app-tool timer now
aborts with. Without it a run cannot tell "time is up" from "the user cancelled", and run_sql must
keep going in the first case and stop in the second. `instanceof Stopped` still holds for it, so
nothing else changed.

## The View

The SQL, the note the agent read, and the rows it was given as a scrollable table with sticky
headers (name, then type), numbers aligned right by DuckDB type, NULL drawn in grey. It shows
exactly what the agent saw, so the user can check the agent's reading of it.

## Tested

`run-sql.test.ts`, in Node through `toolContext()` (`src/test/fixtures.ts`): a small table
exactly, and 200,000 rows: the answer within 100,000 characters, the table holding exactly the
rows the note says, the next page read from the file starting where the answer stopped, and every
row in it.

## Not done

- The "Out of Memory" fallback was seen only with both ways failing (a 4 MB limit). No limit was
  found at which saving kept rows fails and the streamed `COPY` succeeds: with 24 MB, 5,000,000 rows
  of two md5 strings saved both ways.
- `stop` reaches only this view's left work. Another view's is waited for (by its lock) but cannot
  be given up from here; that would need a message between views (a BroadcastChannel).
- Other tools in a view with left work wait behind it on the connection without being told why.
- The View shows only the rows the agent was given; it does not page the saved file.
