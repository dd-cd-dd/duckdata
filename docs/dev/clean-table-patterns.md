# Clean-table patterns: `duckdata.raw` -> `duckdata.data`

The patterns `packages/dd_clean` uses to turn raw tables into analysis-ready ones, and the ones that were built,
sized or weighed and left out. One row per pattern: **Used** is in the code today, **Rejected** was investigated
and dropped, **Not done** is known and deliberately left. Why a particular dataset's tables look the way they do,
with the measurements, is in its knowledge-base `clean_tables.md`
([OEWS](../knowledge-base/bls/oews/clean_tables.md), [CES](../knowledge-base/bls/ces/clean_tables.md),
[QCEW](../knowledge-base/bls/qcew/clean_tables.md), [SAE](../knowledge-base/bls/sae/clean_tables.md)); the lake mechanics are in [lake-patterns.md](lake-patterns.md).

## Shape

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Wide: one row per published cell and period, one typed column per measure | Used | A row is one line of the source's own table, and every column has one unit |
| Long by measure (`measure`, `value`) | Rejected, but for one table | Jobs, dollars, hours and index points share a column and every use needs a pivot. Sized for QCEW: 4x the rows and larger on disk. Used for `oews.series` only, because what `time.series` adds over the OEWS workbooks is the series itself: its `series_id` and a status per value (6,023,970 rows; the 191,336 null values each carry their reason) |
| Long by sub-period (a row per month of a quarterly cell) | Rejected | 3x the rows and 2x the size; the per-period measures repeat or need a second table |
| One table per grain the source publishes (monthly and annual, quarterly and annual) | Used | The coarser grain is not derivable from the finer: annual averages are weighted, rounded or disclosed by their own rules |
| One table per geography level | Used where the key changes | QCEW: one table per area type and grain (V14), although one `area_code` system serves every level: V9's single table with an `area_type` column summed 2026 Q1 employment to 31.1x the nation's unless three columns were filtered; split, `aggregation_level` is the one filter. OEWS: `state_fips`, `metro_code` (with its `area_vintage`) and `nonmetro_code` are different code systems and divisions lie inside metros, so one table each. V7's single OEWS `geo` table summed All Occupations to 462,891,880 jobs in May 2025 (nation + states + metros + nonmetros) against the nation's 155,495,730 unless a `geo_type` was filtered |
| One table per question an analyst asks, so a query with no filter cannot double count | Used for OEWS and SAE; CES in part | V7's `national` held the cross-industry row, every industry level and the ownership slices under one key: All Occupations summed over it is 861,765,440 jobs in May 2025, 5.5x the nation. Split into `national_occupation`, `national_industry` and `national_ownership`; within a table the levels of one hierarchy still nest, behind a level column. CES has a table per question (`monthly`, `annual`, `diffusion`, `collection_rates`), but `ces.monthly` keeps every industry level: its detail overlaps (a level 3-7 table still sums to 3.5x total nonfarm), so a split would only move the `display_level = 2` filter into a table name. SAE: one table per geography and grain, New York City apart from the division it lies in (in the division table it inflated an unfiltered total by 9.8%) |
| A variant that is a separate estimate (seasonal adjustment) as a key column | Used | Paired `_sa` columns double the width, leave rows without a twin and make row-level flags ambiguous |
| The adjusted measure as a column beside its unadjusted twin, where one measure is adjusted and every adjusted value has a twin | Used for SAE | None of the key column's reasons holds there: SAE adjusts employment only, so the pair is one extra column; 0 adjusted values lack an unadjusted twin; `P` and the lineage are per period. A key column would have added 956,628 rows whose seven other measures are null by construction, and made every unfiltered sum count the month twice ([SAE](../knowledge-base/bls/sae/clean_tables.md#decisions)) |
| Every level in one table, marked by a level column, with the totals as rows | Used | Totals cannot be rebuilt from suppressed or overlapping detail. The knowledge base says which levels add up |
| A parent or roll-up column | Used only where exact | A wrong parent is worse than none: OEWS has `sector_code` because it is a function of the code; CES has `supersector_industry_code`, the level-2 parent from `sort_sequence`, because it agrees with the code prefixes on all 845 industries below level 2 and a check holds it to both. SAE's `supersector_code` differs: the 2-digit summing supersector (`10`, `20` -> `15`; `31`, `32` -> `30`; `41`-`43` -> `40`; totals keep `00`, `05`-`08`), never null, where CES's is an 8-character `industry_code`. CES has no immediate parent: the nearest-preceding rule is wrong for at least 30 rows; SAE's division tables have no MSA column because no BLS file gives one (the knowledge base lists OMB's map, checked against the exact sums) |
| The source's derived columns that recompute exactly from the kept ones | Left in raw | QCEW's location quotients and over-the-year changes are 24 of 34 measure columns, 3x the size, and carry placeholders. Derived columns that do not recompute (computed from unrounded data) are kept |
| A derived series that recomputes only over a universe the source does not document, in its own table | Used for SAE | SAE's diffusion indexes rebuild exactly from the adjusted total nonfarm the metro table holds, but only over 387 U.S. MSAs (386 before 2000) with a null-safe average; over all 431 metro areas 15 of 429 months match. A user cannot reproduce them, and they are another grain (universe, span, month), so `sae.diffusion_index` |
| Rows that are fillers, not cells | Dropped | A filler kept as a row of nulls reads as a suppressed cell |
| Dimension or mapping tables in `duckdata.data` | Rejected | Names are inlined beside their codes; the raw label tables stay in `duckdata.raw` |
| Crosswalking classifications across vintages, rebuilding aggregates, filling suppressions, deflating | Not done | Analysis, not cleaning. A year is published as the source classified it |
| Keeping every vintage (a table keyed by `dd_as_at_date`) | Not done | A different, much larger product. DuckLake snapshots hold earlier builds until they are expired |

## Columns

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Codes verbatim, as `<thing>_code` beside `<thing>_name` | Used | Values join back to raw and to the source's documentation unchanged |
| Translating codes to a canonical scheme | Used twice | `oews.series` decodes BLS's `time.series` codes into the workbook tables' (`31--34` -> `31-33`, `611002` -> `611000` owned by `state`, `151252` -> `15-1252`) and keeps `industry_code` beside them, so it joins the workbook tables, whose codes are the workbook's own and match `duckdata.data.bls.qcew` (`31-33`, an ownership column). Every rule leaves an unknown code null, for `labels_found` to refuse. CES `naics_code` translates BLS's NAICS text into that form where it is one code and is null by design otherwise (a list, a `part` code), so nothing refuses an unknown shape there; `naics_code_unique` and a hand-row test guard it |
| Level columns derived by lookup from the one column that states the level; a level the source publishes is kept verbatim | Used | Code length or shape does not give the level in general. A code outside the mapping gets no level and fails the build rather than a guess |
| A level derived from the shape of the code, where no column states it in every year | Used for OEWS and SAE | OEWS `industry_level` (`sector`, `naics3`-`naics6`): the workbook's `i_group` exists only from May 2017. Measured on May 2025: equal to `i_group` on every national industry but the 6 also listed as `4-digit`, which shape files as `naics3`. SAE states no level at all: a hand-kept map for its 27 codes that shape cannot level, shape for the rest |
| Self-describing measure names, with unit, base year and group in the name (`hourly_median_wage`, `..._index_2007`, `production_...`) | Used | Spelled once, read forever. A rebase then has to be a rename, not a silent reinterpretation |
| Whole units as `Int64` for whatever the source prints in thousands | Used | "In thousands" is the trap every user falls into once, and whole units make identities exact. Guarded by a check that no value has a fraction left |
| One integer and one float dtype (`Int64`, `Float64`), not the narrowest that fits | Used | No cast from raw, and no migration the day a value outgrows it or cents appear |
| A `date` for a sub-annual period, plus `year` on every table | Used | A date sorts and plots; `year` is the join between tables and what the checks group by |
| Free-text source fields kept verbatim, their sentinel nulled | Used | Parsing three list notations would be guessing; a documented regex gives the honest subset |
| Names trimmed only of what another column already says (a type suffix, a code prefix) | Used | Nothing else is rewritten: the words stay the source's |
| Friendly re-labelling of values the source already spells out, invented integer levels | Rejected | Values that are neither the source's nor needed |
| A `Literal` text label for a code that means nothing on its own (`own_code` `2` -> `state`, footnote `5` -> `top_coded`, an industry's level -> `naics3`) | Used | Self-describing where the source's value is a bare digit or absent. It replaced V7's integer `occupation_level`, where the total and the major groups were both 0 |
| A vintage label column (`methodology_code`, `area_vintage`) from a hand-kept year map | Used | Rows of one code are one consistent panel. The map holds only the years a person has checked against the release notes: a later year gets a null label and `labels_found` refuses it, so a new method is never silently labelled as the last one. QCEW carries none: its metro delineation is a rule on `year` alone, measured on every file of 1990-2026, and is documented as a query ([metro delineations](../knowledge-base/bls/qcew/methodology_and_comparability.md#metro-delineations)), which kept V14 unchanged; a delineation BLS adds later is caught only by re-measuring the code counts there |
| A state column on area tables | Rejected where lossy | Null or lossy on every multi-state area (an OEWS metro's `prim_state` names one state). Carried only where it is exact and every row has one: OEWS `nonmetro.state_fips`, the first two digits of the code |

## Nulls and flags

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Only measures are nullable (plus a free-text field whose sentinel means "none"); everything else `not null` in the migration | Used | A null always means "the source published no number for this cell". CES adds derived parent and code columns null where no single value exists (`supersector_industry_code` / `supersector_industry_name` on levels 0-1, `naics_code` for a list or `part` code) |
| Nothing filled or imputed: no 0 for a suppressed value, no cap for a top-coded one | Used | A published 0 stays 0 and is distinguishable from a null |
| Null where the source writes 0 for a division by zero | Used | A 0 there reads as a wage of $0 |
| Null where the source zero-fills in some eras only | Used | A constant names the first year the value is real |
| Null where the source publishes a partial-period aggregate unmarked beside full ones; no count column | Used for SAE | 40 `M13` values average 9 or 11 months. A `months_in_average` column would be wrong on the row: the same row's employment covers 12 months, so the count differs between measures of one row |
| Per-measure status or reason columns, a `suppressed` flag, the disclosure code as text | Rejected | They would equal the null pattern on every row. The knowledge base tabulates how to read each pattern |
| A boolean flag where the null pattern alone cannot tell the cause (top-coded against suppressed), or for a row-level fact (`preliminary`) | Used | One flag per row only where the footnote is on every value of the row or on none (measured: 0 mixed rows) |
| A column that is never null in the data declared `not null`, though the source does not promise it | Used | A nullable column that is never null makes every reader handle a case that does not occur; the day it occurs the build fails and the change is a deliberate migration |
| A `preliminary` flag from a release calendar | Rejected | Not in the data; `dd_as_at_date` names the vintage. QCEW derives its `preliminary` from which files raw holds instead (`year >=` the latest quarterly file's year: a year is final once a later year's file exists) |

## Build and write

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Lazy narwhals frames over DuckDB relations (`scan` in, `collect` out), so the build compiles to SQL | Used by `dd-clean bls describe` only (by the CES builds until V12, the QCEW builds until V14) | Nothing reaches Python until the write. `scan` verifies a table's exact schema, order included, before any work |
| Lazy polars over the rows DuckDB reads (`dd_clean._polars.read`: projection and filter run in the DuckLake scan, an Arrow C stream into polars), DuckDB as IO only | Used for OEWS, CES, SAE and QCEW | Every rule is a polars expression. The rows are materialised, not batched, as every build joins or groups them whole: `data_1_alldata`'s 6,023,970 rows x 7 columns read in 0.5 s into 317 MB at 0.96 GB peak RSS, 2.0 GB with `series`'s 6 columns beside them; a year of metro rows (150,023) peaks at 0.23 GB. CES (from V12): `ces.monthly` reads its 8,069,884 observations in four year bands (next row) |
| Reading one table's rows in year bands to bound memory | Used for CES (`ces.monthly`) | Each band is read, merged and collected before the next, and the checks reduce each band to its offending rows the same way. The build of `ces.monthly` with its checks peaks at 2.0-2.2 GB RSS in about 4 s against 4.0-4.4 GB for one read; the largest band is 2,842,930 rows x 8 columns (2016 on). The small CES tables read once: four reads cost 45 MB more |
| narwhals typed under pyrefly strict | Used, with one sub-config | Its `Native*` protocols declare `(*args: Any, **kwargs: Any) -> Any`, which strict callable subtyping refuses. `strict-callable-subtyping = false` is scoped to the one module that calls `nw.from_native`; the alternative (`LazyFrame[Any]` narrowed with `match`) lets `Any` flow through the pipeline |
| narwhals in the raw sinks | Rejected | It took a `pl.LazyFrame` in and handed one back; plain polars needs no exception |
| Stage in a temp table, check the stage, then replace, all in one transaction | Used by no build now (CES until V12, QCEW until V14) | The build runs once, the checks read what will be written, and a failure leaves the previous rows |
| Collect the polars frame once, check it, then replace in one transaction (`dd_clean._polars.replace`) | Used for OEWS, CES and QCEW | The same guarantees without a stage in DuckDB: the checks read the frame that is written |
| Read a whole table's raw rows once, pivot and check them a slice of years at a time, write the table whole | Used for SAE | A pivot peaks at about 1 KB per row it builds. `sae_bands` slices of about 150,000 observations with DuckDB's default threads: peak RSS 2.8-3.2 GB on `sae.metro_monthly` (4,353,969 rows), 3.3 GB for all nine tables in 19 s, against 4.19 GB and 4.5 GB pivoting whole tables |
| Replace per period (delete the year, insert it) | Used | Where a period is one source file: memory is bounded by a year, a failed year keeps its rows, a year no longer in raw survives. QCEW replaces a quarter of a yearly file at a time: a year of county rows read and sorted at once peaked at 8.0 GB RSS, a quarter at 2.5 GB |
| Settle what depends on other periods after a table's periods are written (`settle_qcew`) | Used for QCEW | A per-period build stamps `preliminary` as of its own run, so a run that builds one year or one table would leave other periods stale; the settle step resets it on every table and deletes the periods raw no longer holds, in one transaction (re-flagging a whole QCEW year: 8.4 s, 2.6 GB) |
| Sort the narrow decoded frame, then left-join the names (`maintain_order='left'`), each name decoded once per title | Used for QCEW | Sorting the 25 built columns of a county quarter cost 0.9 GB more than sorting before the joins; the collect peak fell from 3.3 to 2.9 GB |
| The polars streaming engine, `replace_strict` lookups instead of title joins, `arg_sort` plus gather, DuckDB allocator settings | Rejected | Measured on a QCEW county quarter: no lower peak, or worse (`arg_sort` per column: 5.5 GB). DuckDB's parquet write of a period (1.9 GB) is the rest of the peak; `threads=8` on the lake connection cut its transient peak from 2.76 to 2.21 GB at the same speed but belongs to `duckdata.open_lake`, so is not done |
| Replace the whole table | Used | Where every upload restates every series: rows kept from an earlier build would mix vintages |
| Skipping a build whose vintage is already written | Rejected | It would stop a rebuild after a code or label change from taking effect |
| An empty build refused | Used | An aborted fetch cannot empty a table |
| Every read of one build, its checks' re-reads of raw included, at one lake snapshot (DuckLake `at (version => n)`) | Used for CES | A build that reads in bands, or whose checks re-read raw, otherwise straddles any commit made meanwhile: unpinned, a fetch committed between two band reads wrote `ces.monthly` from two uploads with every check passing, since each check re-read raw at its own, later snapshot |
| Pinning the snapshot by holding a read transaction open | Rejected | On the SQLite catalog the open transaction made another connection's commit fail with `database is locked` |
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
| A reconcile against raw (`rows_reconcile`, `values_reconcile`): the build holds exactly the cells raw publishes | Used | It shares the build's own decoding function, so the row rule is written once. It counts non-null values where the source has permanent gaps. QCEW's restates its filler rule as a DuckDB predicate in the lake scan, a second formulation of the build's polars rule |
| Assumption checks on raw (`counts_whole`, `one_vintage`, `annual_unadjusted`, `single_period`, `fixed_adjustment`, `footnote_b_scoped`, `preliminary_whole_row`) | Used | Each guards one assumption the schema bakes in |
| `known_data_types`: every source code (CES data type) is one some table takes or one named as left in raw | Used for CES | A code the source adds would otherwise reach no table and no error. The predicate runs in DuckDB, so only unknown rows cross |
| `value_matches_status`: a value is null exactly when its status says it was not published | Used (`oews.series`) | Keeps the long table's status column and its nulls from disagreeing |
| A test pinning every measure column to its raw column, on hand-computed rows | Used | A reconcile cannot see two measures swapped |
| Accounting identities as asserts (parts sum to the total) | Rejected | They hold on recent vintages, not on all history, and one period the source published out of balance would block the whole table. Kept as reference figures in the knowledge base |
| Row-count floors, marker whitelists, cross-checks of a derived level against a second source column | Rejected | Each guards something a cheaper check already catches |
| A post-write scan | Rejected | The stage is what is written |
| A row count after the insert, inside the transaction (`dd_clean._polars.replace`) | Used | DuckDB's inserted count catches a short stream; the count of rows passing the delete's `where` catches a row (another year's) that would land beside rows it never deleted |
| An independent rebuild in SQL, and a comparison with the source's own published figures, when a table is first built | Used, by hand | Recorded per dataset in the knowledge base with the figures to re-check after a change |

## Tests

| Pattern | Status | Why |
|---|---|---|
| A real lake hatched from the repo's migrations, seeded once per session and copied per test | Used | The migrations and the constraints are under test with the code |
| Small seed files that each carry their own period's quirks | Used | Every rule has a row that exercises it, and every check a row that fails it |
