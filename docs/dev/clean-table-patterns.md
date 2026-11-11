# Clean-table patterns: `lake.raw` -> `lake.data`

The patterns `packages/dd_clean` uses to turn raw tables into analysis-ready ones, and the ones that were built,
sized or weighed and left out. One row per pattern: **Used** is in the code today, **Rejected** was investigated
and dropped, **Not done** is known and deliberately left. Why a particular dataset's tables look the way they do,
with the measurements, is in its knowledge-base `clean_tables.md`
([OEWS](../knowledge-base/bls/oews/clean_tables.md), [CES](../knowledge-base/bls/ces/clean_tables.md),
[QCEW](../knowledge-base/bls/qcew/clean_tables.md)); the lake mechanics are in [lake-patterns.md](lake-patterns.md).

## Shape

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Wide: one row per published cell and period, one typed column per measure | Used | A row is one line of the source's own table, and every column has one unit |
| Long by measure (`measure`, `value`) | Rejected | Jobs, dollars, hours and index points share a column and every use needs a pivot. Sized for QCEW: 4x the rows and larger on disk |
| Long by sub-period (a row per month of a quarterly cell) | Rejected | 3x the rows and 2x the size; the per-period measures repeat or need a second table |
| One table per grain the source publishes (monthly and annual, quarterly and annual) | Used | The coarser grain is not derivable from the finer: annual averages are weighted, rounded or disclosed by their own rules |
| One table per geography level | Rejected | The same key and columns several times, for areas that are compared constantly. A level column instead. A table is split only where its key changes (OEWS `national` by industry, `geo` by area) |
| A variant that is a separate estimate (seasonal adjustment) as a key column | Used | Paired `_sa` columns double the width, leave rows without a twin and make row-level flags ambiguous |
| Every level in one table, marked by a level column, with the totals as rows | Used | Totals cannot be rebuilt from suppressed or overlapping detail. The knowledge base says which levels add up |
| A parent or roll-up column | Used only where exact | A wrong parent is worse than none: OEWS has `sector_code` because it is a function of the code; CES has none because the source publishes no parent |
| The source's derived columns that recompute exactly from the kept ones | Left in raw | QCEW's location quotients and over-the-year changes are 24 of 34 measure columns, 3x the size, and carry placeholders. Derived columns that do not recompute (computed from unrounded data) are kept |
| Rows that are fillers, not cells | Dropped | A filler kept as a row of nulls reads as a suppressed cell |
| Dimension or mapping tables in `lake.data` | Rejected | Names are inlined beside their codes; the raw label tables stay in `lake.raw` |
| Crosswalking classifications across vintages, rebuilding aggregates, filling suppressions, deflating | Not done | Analysis, not cleaning. A year is published as the source classified it |
| Keeping every vintage (a table keyed by `dd_as_at_date`) | Not done | A different, much larger product. DuckLake snapshots hold earlier builds until they are expired |

## Columns

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Codes verbatim, as `<thing>_code` beside `<thing>_name` | Used | Values join back to raw and to the source's documentation unchanged |
| Translating codes to a canonical scheme | Used once | OEWS workbooks -> the `time.series` codes, because they are the source's own series codes and fold two columns into one key. Every rule leaves an unknown code null, for `labels_found` to refuse |
| Level columns derived by lookup from the one column that states the level; a level the source publishes is kept verbatim | Used | Code length or shape does not give the level. A code outside the mapping gets no level and fails the build rather than a guess |
| Self-describing measure names, with unit, base year and group in the name (`hourly_median_wage`, `..._index_2007`, `production_...`) | Used | Spelled once, read forever. A rebase then has to be a rename, not a silent reinterpretation |
| Whole units as `Int64` for whatever the source prints in thousands | Used | "In thousands" is the trap every user falls into once, and whole units make identities exact. Guarded by a check that no value has a fraction left |
| One integer and one float dtype (`Int64`, `Float64`), not the narrowest that fits | Used | No cast from raw, and no migration the day a value outgrows it or cents appear |
| A `date` for a sub-annual period, plus `year` on every table | Used | A date sorts and plots; `year` is the join between tables and what the checks group by |
| Free-text source fields kept verbatim, their sentinel nulled | Used | Parsing three list notations would be guessing; a documented regex gives the honest subset |
| Names trimmed only of what another column already says (a type suffix, a code prefix) | Used | Nothing else is rewritten: the words stay the source's |
| Friendly re-labelling of the source's values, invented integer levels | Rejected | Values that are neither the source's nor needed |
| A state column on area tables | Rejected | Null or lossy on every multi-state area; derivable from the code where it exists |

## Nulls and flags

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Only measures are nullable (plus a free-text field whose sentinel means "none"); everything else `not null` in the migration | Used | A null always means "the source published no number for this cell" |
| Nothing filled or imputed: no 0 for a suppressed value, no cap for a top-coded one | Used | A published 0 stays 0 and is distinguishable from a null |
| Null where the source writes 0 for a division by zero | Used | A 0 there reads as a wage of $0 |
| Null where the source zero-fills in some eras only | Used | A constant names the first year the value is real |
| Per-measure status or reason columns, a `suppressed` flag, the disclosure code as text | Rejected | They would equal the null pattern on every row. The knowledge base tabulates how to read each pattern |
| A boolean flag where the null pattern alone cannot tell the cause (top-coded against suppressed), or for a row-level fact (`preliminary`) | Used | One flag per row only where the footnote is on every value of the row or on none (measured: 0 mixed rows) |
| A column that is never null in the data declared `not null`, though the source does not promise it | Used | A nullable column that is never null makes every reader handle a case that does not occur; the day it occurs the build fails and the change is a deliberate migration |
| A `preliminary` flag from a release calendar | Rejected | Not in the data; `dd_as_at_date` names the vintage |

## Build and write

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Lazy narwhals frames over DuckDB relations (`scan` in, `collect` out), so the build compiles to SQL | Used | Nothing reaches Python until the write. `scan` verifies a table's exact schema, order included, before any work |
| narwhals typed under pyrefly strict | Used, with one sub-config | Its `Native*` protocols declare `(*args: Any, **kwargs: Any) -> Any`, which strict callable subtyping refuses. `strict-callable-subtyping = false` is scoped to the one module that calls `nw.from_native`; the alternative (`LazyFrame[Any]` narrowed with `match`) lets `Any` flow through the pipeline |
| narwhals in the raw sinks | Rejected | It took a `pl.LazyFrame` in and handed one back; plain polars needs no exception |
| Stage in a temp table, check the stage, then replace, all in one transaction | Used | The build runs once, the checks read what will be written, and a failure leaves the previous rows |
| Replace per period (delete the year, insert it) | Used | Where a period is one source file: memory is bounded by a year, a failed year keeps its rows, a year no longer in raw survives |
| Replace the whole table | Used | Where every upload restates every series: rows kept from an earlier build would mix vintages |
| Skipping a build whose vintage is already written | Rejected | It would stop a rebuild after a code or label change from taking effect |
| An empty build refused | Used | An aborted fetch cannot empty a table |
| Sort by the key before the insert, most selective filter first | Used | 106 MB against 129 MB for one year, and files with near-disjoint key ranges. Not a promised row order |
| Labels left-joined after the row rules | Used | A code without a label keeps its row with a null name, which a check and `not null` then refuse |
| Lineage from the fact rows only: carried through by a row-preserving build, `max` per key by an aggregating one | Used | A label re-upload must not mask the data's vintage, and `dd_sourced_at` is never the build's clock ([ARCHITECTURE.md](ARCHITECTURE.md#clean-tables)) |
| A failed period or table logged, the rest still built, exit 1 | Used | As the fetch does |

## Checks

Plain `assert`s on the staged build, before the write, each one query of offending rows whose first five are printed
with the check's name. Never run Python with `-O`.

| Pattern | Status | Why, and what was observed |
|---|---|---|
| `unique_key` | Used | DuckLake cannot enforce UNIQUE. Catches a join fanning out |
| `labels_found`: only the nullable columns are null | Used | Names the rows before `not null` would only reject them |
| `effective_matches_period`: the dataset's lineage rule against the row's own period | Used | Catches a file stamped under another period's name, or the rule changing in one package only |
| A reconcile against raw (`rows_reconcile`, `values_reconcile`): the build holds exactly the cells raw publishes | Used | It shares the build's own decoding function, so the row rule is written once. It counts non-null values where the source has permanent gaps |
| Assumption checks on raw (`counts_whole`, `one_vintage`, `annual_unadjusted`) | Used | Each guards one assumption the schema bakes in |
| A test pinning every measure column to its raw column, on hand-computed rows | Used | A reconcile cannot see two measures swapped |
| Accounting identities as asserts (parts sum to the total) | Rejected | They hold on recent vintages, not on all history, and one period the source published out of balance would block the whole table. Kept as reference figures in the knowledge base |
| Row-count floors, marker whitelists, cross-checks of a derived level against a second source column | Rejected | Each guards something a cheaper check already catches |
| A post-write scan | Rejected | The stage is what is written |
| An independent rebuild in SQL, and a comparison with the source's own published figures, when a table is first built | Used, by hand | Recorded per dataset in the knowledge base with the figures to re-check after a change |

## Tests

| Pattern | Status | Why |
|---|---|---|
| A real lake hatched from the repo's migrations, seeded once per session and copied per test | Used | The migrations and the constraints are under test with the code |
| Small seed files that each carry their own period's quirks | Used | Every rule has a row that exercises it, and every check a row that fails it |
