# CES clean tables: how they are derived

Why `lake.data.bls.ces` is four tables, the rules that turn a raw observation into a cell of one, and how to read
them without double counting. Column by column they are in the [clean data dictionary](ces_clean_data_dictionary.md);
the codes in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md), what the measures mean and how BLS
revises them in [methodology_and_comparability.md](methodology_and_comparability.md). The build is
`dd_clean/bls/_ces.py`, the DDL `incubator/V12__data_bls_ces_by_question.sql`; the patterns shared with every other
clean table are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md).

The lens is one table per question an analyst asks. Counts were measured on 2026-11-15 on a lake holding one raw
vintage, `dd_as_at_date` 2026-11-10 13:30 UTC: the Real Earnings upload for October 2026, 8,404,025 observations on
22,049 series. It differs from the Employment Situation upload four days earlier only by the 296 October 2026
real-earnings values. Tables are written `ces.<table>` for short (`ces.monthly` is `lake.data.bls.ces.monthly`); a raw
table is `lake.raw.bls.ces.<table>`, and a `ce.` name (`ce.industry`) is BLS's file. S and U are BLS's seasonal codes
(adjusted, not adjusted).

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows | Rows, latest period | Columns |
|---|---|---|---|---:|---:|---:|
| `monthly` | An industry's jobs, hours and earnings, month by month (Employment Situation tables B-1 to B-8, the Real Earnings release) | `(date, industry_code, seasonally_adjusted)` | `data_0_allcesseries`: the 27 measure data types, `M01`-`M12` | 808,868 | 350 (2026-10); 1,692 (2026-09) | 41 |
| `annual` | An industry's annual averages as BLS publishes them | `(year, industry_code)` | the same 27 data types, `M13` | 33,152 | 850 (2025) | 40 |
| `diffusion` | How broad-based job growth is | `(date, industry_code)` | data types 21, 22, 23, 24 | 860 | 2 (2026-10) | 12 |
| `collection_rates` | How complete the sample behind a month's estimate was | `(date)` | series `CEU00000000C1`-`C3`, `CEU05000000RR`, `M01`-`M12` | 550 | 1 (2026-10) | 9 |

`monthly` spans 1,054 months, 1939-01 to 2026-10: 405,669 unadjusted rows over 850 industries and 403,199 adjusted
over 842. `annual` spans 1939 to 2025 (850 industries), `diffusion` 1991-01 to 2026-10 (two indexes), and
`collection_rates` 1981-01 to 2026-10. Every table is replaced whole by each build and so holds one vintage.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Tables | **Four, one per question**; `monthly` keeps every industry level and both adjustments | The question is per industry: every query names an `industry_code`. Splitting by level does not make detail additive: levels 3-7 overlap (alternative aggregates beside their parts, section 6), so a "detail" table still sums to 559,584,000 jobs for 2026-09 adjusted (3.5x total nonfarm), and an adjusted-only table to 1,286,934,000 (8.1x). The one additive slice is `display_level = 2` within one adjustment; a split would only move that filter into a table name and make one BLS hierarchy three tables |
| A second grain | **`annual`, BLS's annual averages (`M13`)**, beside `monthly` | Monthly cannot reproduce them: annual hours are employment-weighted and annual earnings hours-weighted, so a simple mean of twelve months misses by up to 2.73 hours and $118.87 a week. `M13` in `monthly` would make a thirteenth month |
| Diffusion indexes and survey rates | **Tables of their own**, `diffusion` (wide by span) and `collection_rates` (one row a month) | The release publishes them and no table can recompute them: BLS computes the indexes over its own list of 4-digit industries, not in the lake, and the rates describe the survey, not the industry their series are filed under. As `monthly` columns they would be null on 848 of 850 industries |
| Shape | **Wide: one typed column per measure** | A row is one line of a BLS table. A long table would put jobs, hours, dollars, 1982-84 dollars and two index bases in one `value` column |
| Seasonal adjustment | **A key column, `seasonally_adjusted`**, not paired `_sa` columns | The two are separate estimates. Paired columns double the width to 54 measures, leave 2,472 unadjusted rows without an adjusted twin (8 industries are unadjusted only) and 2 adjusted rows without an unadjusted one (`90919999` starts two months earlier adjusted), and make `preliminary` and the lineage ambiguous |
| Which measures | **All 27 per-industry monthly data types** | The aggregates and indexes look derivable and are not: BLS computes them from unrounded estimates, so `aggregate_weekly_hours` differs from `employment x avg_weekly_hours` by up to 0.15% (0.45% for production employees). Monthly `avg_weekly_earnings` does recompute (section 6) and is kept because it is the figure people quote and the annual one does not |
| Units | **Whole units, `bigint`, for everything BLS publishes in thousands**: three employment columns in jobs, four aggregate-hours columns in hours, two payroll columns in dollars | "In thousands" is the trap every CES user falls into once (`159293.0` read as jobs), and `oews.*` stores jobs. The conversion is exact: no value of the nine data types has more than one decimal. The largest, 179,389,054,000 dollars a week, needs 64 bits |
| Month | **`date`, the first of the month, plus `year`** | A date sorts, plots and takes interval arithmetic. `year` is redundant and kept: it is the column every `lake.data.bls` table shares, the join to `annual` and `oews.*`, and what the reconcile check groups by. No `month` column: `month(date)` |
| Measure names | **Self-describing, with base year and employee group** (`aggregate_weekly_hours_index_2007`, `production_avg_hourly_earnings`) | No prefix is all employees, the headline group, which also matches `oews.*.employment`. The twelve `production_` columns are the twelve all-employee hours and earnings columns in the same order. The all-employee indexes are 2007 = 100 and the production ones 2002 = 100: a rebase by BLS must be a rename, not a silent reinterpretation |
| Names shared with OEWS and QCEW | **`display_level`, `naics_text` and a new `naics_code`** (V8 had `industry_level` and a free-text `naics_code`) | In `oews.*` and `qcew.*`, `industry_level` is text (`sector`, `naics3`), and OEWS's `naics_code` is the 6-character workbook form (`336400`, `31-33`); QCEW's `industry_code` is the same unpadded (`3364`). CES's integer indentation and free text (`3364`, `3361,2,3`) under those names would make a cross-dataset filter or join silently empty. `display_level` is BLS's own name. `industry_code` stays CES's 8-digit code: it is not QCEW's `industry_code` |
| Parent column | **`supersector_industry_code`: the level-2 parent, an 8-character `industry_code`**, with `supersector_industry_name`; null on the 5 industries at levels 0-1 | The 2-character code prefix (V8's `supersector_code`) is not a roll-up: manufacturing and trade, transportation and utilities split into prefixes 31, 32 and 41-44, so `group by supersector_name` gave 'Manufacturing' one row (12,662,000) beside 'Durable Goods' 129 rows (31,573,000). The level-2 parent is a real parent, as OEWS's `sector_code` is. Levels 0-1 contain several supersectors, so they get a null, not a made-up self-parent. No immediate parent: the nearest-preceding-lower-level rule is wrong for at least 30 rows ([identifiers](identifiers_and_crosswalks.md#display_level-and-sort_sequence)) |
| `naics_code` | **The OEWS workbook form, only where BLS's text is one code**; 706 of 850 industries | A list (`3361,2,3`) or a `part` code has no single code, and a parser would be guessing. One industry per code, so a join cannot fan out |
| Latest data | **No separate table or view: `where preliminary` is the latest release** | Footnote `P` is on exactly the two months the latest release estimates for the first or second time, on every observation of a row or none (0 mixed of 2,042 rows). `where preliminary` returns them in the layout of BLS's B tables. A `max(date)` filter is wrong (section 6), and a one-row-per-industry "latest value" view would mix months within a row: October employment beside September hours on 212 rows |
| Flags | **`preliminary`** (`monthly`, `diffusion`), **`real_earnings_omit_october`** (`annual`) | One flag per row is exact: each footnote is on all of a row's observations or none. `B` marks the 2025 annual real earnings as 11-month averages; without a column a 2024-to-2025 comparison silently mixes definitions |
| `annual.seasonally_adjusted` | **Kept, always false** | `M13` exists only on unadjusted series. Without it, `ces.monthly join ces.annual using (industry_code, year)` fans out over both adjustments: 20,304 rows for 2025. With it, `using (industry_code, year, seasonally_adjusted)` returns the 12 unadjusted months, 10,200 rows |
| Series footnote `I` (adjusted independently) | **Not a column** | It varies by measure within 548 of the 842 adjusted industries, so it is neither a row property nor one column. It stays in `lake.raw.bls.ces.series.footnote_codes` |
| History | **None: a build replaces the whole table** | Unlike OEWS. Every CES upload restates every series (monthly revisions, concurrent seasonal adjustment, the February benchmark), so rows kept from an earlier build would mix vintages inside one series |
| Grain of a build | **The whole table in one transaction; `monthly` read in four year bands; every read at one lake snapshot** | The bands (1939-1989, 1990-2005, 2006-2015, 2016 on; the largest 2,842,930 observations) bound memory: `monthly` with its checks peaks at 2.0-2.2 GB RSS in about 4 s, against 4.0-4.4 GB read whole. The snapshot (section 5) keeps a fetch committed meanwhile out of the table |

## 2. Which raw row lands in which table

Every raw observation lands in at most one table, and the 8,404,025 account exactly:

| Raw rows (data type, period) | Table | Rows | Values |
|---|---|---:|---:|
| 27 measure types, `M01`-`M12` | `monthly`, one cell per observation | 8,069,884 | 8,065,984; 3,900 null (October 2025 real earnings, footnote `A`) |
| 27 measure types, `M13` | `annual` | 323,713 | 323,713 |
| 21, 22, 23 (S series), 24 (U series) | `diffusion` | 3,440 | 3,440 |
| C1, C2, C3 (`CEU00000000`), RR (`CEU05000000`), `M01`-`M12` | `collection_rates` | 1,852 | 1,850; 2 null (C1 2025-10, C2 2025-09, footnote `A`) |
| 19, 20, 25, 26, 36, 37 (`CES_RAW_ONLY`) | none: they recompute (section 7) | 4,988 | |
| C1, C2, C3, RR, `M13` | none: outside every grain (section 7) | 148 | |
| **Total** | | **8,404,025** | |

The 27 measure types (`CES_MEASURES`, in column order) are 01, 10, 06; 02, 04, 03, 15, 11, 13, 12, 56, 58, 57, 16, 17;
07, 09, 08, 33, 30, 32, 31, 81, 83, 82, 34, 35. A `monthly` row exists for each raw (seasonal code, industry, month)
with an employment (01) observation, and every other measure observation has one (0 orphans), so a row is "BLS
published this industry this month". An `annual` row is one (industry, year) with an `M13` observation. `diffusion`
takes 21-23 only from S series and 24 only from U series; `collection_rates` takes C1-C3 only from `CEU00000000` and RR
only from `CEU05000000`. Anything else under those data types fails `fixed_adjustment`, since neither table has a
column for it to land in. A data type outside the 41 known fails `known_data_types`.

## 3. Rules column by column

Where a column is not BLS's value as published. Each rule was checked on every row of this vintage.

| Output | Rule |
|---|---|
| `industry_code`, `seasonally_adjusted`, the data type | Sliced from `series_id` (`CE` + S/U + 8 characters + 2), so `ce.series` is never read. `S` is true, `U` false; any other letter gives a null that `labels_found` refuses |
| `date` | The first day of month `period` of `year`. A period that is not `M01`-`M12` (`M13` aside, which only `annual` reads) fails the date parse and the build |
| Counts (`CES_COUNTS`: `employment`, `women_employment`, `production_employment`, the six `aggregate_` hours and payroll columns) | `round(value x 1000)` as `bigint`. The round is needed: in binary floating point `515.3 x 1000` is `515299.99999999994` |
| Other measures | `value` as published, `double` |
| `industry_name`, `display_level` | `ce.industry`, left-joined on `industry_code` after the pivot (850 rows; an unknown code keeps its row with a null name, for `labels_found` to refuse) |
| `supersector_industry_code`, `supersector_industry_name` | The last `display_level = 2` row at or before the industry in `ce.industry.sort_sequence` (the industry itself on a level-2 row), and its name; null on levels 0-1. It maps the 845 industries at levels 2-7 to the 11 supersectors: `30000000` takes the codes prefixed 30-32 (206 industries), `40000000` those prefixed 40-44 (186), every other supersector its own prefix (22, 52, 27, 64, 102, 72, 45, 48, 21 industries) |
| `naics_code` | From BLS's text: a 2-digit code as written (`23`); a plain 3- to 6-digit code right-padded with `0` to 6 characters (`3364` -> `336400`, `56132` -> `561320`, `236118` as is); `31-33`, `44-45`, `48-49` for manufacturing (`30000000`), retail trade (`42000000`) and transportation and warehousing (`43000000`), where BLS prints `-`. Null otherwise: 110 lists and `part` codes, 34 other `-` |
| `naics_text` | BLS's text verbatim; its sentinel `-` (37 industries: the aggregates above NAICS sectors, the three sectors above and all 21 government industries) becomes null |
| `preliminary` | `P` is in the comma-separated `footnote_codes` of the row's observations (membership, not equality: one raw value is `E,F`) |
| `annual.seasonally_adjusted` | From the series code, as in `monthly`; `annual_unadjusted` makes it always false |
| `real_earnings_omit_october` | `B` is in the `footnote_codes` of the row's real-earnings observations (data types 12, 13, 31, 32; all of them or none). True on 550 rows, all of 2025: every 2025 row with a real-earnings value |
| `diffusion_index_*` | 21, 22, 23 (S) and 24 (U) as published, percent |
| `collection_rates` columns | `CEU00000000C1`, `C2`, `C3` and `CEU05000000RR` as published, percent. No industry column: the rates describe the survey |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` of the row's raw observations, `max` per key. A row's observations share a period and so a `dd_effective_date` (the first of the month after `date`; January 1 of `year` + 1 in `annual`); `one_vintage` holds them to one upload, so the other two `max` pick among equals. `ce.industry` contributes none: a label re-upload must not mask the values' vintage |

## 4. Metadata flow and null policy

| Metadata | Where it goes |
|---|---|
| Industry names, level, NAICS text | Joined from `ce.industry`; `supersector_*` and `naics_code` derived on its 850 rows first (section 3). `ce.supersector` (the 2-character prefixes) is not used |
| Data types | Columns, through `CES_MEASURES`, `CES_DIFFUSION` (data type and seasonal code) and `CES_RATES` (series) |
| Footnote `P` | `preliminary` (`monthly`, `diffusion`) |
| Footnote `A` | Dropped: it is exactly the null values (October 2025 real earnings, two rates) |
| Footnote `B` | `annual.real_earnings_omit_october` |
| Footnotes `D`, `E`, `F` | Only on the rate series (8 monthly values, 2 annual averages): notes on named cells, in the [data dictionary](ces_clean_data_dictionary.md) |
| Series footnote `I` | Not carried (section 1) |
| `publishing_status`, `sort_sequence` (used only to derive `supersector_industry_code`), `selectable`, `series_title`, `begin_*` / `end_*`, `ce.period`, `ce.seasonal`, `ce.datatype` | Stay in `lake.raw.bls.ces`: the null pattern shows what is published, and the rest is constant or derivable |
| `series_id` | Not stored: `'CE' \|\| (case when seasonally_adjusted then 'S' else 'U' end) \|\| industry_code \|\| <data type>` |

- **Nullable: the measures other than `employment`, `supersector_industry_code` /
  `supersector_industry_name` (levels 0-1), `naics_code` and `naics_text`** (`CES_NULLABLE`) in `monthly` and
  `annual`; the four rates in `collection_rates`; nothing in `diffusion`. A null measure always means "BLS published no number for this
  industry, period and measure". Nothing is filled or imputed. CES has no disclosure suppression.
- **Everything else is NOT NULL**, declared in V12 and enforced by DuckLake.
- **`employment` and the four diffusion spans are NOT NULL** although BLS does not promise them: every one of the
  808,868 monthly and 33,152 annual rows since 1939 has employment (October 2025 included), and every diffusion row
  all four spans. If BLS ever publishes a row without one, `labels_found` fails the write and names the rows, the
  previous table stays, and making the column nullable is a deliberate migration.

A null in `monthly`, by cause (non-null rows of 808,868):

| Columns | Non-null rows | Why the rest are null |
|---|---:|---|
| `employment` | 808,868 | Never null |
| `women_employment` | 572,180 | Published for 608 of 850 industries, from 1959 at the earliest |
| `production_employment` and the nine other `production_` hours, earnings, aggregate and index columns | 400,788 | Published for 426 private industries; none for government, total nonfarm or service-providing |
| `production_real_avg_hourly_earnings`, `production_real_avg_weekly_earnings` | 396,312 | As above, from 1964; never for October 2025 |
| The nine all-employee hours, earnings, aggregate and index columns | 271,282 | Published for 549 private industries, from March 2006 |
| `real_avg_hourly_earnings`, `real_avg_weekly_earnings` | 270,184 | As above; never for October 2025 |
| `avg_weekly_overtime_hours`, `avg_hourly_earnings_excl_overtime`, `aggregate_weekly_overtime_hours` | 35,080 | Manufacturing only (71 industries), from March 2006 |
| The three `production_` overtime columns | 47,142 | Manufacturing only (48 industries), from 1956 |
| `naics_text` | 743,788 | 37 industries have no NAICS code (`-`) |
| `naics_code` | 656,630 | 144 industries have a list, a `part` code or `-` (152,238 rows) |
| `supersector_industry_code`, `supersector_industry_name` | 798,328 | The 5 industries at levels 0-1 (10,540 rows) |

`ce.industry.publishing_status` predicts which measures an industry has exactly
([identifiers](identifiers_and_crosswalks.md#publishing_status)). In the newest month a null can also mean "not yet
published" (section 6). The October 2025 real-earnings nulls (3,900 observations after the 2025 lapse in
appropriations) are permanent, and are why the reconcile counts non-null values, not rows. In `annual`,
`supersector_industry_code` is null on 435 rows, `naics_code` on 6,334, `naics_text` on 2,680.

## 5. What a build guarantees

A build replaces the whole table in one transaction; an empty build is refused, so an aborted fetch cannot empty a
table. `build_ces` takes the lake snapshot once and reads every year band and `ce.industry` at it (DuckLake
`at (version => n)`), and returns it as `CesBuild.version`; `write_ces` collects the lazy build once, runs
`ces_checks` on the frame, re-reading raw at that same snapshot, then replaces the table. Unpinned, a fetch another
process committed between two band reads wrote `monthly` from two uploads with every check passing (each check
re-read raw at its own, later snapshot). Holding a read transaction open instead is no pin on the SQLite catalog: it
made the other connection's commit fail with `database is locked`.

Checks, in the order they run; each names its first offending rows:

| Check | Tables | What it guards |
|---|---|---|
| `unique_key` | all | a join fanning out (a duplicate code in `ce.industry`); two year bands overlapping |
| `fixed_adjustment` (raw) | diffusion, collection_rates | 21-23 only S, 24 only U; C1-C3 only on `CEU00000000`, RR only on `CEU05000000`. It runs before `values_reconcile`, which would otherwise report a stray series only as a count |
| `known_data_types` (raw) | all | every raw data type is one a table takes or one of the six `CES_RAW_ONLY`: a type BLS adds would otherwise reach no table and no error |
| `labels_found` | all | only the `CES_NULLABLE` columns are null: an unknown industry or seasonal code, a row without `employment` or a diffusion span |
| `supersector_parent` | monthly, annual | `supersector_industry_code` is one of the 11 `CES_SUPERSECTORS` on every row at levels 2-7 and the one its code prefix names (`30000000` for 30-32, `40000000` for 40-44, else its own), and is null with its name on levels 0-1: a new level-2 row or a re-sorted `ce.industry` fails it |
| `naics_code_unique` | monthly, annual | at most one `industry_code` per non-null `naics_code`, so a join to OEWS cannot fan out |
| `effective_matches_period` | all | `dd_effective_date` is the first of the month after `date`; January 1 of `year` + 1 in `annual` |
| `values_reconcile` (raw) | all | per `year`, the frame's non-null cells equal raw's non-null values of the table's data types and periods (8,065,984 monthly, 323,713 annual, 3,440 diffusion, 1,850 rates): two observations in one cell, or one the pivot dropped. Raw is counted in one read, not in the build's bands, so a year no band reads fails |
| `counts_whole` (raw) | monthly, annual | no raw value of the nine thousands data types has a fraction left after x 1,000 (tolerance 0.001) |
| `one_vintage` (raw) | all | one `dd_as_at_date` and `dd_sourced_at` across the table's raw observations and the built rows |
| `annual_unadjusted` (raw) | annual | no `M13` on a series whose code is not U, so `seasonally_adjusted` is always false |
| `footnote_b_scoped` (raw) | annual | `B` only on `M13` of types 12, 13, 31, 32, and on all or none of a row's such observations |
| `preliminary_whole_row` (raw) | monthly, diffusion | `P` on all or none of a row's observations |

`values_reconcile` counts cells, so it cannot see a value in the wrong column: tests pin every measure column to its
data type on hand-computed rows, and `naics_code` and `supersector_industry_code` on hand rows (`3364` -> `336400`,
`56132` -> `561320`, `236118`, `23`, `31-33`, `44-45`, lists and `part` codes null; `31336100` -> `30000000`, `41423000` ->
`40000000`, `05000000` -> null). No accounting identity is asserted: one month BLS published out of balance would
block the whole table (section 8 lists them as figures instead).

Correctness of the written tables, checked by hand on this vintage: an independent rebuild in plain DuckDB SQL from
`lake.raw.bls.ces` (its own pivot, parent and NAICS rules) equals all four tables row for row and cell for cell
(808,868 x 41, 33,152 x 40, 860 x 12 and 550 x 9 cells, none missing, none extra), and every figure of section 8
equals BLS's published tables or its public API.

## 6. Querying the tables

### The latest data

One query per table returns the latest release:

| Query | Returns |
|---|---|
| `select * from lake.data.bls.ces.monthly where preliminary` | 2,042 rows: all 1,692 of 2026-09 and the 350 of 2026-10 (175 industries x 2 adjustments), the release's 23,858 new measure cells. Add `and seasonally_adjusted and display_level <= 2` for the 16 headline rows a month |
| `select * from lake.data.bls.ces.annual where year = (select max(year) from lake.data.bls.ces.annual)` | 850 rows, 2025. 2026 has no annual average until the January 2027 release |
| `select * from lake.data.bls.ces.diffusion where preliminary` | 4 rows: 2026-09 and 2026-10, total private and manufacturing |
| `select * from lake.data.bls.ces.collection_rates order by date desc limit 3` | 2026-10 (C1 59.7), 2026-09 (C1 53.1, C2 86.5), 2026-08 (all four): each closing ends a month after the one before |

The latest month is not complete. 2026-10 has 175 industries per adjustment (all 119 at levels 0-4, 54 at level 5,
2 at level 6, none at level 7) against all 850 for 2026-09, because detailed industries are first published a month
late. Within those, `avg_hourly_earnings` is on 76 rows and `real_avg_hourly_earnings` on 76 (on none until the Real
Earnings release, four days after the Employment Situation). So `where date = (select max(date) ...)` keeps a fifth
of the industries, and a per-industry latest value needs its own month:

```sql
select industry_code, seasonally_adjusted,
       max(date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings_date,
       max_by(avg_hourly_earnings, date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings
from lake.data.bls.ces.monthly where preliminary group by all
```

Of its 1,692 (industry, adjustment) pairs, hourly earnings end in 2026-10 for 76, in 2026-09 for 1,022 and are
absent for 594. Without the date column `05000000` adjusted reads 38.00 (October) beside `60561320` adjusted 27.34
(September) with nothing to tell them apart.

### What adds up

A total is always a row: `industry_code = '00000000'` is total nonfarm, `'05000000'` total private. Filter one
adjustment and one level before adding.

| Sum | Against | Result |
|---|---|---|
| `monthly`, 2026-10, no filter | total nonfarm adjusted 159,293,000 | 2,185,083,300 over 350 rows (13.7x); 2026-09: 2,580,173,000 over 1,692 rows (16.2x) |
| `monthly`, `seasonally_adjusted and display_level = 2` (the 11 supersectors) | total nonfarm, same month and adjustment | Exact in all 2,108 (month, adjustment) groups since 1939-01 |
| `monthly`, 2026-09 adjusted, by `display_level` | 159,128,000 | 0: 159,128,000; 1: 409,094,000 (four overlapping aggregates); 2: 159,128,000; 3: 141,943,900; 4: 164,789,100; 5: 138,458,300; 6: 72,991,700; 7: 41,401,000 |
| `monthly`, 2026-09 adjusted, `group by supersector_industry_code` | each supersector's own row | The whole subtree: 65000000 sums to 140,802,400 against 28,005,000, 60000000 to 99,703,500 against 22,534,000 |
| `monthly`, both adjustments | | Two estimates of the same jobs. Unadjusted total nonfarm rose 1,023,000 from 2026-09 to 2026-10; the published adjusted change is +165,000 |
| `annual`, 2025, no filter | 158,457,000 | 1,285,440,600 over 850 rows (8.1x) |
| `annual`, `display_level = 2` | total nonfarm | Exact in 31 of 87 years, off by up to 3,000 in the others (2025: 158,458,000): each annual average is rounded on its own |
| `diffusion` | | No additive measure: percentages of industries. Manufacturing's industries are also in total private's: never average the two rows |

Exact in employment in all 2,108 (month, adjustment) groups: `00` = `05` + `90`, `05` = `06` + `08`, `07` = `08` +
`90`, `06` = `10` + `20` + `30`, `30` = `31` + `32` (the industries `<NN>000000`). Below level 2, parts rounded to
100 jobs do not add to totals rounded to 1,000: `40000000` against `41420000` + `42000000` + `43000000` +
`44220000` is off in 996 of 1,316 groups, by up to 500, so any identity there needs a 500-job tolerance.

### Joins

| From | To | On |
|---|---|---|
| `monthly` | `annual` | `using (industry_code, year, seasonally_adjusted)`: the 12 unadjusted months (10,200 rows for 2025) |
| `monthly` | `diffusion` | `(date, industry_code)`, for `05000000` and `30000000` |
| `monthly`, `annual` | `oews.national_industry` | `naics_code` and `year`, OEWS `occupation_code = '00-0000'`, CES `date` in May and `not seasonally_adjusted`. Every CES industry with a `naics_code` is private, while OEWS's 611xxx and 622xxx `national_industry` rows are all-owner (state and local schools and hospitals included): join those codes to `oews.national_ownership` with `ownership = 'private'` instead. Measured on 2026-11-16 (OEWS May 2011-2025): 309 of the 706 find an OEWS row in each May 2022-2025, 9 of them (of the 16 611xxx/622xxx codes) in `national_ownership`; the other 397 are finer than OEWS publishes (`561312` under `561300`) or sit under its `A` groups (`423300` under `4230A1`). 326-330 match in 2011-2016 and 281 in 2017-2021 (OEWS's `A` groups from 2017, no NAICS 2022 retail and information codes before 2022); `annual` matches the same counts. The rule misses the sectors: CES `61` (private, 4,085,900) matches OEWS's all-owner `61` (13,852,050), so join it to `national_ownership` `611000` private (3,344,880); `62` has no private OEWS row, and its all-owner match includes 1,141,910 state and local hospital jobs |
| `05000000` / `00000000` | `oews.national_ownership` (`naics_code = '000000'`, `ownership = 'private'`) / `oews.national_occupation` (`00-0000`) | Levels differ by scope: May 2025 unadjusted total nonfarm is 159,032,000 against OEWS's 155,495,730 ([crosswalks](identifiers_and_crosswalks.md#oews)) |
| `monthly` | `qcew.national_quarterly` | no area filter (the table is the nation, US000), `ownership_code = '5'`, `industry_code` = `naics_code` for the three sectors (`31-33`), else `naics_text` (QCEW's codes are unpadded); `year`, the quarter of `date` and its `employment_month<n>`; `not seasonally_adjusted`. Measured on 2026-11-16 (QCEW 1990 Q1-2026 Q1): all 706 match every month from 2022 Q1 (36,006 of 36,006, no null QCEW month); 620 a quarter in 1990-2006, 619 in 2007-2010, 626 in 2011-2016 and 628 in 2017-2021, because QCEW keeps each year's NAICS edition while CES is on NAICS 2022 (mostly retail `449`, `455`-`459` and publishing `513`), and some earlier matches are another industry under the same code (`516`, `5161`, `51611` before 2007, at CES/QCEW 18.0, 8.8 and 4.9; `5171` before 2017). The 110 lists and partials (`621,2,3`, `part 238`) never match. Matched 2022-2026 Q1 months have a median CES/QCEW of 1.003; rail (`482`, about 250: outside state UI), `813` (2.05), `5241` (1.34) and taxis (`4853`, 0.50) differ by scope |
| Government (`90910000`, `90920000`, `90930000`) | `qcew.national_quarterly` | `ownership_code` `1`, `2`, `3` at `aggregation_level = 'ownership_total'`: CES government is an ownership, not NAICS 92 |

`industry_code` is CES's 8-digit code: it never joins QCEW's `industry_code` (`31-33`, `1012`) or OEWS's
`naics_code` as it is. Concept and scope gaps against QCEW, OEWS and SAE are in
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#other-datasets).

### Reading the rows

- **Always filter `seasonally_adjusted`.** True for month-to-month change, false for levels compared with `annual`,
  QCEW or OEWS. Eight specialty-trade industries exist only unadjusted.
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the aggregate's
  own row, or weight by the aggregates. For 2026-09 adjusted the simple mean of durable and nondurable hourly
  earnings is 36.245 against manufacturing's 37.06, `sum(aggregate_weekly_payrolls) / sum(aggregate_weekly_hours)`
  37.0617.
- **`preliminary` rows will be revised**, in the next two monthly releases, and everything is revised each February
  at the benchmark (21 months unadjusted, 5 years adjusted), with no mark in the rows. A number read today can differ
  after the next build; the table is not a history of what BLS said when
  ([revisions](methodology_and_comparability.md#revisions)).
- **Months are contiguous** within an (industry, adjustment), so `lag(employment) over (partition by industry_code,
  seasonally_adjusted order by date)` is the previous month. Industries start at different dates (740 of 850 in
  1990, 32 in 1972, 26 in 1939, the last 10 in 2001) and all-employee hours and earnings in March 2006: an early month
  has fewer rows and more nulls, not zero employment.
- **Annual figures come from `annual`**, never from averaging `monthly`: right for employment to rounding, wrong for
  hours and earnings. Its 2025 real earnings are 11-month averages (`real_earnings_omit_october`).
- **Units.** Employment is in jobs, published to the nearest 100 (1,000 for 21 top-level industries), so trailing
  zeros are not precision. Aggregates are weekly. Earnings are current dollars; `real_*` are 1982-84 dollars,
  deflated by CPI-U for all employees and CPI-W for `production_`, so the two groups' real earnings, like their
  indexes (2007 and 2002 bases), are not comparable in level.
- **Derived columns mostly do not recompute.** Monthly `avg_weekly_earnings` is exactly hours x hourly earnings
  rounded to the cent on all 271,282 all-employee and 400,788 production values, compared in decimal; on the doubles
  `round(avg_weekly_hours * avg_hourly_earnings, 2)` misses 8,554 of them, a binary floating-point artefact. In
  `annual` it is not the product (10,387 of 10,431 and 16,261 of 16,377 differ). Use the published column.
- **No row order is promised.** The build sorts by the key, so files are clustered by `date` and a date filter
  prunes, but DuckLake may write row groups in any order: `order by` when order matters.

## 7. Deliberately not done

- **Splitting `monthly` by level or adjustment**, **a summable supersector table** (the 11 level-2 rows and total
  nonfarm, about 23k rows): section 1. They duplicate rows for the one additive question, which `display_level = 2`
  answers.
- **A `latest` table or view**: `where preliminary` is the latest release (section 6).
- **Quarterly averages and the 3-month average change** (data types 19, 20, 25, 36, 37 and 26; 4,988 values): every
  one recomputes exactly from the adjusted monthly columns, so they stay in `lake.raw.bls.ces`. Over the quarter's three months, data
  type 25 is `round(avg(employment) / 1000)` thousand, 19 `round(sum(aggregate_weekly_hours) / sum(employment), 1)`
  (20, 36, 37 likewise with the overtime and production columns), 26 `round((employment - lag(employment, 3)) / 3000)`
  thousand (+137 for total nonfarm in October 2026, +126 for total private).
- **The annual averages of the collection rates** (`M13`, 148 values): outside every table's grain; the 2025 C1 and
  C2 averages omit one month (footnote `D`).
- **A table keyed by `dd_as_at_date`** (every upload kept): first-print questions ("how much was August revised?")
  need it, and it is a different, much larger product. The lake holds no earlier CES vintage; DuckLake snapshots hold
  earlier builds until they are expired.
- **Identity checks in `ces_checks`**: section 5.
- **A `month` column, `period`, `series_id`, `publishing_status`, `sort_sequence`**: derivable or unused (section 4).
- **Parsing `naics_text` lists** (`3361,2,3`, `332200;991,9`, `334512,4,6-9`): three notations, and a parser would be
  guessing.
- **An immediate-parent column or roll-up flags**: section 1.
- **Per-measure preliminary or footnote columns**: one flag per row is exact.
- **Thousands as published** (`employment_thousands`, `double`): matches BLS's printed tables and nothing else in the
  lake. **`Int32` employment**: it fits, but `oews.*.employment` is `bigint` and the payroll columns need 64 bits.
- **Skipping a build whose vintage is already written**: it would stop a rebuild after a code or label change from
  taking effect.

## 8. Reference figures a correct build reproduces

Each equals the built tables of the 2026-11-10 vintage and BLS's own publication. They are vintage-bound: the
December 2026 release can revise September and October 2026 and every adjusted value, the February 2027 benchmark
April 2025 on (unadjusted) and 2022 on (adjusted). The March 2025 benchmark levels are the most durable. They are
figures to re-check after a change, deliberately not `ces_checks`.

`employment`, [Employment Situation Table B-1](https://www.bls.gov/news.release/empsit.t17.htm), in jobs:

| Industry (`industry_code`) | Unadjusted 2025-10 | Unadjusted 2026-10 | Adjusted 2025-10 | Adjusted 2026-08 | Adjusted 2026-09 | Adjusted 2026-10 |
|---|---:|---:|---:|---:|---:|---:|
| Total nonfarm (`00000000`) | 159,355,000 | 160,277,000 | 158,408,000 | 159,068,000 | 159,128,000 | 159,293,000 |
| Total private (`05000000`) | 135,666,000 | 136,624,000 | 135,018,000 | 135,724,000 | 135,802,000 | 135,961,000 |
| Manufacturing (`30000000`) | 12,606,000 | 12,693,000 | 12,603,000 | 12,649,000 | 12,662,000 | 12,681,000 |
| Retail trade (`42000000`) | 15,444,500 | 15,516,600 | 15,438,000 | 15,482,600 | 15,495,300 | 15,501,300 |
| Health care and social assistance (`65620000`) | 23,547,200 | 24,052,500 | 23,485,800 | 23,929,700 | 23,949,500 | 24,004,600 |
| Leisure and hospitality (`70000000`) | 16,916,000 | 16,956,000 | 16,948,000 | 16,964,000 | 16,977,000 | 16,964,000 |
| Federal (`90910000`) | 2,747,000 | 2,684,000 | 2,748,000 | 2,681,000 | 2,678,000 | 2,677,000 |

`avg_hourly_earnings` / `avg_weekly_earnings`, adjusted, [Table B-3](https://www.bls.gov/news.release/empsit.t19.htm):

| Industry | 2025-10 | 2026-10 |
|---|---:|---:|
| Total private (`05000000`) | 36.85 / 1,260.27 | 38.00 / 1,307.20 |
| Manufacturing (`30000000`) | 35.87 / 1,434.80 | 37.24 / 1,508.22 |
| Retail trade (`42000000`) | 25.72 / 769.03 | 26.55 / 801.81 |
| Leisure and hospitality (`70000000`) | 23.01 / 589.06 | 23.90 / 609.45 |

| # | Figure (source) | Query | Value |
|---:|---|---|---|
| 1 | Total nonfarm adjusted change ([empsit.nr0](https://www.bls.gov/news.release/empsit.nr0.htm): "rose by 165,000 in October") | `select date, employment - lag(employment) over (order by date) from ces.monthly where industry_code = '00000000' and seasonally_adjusted and date >= '2026-07-01'` | +186,000 (Aug), +60,000 (Sep), +165,000 (Oct) |
| 2 | Total private hourly earnings and hours, adjusted ("to $38.00") | `select date, avg_hourly_earnings, avg_weekly_hours from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date in ('2025-10-01', '2026-09-01', '2026-10-01')` | 36.85 / 37.86 / 38.00; 34.2 / 34.4 / 34.4 |
| 3 | Total private production hourly earnings, adjusted, 2026-10 (Table B-8) | `production_avg_hourly_earnings`, same row | 32.75 |
| 4 | Temporary help services (`60561320`, level 6) | `select date, seasonally_adjusted, employment from ces.monthly where industry_code = '60561320' and date >= '2026-08-01'` | adjusted 2,513,000 / 2,507,400 / 2,526,000 (Aug-Oct); unadjusted 2026-10 2,631,200 |
| 5 | Unadjusted total nonfarm ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CEU0000000001)) | `not seasonally_adjusted`, `00000000` | 159,254,000 (2026-09), 160,277,000 (2026-10) |
| 6 | Real earnings ([realer.nr0](https://www.bls.gov/news.release/realer.nr0.htm): all-employee real hourly earnings unchanged, production +0.1%) | `select date, real_avg_hourly_earnings, production_real_avg_hourly_earnings from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date in ('2025-10-01', '2026-09-01', '2026-10-01')` | null / 11.26 / 11.26; null / 9.89 / 9.90 |
| 7 | Total private aggregates, adjusted, 2026-10 | `aggregate_weekly_payrolls`, `aggregate_weekly_hours_index_2007` | 177,728,204,000; 117.4 |
| 8 | March 2025 benchmark ([cesbmart](https://www.bls.gov/web/empsit/cesbmart.htm)), unadjusted 2025-03 | `industry_code in ('00000000', '05000000', '30000000', '90000000')` | 157,540,000 (adjusted 158,377,000); 133,646,000; 12,620,000; 23,894,000. The 11 supersectors sum to 157,540,000 |
| 9 | Annual averages, total nonfarm (API, `M13`) | `select year, employment from ces.annual where industry_code = '00000000'` | 1939 30,645,000; 2000 132,011,000; 2020 142,186,000; 2025 158,457,000 |
| 10 | Total private, 2025 annual | `employment`, `avg_weekly_hours`, `avg_hourly_earnings`, `avg_weekly_earnings`, `real_avg_weekly_earnings`, `aggregate_weekly_payrolls` | 134,948,000; 34.3; 36.45; 1,248.86; 387.63; 168,530,592,000 |
| 11 | Footnote `B` | `select year, count(*) from ces.annual where real_earnings_omit_october group by 1` | 2025: 550 |
| 12 | Diffusion, 1-month ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CES0500000021)) | `select date, industry_code, diffusion_index_1_month, preliminary from ces.diffusion where date >= '2026-08-01'` | total private 59.4 / 54.2 (P) / 57.6 (P); manufacturing 68.8 / 51.4 / 62.5 |
| 13 | Diffusion, 12-month, total private, 2026-10 | `diffusion_index_12_month` | 51.8 |
| 14 | Collection rates | `select * from ces.collection_rates where date >= '2026-08-01' order by date` | C1 64.7 / 53.1 / 59.7; C2 90.6 / 86.5 / null; C3 91.1 / null / null; RR 42.8 / null / null |
| 15 | Supersector parents | `select supersector_industry_code, count(distinct industry_code) from ces.monthly group by 1` | null 5; `10000000` 22, `20000000` 52, `30000000` 206, `40000000` 186, `50000000` 27, `55000000` 64, `60000000` 102, `65000000` 72, `70000000` 45, `80000000` 48, `90000000` 21 |
| 16 | NAICS bridge | `select naics_code, industry_code from ces.annual where year = 2025 and naics_code in ('23', '31-33', '336400', '561320')` | `20000000`, `30000000`, `31336400`, `60561320` |
| 17 | 3-month average change (left in raw) | section 7's formula over `ces.monthly`, 2026-10 adjusted | 137 (`CES0000000026`), 126 (`CES0500000026`) thousand |
