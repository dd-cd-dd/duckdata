# CES clean schema (`packages/dd_clean`, lake schema `lake.data.bls.ces`)

The design of the two analysis-ready CES national tables, written against the files stamped 2026-11-06 13:30 GMT
(first release of October 2026 data; 8,403,729 raw observations). The model, the build, the checks and
the write are in `dd_clean/bls/_ces.py`; the migration is `incubator/V8__data_bls_ces.sql`. What the raw files hold is
in the [CES knowledge base](../knowledge-base/bls/ces/README.md); column meanings in
[ces_clean_data_dictionary.md](../knowledge-base/bls/ces/ces_clean_data_dictionary.md). The notes and the throwaway
prototype the design grew from are in the git history: `docs/dev/ces-clean-notes.md` and
`docs/dev/ces-clean-prototype.md` last at commit `27a458d`, `prototypes/ces_clean_prototype.py` at `83477ad`.

| Table | Grain | Key (unique, non-null) | Rows | Columns |
|---|---|---|---:|---:|
| `lake.data.bls.ces.monthly` | month x industry x seasonal adjustment | `(date, industry_code, seasonally_adjusted)` | **808,868** | 40 |
| `lake.data.bls.ces.annual` | year x industry: BLS's annual averages, not seasonally adjusted | `(year, industry_code)` | **33,152** | 37 |

Derivation: the raw data table holds 8,079,868 monthly rows and 323,861 annual-average (`M13`) rows. The 27 measure
data types account for 8,069,588 of the monthly rows (the other 10,280 belong to 25 special series, section 9) and
pivot to 808,868 rows: 405,669 not seasonally adjusted and 403,199 adjusted, over 850 industries and 1,054 months
(1939-01 to 2026-10). The `M13` rows of the same 27 types pivot to 33,152 industry-years, 1939 to 2025.

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| How many tables | **Two: `ces.monthly` and `ces.annual`** | Monthly is the product. The annual averages are a second grain that monthly cannot reproduce: annual hours are employment-weighted and annual earnings hours-weighted, so a simple mean of twelve months is off by up to 2.73 hours and $118.87 a week. Putting `M13` in the monthly table would make a thirteenth month. Nothing else earned a table (section 9) |
| Shape | **Wide: one column per measure, one row per industry x period (x adjustment)** | A row is one line of a BLS table. Filter `seasonally_adjusted` once and every column is comparable. A long table puts jobs, hours, dollars, 1982-84 dollars and two index bases in one `value` column |
| Seasonal adjustment | **A key column, `seasonally_adjusted` boolean**, not paired `_sa` columns | The two are separate estimates of the same thing. Paired columns double the width to 54 measures, leave 2,472 rows without an adjusted twin and 2 without an unadjusted one, and make `preliminary` and the lineage ambiguous |
| Which measures | **All 27 monthly per-industry data types** | The aggregates and indexes look derivable but are not: BLS computes them from unrounded estimates, so `aggregate_weekly_hours` differs from `employment x avg_weekly_hours` by up to 0.15% (0.45% for production employees). Monthly `avg_weekly_earnings` is the one exception (exactly hours x hourly earnings rounded to the cent, in decimal), kept because it is the figure people quote and because the annual one is not. Dropping them saves 6 MB and loses values a user cannot get back |
| Units | **Whole units, `Int64`, for everything BLS publishes in thousands**: the three employment columns in jobs, the four aggregate-hours columns in hours, the two payroll columns in dollars | "In thousands" is the trap every CES user falls into once (`159293.0` read as jobs). `oews.*` stores jobs, so the tables now agree. With whole units the identities need no factor: `aggregate_weekly_hours / employment` is about `avg_weekly_hours`. The conversion is exact: no employment value has more than one decimal and every aggregate is a whole number of thousands (0 exceptions over every monthly and annual value of the nine data types). The largest value, 179,389,054,000 dollars a week, needs `Int64` |
| Month | **`date`, the first day of the month, plus `year`** | A `Date` sorts, plots, and takes `date_trunc`/interval arithmetic with no assembly. `year` is redundant with it, and kept: it is the column every `lake.data.bls.*` table shares, it is the join to `ces.annual` and `oews.*`, and it is what the reconcile check groups by. No `month` column: `month(date)` |
| Index base in the name | **Yes: `..._index_2007`, `..._index_2002`** | The all-employee indexes are 2007 = 100 and the production-employee ones 2002 = 100. Two columns in one row with different bases need telling apart without the dictionary. A rebase by BLS changes every value, and should be a rename (a V10+), not a silent reinterpretation |
| Employee group in the name | **No prefix = all employees; `production_` = production and nonsupervisory employees; `women_employment`** | All employees is the headline group, so it takes the short names (`employment`, `avg_hourly_earnings`), which also matches `oews.*.employment`. The twelve `production_` columns are the twelve all-employee hours and earnings columns, same order |
| Industry labels | **`industry_name`, `industry_level`, `supersector_code`, `supersector_name`, `naics_code`** inlined | As `oews.national`: every code has its name beside it. `industry_level` is BLS's `display_level` unchanged |
| `naics_code` | **Verbatim BLS text, null where BLS prints `-`** | It is the only bridge to NAICS (QCEW, OEWS) and it is free text: 703 plain codes, 110 lists or partials (`3361,2,3`, `part 238`), 37 `-`. `-` is a sentinel for "this industry has no NAICS code" (the aggregates above NAICS sectors and the 21 government-by-ownership rows), which is what null means. So the nullable set is this column plus the measures other than `employment` (`CES_NULLABLE`) |
| Parent / roll-up column | **None** | `ce.industry` has no parent. The nearest-preceding-lower-level rule is wrong for at least 30 rows, and BLS's true parent is only on a web page that is not in the lake. A wrong parent is worse than none. Section 7 says which rows add up |
| `preliminary` | **One boolean per `ces.monthly` row** | Footnote `P` is on every observation of a row or on none (0 mixed rows of 808,868), so one flag is exact. It is true on 2,042 rows: all of 2026-09 and 2026-10 |
| Flags in `ces.annual` | **None** | No annual average is preliminary. The only footnote left is `B` (2025 real earnings are 11-month averages, no October), which is on all 1,950 such values and no other, so it is a fact about four columns in one year: a dictionary note, as the OEWS series footnotes are |
| Series footnote `I` (adjusted independently) | **Dropped** | It varies by measure within 548 of the 842 adjusted industries, so it is neither a row property nor one column. It stays in `lake.raw.bls.ces.series.footnote_codes` |
| History | **None: a build replaces the whole table** | Unlike OEWS. Every CES upload restates every series (monthly revisions, concurrent seasonal adjustment, the February benchmark), so rows kept from an earlier build would mix vintages inside one series. Each table holds exactly one raw vintage, named by `dd_as_at_date` |
| Table ownership | **V8 declares both tables**, NOT NULL on all but `CES_NULLABLE` | As V7 for OEWS: CTAS drops NOT NULL, DuckLake enforces a declared one, and one parity test guards the two sources of truth |

## 2. `ces.monthly` (40 columns, in this order)

DuckDB types are in brackets, shown once per dtype. Nullable: `naics_code` and the 26 measures other than
`employment`. Everything else is NOT NULL in V8.

| Column | nw dtype [duckdb] | Nullable | Meaning | Source |
|---|---|---|---|---|
| `year` | `Int16` [smallint] | no | Calendar year of `date` | `ces.data_0_allcesseries.year` |
| `date` | `Date` [date] | no | First day of the reference month. The estimate refers to the pay period that includes the 12th | `year` + `period` (`M01`-`M12`) |
| `industry_code` | `String` [varchar] | no | 8-digit CES industry code, verbatim: `00000000` total nonfarm, `05000000` total private, `30000000` manufacturing, `65621100` offices of physicians. Not NAICS | `series_id` chars 4-11 |
| `industry_name` | `String` | no | | `ces.industry.industry_name` |
| `industry_level` | `Int8` [tinyint] | no | BLS display level, 0-7. 0 total nonfarm; 1 the four overlapping aggregates `05`-`08`; 2 the 11 supersector totals, the only level that sums to total nonfarm; 3-7 detail that is partial and overlapping (section 7) | `ces.industry.display_level` |
| `supersector_code` | `String` | no | First two digits of `industry_code`, 22 values. Five hold one aggregate each (`00`, `05`-`08`); `30` and `40` hold only their own total, their detail being under `31`/`32` and `41`-`44` | `industry_code` |
| `supersector_name` | `String` | no | | `ces.supersector.supersector_name` |
| `naics_code` | `String` | **yes** | BLS's NAICS reference for the industry, free text. Null on 37 industries that have none | `ces.industry.naics_code`, `-` -> null |
| `seasonally_adjusted` | `Boolean` [boolean] | no | True for the seasonally adjusted series (`S`), false for the unadjusted (`U`) | `series_id` char 3 |
| `employment` | `Int64` [bigint] | no | All employees, jobs | dt 01 x 1,000 |
| `women_employment` | `Int64` | yes | Women employees, jobs | dt 10 x 1,000 |
| `production_employment` | `Int64` | yes | Production and nonsupervisory employees, jobs | dt 06 x 1,000 |
| `avg_weekly_hours` | `Float64` [double] | yes | All employees, hours paid per week | dt 02 |
| `avg_weekly_overtime_hours` | `Float64` | yes | Manufacturing only | dt 04 |
| `avg_hourly_earnings` | `Float64` | yes | USD | dt 03 |
| `avg_hourly_earnings_excl_overtime` | `Float64` | yes | USD, manufacturing only | dt 15 |
| `avg_weekly_earnings` | `Float64` | yes | USD | dt 11 |
| `real_avg_hourly_earnings` | `Float64` | yes | 1982-84 USD, deflated by CPI-U | dt 13 |
| `real_avg_weekly_earnings` | `Float64` | yes | 1982-84 USD | dt 12 |
| `aggregate_weekly_hours` | `Int64` | yes | Hours per week, all employees together | dt 56 x 1,000 |
| `aggregate_weekly_overtime_hours` | `Int64` | yes | Manufacturing only | dt 58 x 1,000 |
| `aggregate_weekly_payrolls` | `Int64` | yes | USD per week | dt 57 x 1,000 |
| `aggregate_weekly_hours_index_2007` | `Float64` | yes | 2007 = 100 | dt 16 |
| `aggregate_weekly_payrolls_index_2007` | `Float64` | yes | 2007 = 100 | dt 17 |
| `production_avg_weekly_hours` | `Float64` | yes | Production and nonsupervisory employees, as the all-employee column | dt 07 |
| `production_avg_weekly_overtime_hours` | `Float64` | yes | | dt 09 |
| `production_avg_hourly_earnings` | `Float64` | yes | | dt 08 |
| `production_avg_hourly_earnings_excl_overtime` | `Float64` | yes | | dt 33 |
| `production_avg_weekly_earnings` | `Float64` | yes | | dt 30 |
| `production_real_avg_hourly_earnings` | `Float64` | yes | 1982-84 USD, deflated by CPI-W | dt 32 |
| `production_real_avg_weekly_earnings` | `Float64` | yes | | dt 31 |
| `production_aggregate_weekly_hours` | `Int64` | yes | | dt 81 x 1,000 |
| `production_aggregate_weekly_overtime_hours` | `Int64` | yes | | dt 83 x 1,000 |
| `production_aggregate_weekly_payrolls` | `Int64` | yes | | dt 82 x 1,000 |
| `production_aggregate_weekly_hours_index_2002` | `Float64` | yes | 2002 = 100 | dt 34 |
| `production_aggregate_weekly_payrolls_index_2002` | `Float64` | yes | 2002 = 100 | dt 35 |
| `preliminary` | `Boolean` | no | True if the row's observations carry BLS footnote `P` | obs fn `P` |
| `dd_effective_date` | `Date` | no | When BLS schedules the row's first release: the first day of the month after `date` (`2026-10-01` -> `2026-11-01`). Nominal: a late release or a revision never moves it | `ces.data_0_allcesseries`, max per key (one value per key) |
| `dd_as_at_date` | `Datetime("us","UTC")` [timestamptz] | no | BLS Last-Modified of `ce.data.0.AllCESSeries`: the vintage. One value across the table. An upper bound on when a value last changed, not a revision date | `ces.data_0_allcesseries`, max per key |
| `dd_sourced_at` | `Datetime("us","UTC")` | no | Start of the `dd-scrape` run that downloaded the values; never the build's own clock | `ces.data_0_allcesseries`, max per key |

## 3. `ces.annual` (37 columns, in this order)

`ces.monthly` without `date`, `seasonally_adjusted` and `preliminary`: `year`, the six industry columns, the same 27
measures in the same order, units and dtypes, then the three lineage columns (`dd_effective_date` is January 1 of
`year` + 1: the annual average first exists with December's release). The values are BLS's own annual averages (raw
period `M13`), which exist only for the unadjusted series and only for a series-year with all twelve months, so there is
no row for 2026 and no adjusted variant. Every measure column of `ces.monthly` has annual values (none is empty here).

Two things differ in meaning from a month:

- An annual employment figure is the mean of twelve months, published to the same 100 jobs.
- The 2025 values of the four real-earnings columns are averages of eleven months (no October 2025 CPI; BLS footnote
  `B` on all 1,950 of them).

## 4. data_type_code -> column (`CES_MEASURES` in `_ces.py`, column -> code, in column order)

| Code | BLS data type | Column | Stored |
|---|---|---|---|
| 01 | All employees, thousands | `employment` | x 1,000, `Int64` |
| 10 | Women employees, thousands | `women_employment` | x 1,000, `Int64` |
| 06 | Production and nonsupervisory employees, thousands | `production_employment` | x 1,000, `Int64` |
| 02 / 07 | Average weekly hours | `avg_weekly_hours` / `production_...` | as published |
| 04 / 09 | Average weekly overtime hours | `avg_weekly_overtime_hours` / `production_...` | as published |
| 03 / 08 | Average hourly earnings | `avg_hourly_earnings` / `production_...` | as published |
| 15 / 33 | Average hourly earnings, excluding overtime | `avg_hourly_earnings_excl_overtime` / `production_...` | as published |
| 11 / 30 | Average weekly earnings | `avg_weekly_earnings` / `production_...` | as published |
| 13 / 32 | Average hourly earnings, 1982-84 dollars | `real_avg_hourly_earnings` / `production_...` | as published |
| 12 / 31 | Average weekly earnings, 1982-84 dollars | `real_avg_weekly_earnings` / `production_...` | as published |
| 56 / 81 | Aggregate weekly hours, thousands | `aggregate_weekly_hours` / `production_...` | x 1,000, `Int64` |
| 58 / 83 | Aggregate weekly overtime hours, thousands | `aggregate_weekly_overtime_hours` / `production_...` | x 1,000, `Int64` |
| 57 / 82 | Aggregate weekly payrolls, thousands | `aggregate_weekly_payrolls` / `production_...` | x 1,000, `Int64` |
| 16 / 34 | Index of aggregate weekly hours, 2007 = 100 / 2002 = 100 | `aggregate_weekly_hours_index_2007` / `production_..._index_2002` | as published |
| 17 / 35 | Index of aggregate weekly payrolls, 2007 = 100 / 2002 = 100 | `aggregate_weekly_payrolls_index_2007` / `production_..._index_2002` | as published |

`CES_COUNTS` names the nine columns stored x 1,000; the schemas take each measure's dtype from it, so the unit rule is
written once. The pivot must `round` before the cast: `value * 1000` is integral only to within float error.

Three things in `_ces.py` have to stay in step, and a test pins each: V8 against `CES_TABLES` (names, order, dtypes,
nullability = `CES_NULLABLE`); the 27 codes of `CES_MEASURES` and the nine of `CES_COUNTS`; the production block being
the all-employee block renamed.

## 5. Null policy

- **Nullable: `naics_code` and the 26 measures other than `employment`** (`CES_NULLABLE`). A null measure always
  means "BLS published no number for this industry, period and measure". Nothing is filled or imputed.
- **Everything else is NOT NULL** in V8: the period, the industry code and labels, `seasonally_adjusted`,
  `employment`, `preliminary`, the lineage.
- **`employment` is NOT NULL.** A row exists when at least one of the 27 measures has an observation, and in every
  one of the 808,868 monthly and 33,152 annual rows since 1939 employment is among them, the October 2025 lapse month
  included. A nullable column that is never null makes every reader handle a case that does not occur. If BLS ever
  publishes an industry and period without its employment, `labels_found` fails the write and names the rows, the
  previous table stays, and making the column nullable is a deliberate later migration, not a silent null.

How to read a null in `ces.monthly`, by cause. Non-null counts are over all 808,868 rows:

| Columns | Non-null rows | Why the rest are null |
|---|---:|---|
| `employment` | 808,868 | Never: NOT NULL |
| `women_employment` | 572,180 | Published for 608 of 850 industries, from 1959 at the earliest |
| `production_employment` and the nine `production_` hours, earnings, aggregate and index columns | 400,788 | Published for 426 industries; none for government, total nonfarm or service-providing |
| The two `production_real_*` columns | 396,240 | As above, from 1964; never for October 2025; not yet for the latest month until the Real Earnings release |
| The nine all-employee hours, earnings, aggregate and index columns | 271,282 | Published for 549 private industries, from March 2006 |
| The two `real_*` columns | 270,108 | As above; never for October 2025; not yet for the latest month |
| The three all-employee overtime columns (`avg_weekly_overtime_hours`, `avg_hourly_earnings_excl_overtime`, `aggregate_weekly_overtime_hours`) | 35,080 | Manufacturing only (71 industries), from March 2006 |
| The three `production_` overtime columns | 47,142 | Manufacturing only (48 industries), from 1956 |
| `naics_code` | 743,788 | 37 industries have no NAICS code |

The October 2025 real-earnings nulls (3,900 raw observations with footnote `A`, after the 2025 lapse in
appropriations) are permanent. They are why the reconcile check must count non-null values, not rows.

## 6. Metadata flow

| Metadata | Where it goes |
|---|---|
| Industry names, level, NAICS text | Left-joined from `ces.industry` after the pivot, on at most 809k rows. A code missing from the mapping gives a null name, for the `labels_found` check to refuse |
| Supersector | `supersector_code` = first two characters of `industry_code` (equal to `ces.series.supersector_code` on all 22,049 series), name left-joined from `ces.supersector` |
| Data types | Pivoted to columns through `CES_MEASURES` |
| Seasonal code `S`/`U` | `seasonally_adjusted` |
| Period `M01`-`M12` | `date`. `M13` rows go to `ces.annual`. CES has no other period; one that is not a month (`S01`, `Q01`) fails the date parse and with it the build |
| Obs footnote `P` | `preliminary` in `ces.monthly`. Matched with `str.contains`, since the field can hold a comma list |
| Obs footnote `A` | Dropped: it is exactly the null October 2025 real earnings |
| Obs footnote `B` | Dropped: all 2025 real-earnings annual averages, and only those (section 3) |
| Obs footnotes `D`, `E`, `F` | Only on the survey-rate series, which are not in these tables |
| Series footnote `I` | Dropped (section 1) |
| `publishing_status`, `sort_sequence`, `selectable`, `series_title`, `begin_*`/`end_*` | Stay in `lake.raw.bls.ces`. The null pattern shows what is published; `industry_code` order is close to BLS's print order |
| `series_id` | Not stored: `'CE' || (case when seasonally_adjusted then 'S' else 'U' end) || industry_code || <data type code>` |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` (the last three columns, in this order) from the data table, `max` per key. The observations of one key share a period and so one `dd_effective_date`; the `one_vintage` check holds the raw observations to one upload, so the other two `max` pick among equals. Label tables contribute none: they can carry another stamp, and a label re-upload must not mask the values' vintage |

## 7. Querying the tables safely

Figures are from the 2026-11-06 vintage.

- **Always filter `seasonally_adjusted` in `ces.monthly`.** Adjusted and unadjusted are two estimates of the same
  jobs: summing or averaging across them double-counts. Use `true` for month-to-month change, `false` for levels
  compared with `ces.annual`, QCEW or OEWS. Eight residential/nonresidential specialty-trade industries exist only
  unadjusted.
- **Totals are rows, not sums.** `industry_code = '00000000'` is total nonfarm, `'05000000'` total private. Read them.
- **Only `industry_level = 2` adds up.** The 11 supersector totals sum to total nonfarm exactly, in jobs, in every
  month since 1939 and for both adjustments. Levels 3 to 7 are partial and contain overlapping alternative
  aggregates: for March 2025, unadjusted, they sum to 140.6, 162.4, 141.5, 71.7 and 40.9 million against 157.5
  million. Level 1 is four overlapping aggregates (403.5 million, 2.56 x total nonfarm). Never `sum(employment)` without an
  `industry_level` filter, and never `group by supersector_code` and sum (a supersector's total row is in its own
  group, and `30`/`40` hold only theirs).
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the aggregate
  industry's own row, or weight by the aggregate columns (`sum(aggregate_weekly_payrolls) /
  sum(aggregate_weekly_hours)`), which reproduces BLS only to rounding.
- **The latest month is not complete.** October 2026 has 350 rows (175 industries) against 1,692 for September, with
  hourly earnings on 76 and real earnings on none. `where date = (select max(date) ...)` silently keeps a fifth of the
  industries. Take the latest month per industry, or the latest month where `not preliminary`.
- **`preliminary` rows will be revised**, twice, in the next two monthly releases. Everything is revised each
  February at the benchmark. The table is one vintage (`dd_as_at_date`), replaced whole by each build, so a
  number read today can differ after the next build. It is not a history of what BLS said when.
- **Months are contiguous** within an (industry, adjustment): no gaps, so
  `lag(employment) over (partition by industry_code, seasonally_adjusted order by date)` is the previous month.
  Industries start at different dates (740 of the 850 in 1990, 32 in 1972, 26 in 1939, none after 2001) and the
  all-employee hours and earnings columns only in March 2006, so an early month has fewer industries and more nulls,
  not zero employment.
- **Annual figures come from `ces.annual`**, never from averaging `ces.monthly`: right for employment, wrong for
  hours and earnings. `ces.annual` joins to unadjusted `ces.monthly` on `(year, industry_code)`.
- **Units.** Employment in jobs, published to the nearest 100 (1,000 for 21 top-level industries), so the trailing
  zeros are not precision. Aggregate hours and payrolls are weekly, published to the nearest 1,000. Earnings are
  current dollars; `real_*` are 1982-84 dollars, with CPI-U behind the all-employee columns and CPI-W behind the
  `production_` ones, so do not compare the two groups' real earnings. Index columns name their base year; the two
  groups' indexes are not comparable in level either.
- **`naics_code` is text, not a key.** `regexp_full_match(naics_code, '[0-9]+')` keeps the 703 industries with one
  plain NAICS code (2 to 6 digits). The rest are lists (`3361,2,3`), partials (`part 238`) or null. Government is
  defined by ownership and has no NAICS code.
- **Derived columns mostly do not recompute.** The aggregates are within 0.5% of employment x hours, not equal: BLS
  works from unrounded estimates. Monthly `avg_weekly_earnings` is the exception: exactly hours x hourly earnings
  rounded to the cent on all 271,282 all-employee and 400,788 production values, provided the comparison is in
  decimal (`round(avg_weekly_hours * avg_hourly_earnings, 2)` on the doubles misses on 8,554 rows, a binary
  floating-point artefact). In `ces.annual` it is not the product (10,387 of 10,431 and 16,261 of 16,377 differ). Use
  the published column.
- **No row order is promised.** The build sorts by the key, so the parquet row groups are clustered by `date` and a
  date filter prunes well (a 2026 filter reads 324 kB), but DuckLake's parallel insert writes the row groups of a
  large file in any order: `order by` when order matters.

## 8. V8 migration and what the build does

`incubator/V8__data_bls_ces.sql` creates the schema `lake.data.bls.ces` (its parents `lake.data` and `lake.data.bls` are V1's) and declares both tables. Lowercase SQL, sqlfluff-clean,
`not null` on every column outside `CES_NULLABLE`, a `--` comment per measure with its data type code, no PK, UNIQUE
or CHECK (DuckLake raises on them). The DDL lives only there. A later schema change ships as V10+.

`build_ces(con, table)`, `ces_checks(con, table, built)` and `write_ces(con, table, built)` in `_ces.py`, one
function each for both tables:

1. **Observations**: `ce.data.0.AllCESSeries` with `series_id` sliced into `seasonally_adjusted` (char 3: `S` true,
   `U` false, anything else null), `industry_code` (chars 4-11) and `data_type_code` (chars 12-13), filtered to the
   `CES_MEASURES` codes. `ce.series` is not read.
2. **Monthly**: `period <> 'M13'`. **Annual**: `period = 'M13'`.
3. **Pivot**: both tables group by `(year, period, industry_code, seasonally_adjusted)`, which is the key of either
   (annual averages exist only of unadjusted series, which `annual_unadjusted` asserts). One `when(data_type == code).then(value).max()` per measure; `preliminary`; the three lineage columns
   `max`. Then, on the pivoted rows: the `CES_COUNTS` columns `(value * 1000).round().cast(Int64)`,
   `supersector_code`, and for monthly `date` parsed from `year || period` as `%YM%m`, which raises on a period
   that is not a month rather than filing it under one.
4. **Labels**: left join `ce.industry` (name, `display_level`, `naics_code` with `-` nulled) and `ce.supersector`.
5. `select` in `CES_TABLES[t].schema` order (which drops `period`, and `preliminary` and `seasonally_adjusted` from
   annual), `sort` by `_KEYS[t]` (clustering, not a promised order: section 7).
6. **Checks**, `assert`s as `oews_checks` does, the first four on the staged build and the rest on the table's raw
   observations:
   - `unique_key` over `_KEYS[t]`.
   - `labels_found` over the columns not in `CES_NULLABLE`, `employment` among them.
   - `values_reconcile` per `year`, the non-null measure cells against the non-null `value`s of the same
     observations (8,065,688 monthly and 323,713 annual on this vintage; it counts values, so the 3,900 null October
     2025 real earnings cancel). The observations are already filtered to the 27 data types, so unlike OEWS it
     cannot see a data type without a column: it catches two observations of one key and data type.
   - `effective_matches_period`: on the staged build, every `dd_effective_date` is the first day of a month and
     is the period's scheduled release month: the month after `date` in `ces.monthly`, January of `year` + 1 in
     `ces.annual`.
   - `counts_whole`: no raw value of the nine thousands data types has a fraction left after `x 1,000` (tolerance
     0.001), the assumption behind the `Int64` columns.
   - `one_vintage`: one `dd_as_at_date` across the table's raw observations. Never applied to
     `dd_effective_date`, which differs per period by design. Not across the stage, whose
     `max` per row would hide one measure coming from an older upload. The raw sink replaces the table whole, so
     this guards other writers of `lake.raw.bls.ces`. It is per table: nothing ties `ces.monthly` and `ces.annual` to the
     same upload except building both, which the CLI does by default.
   - `annual_unadjusted` (`ces.annual` only): no annual average of a series that is seasonally adjusted or of an
     unknown seasonal code. The table has no `seasonally_adjusted` column, so such a row would otherwise be read
     as unadjusted (in `ces.monthly` an unknown code is a null `seasonally_adjusted`, which `labels_found` reports).
7. **Write**: one transaction: stage into a temp table, check, delete every row of the table, insert the stage. Not
   OEWS's per-year replace (section 1, History). An empty build is refused, so an aborted fetch cannot empty the
   table.

Measured on the real build (`/usr/bin/time -v uv run dd-clean bls build ...`, 16 cores, 31 GB, warm cache):

| Run | Rows | Wall | User CPU | Peak RSS |
|---|---:|---:|---:|---:|
| `ces.monthly ces.annual` | 808,868 + 33,152 | 2.9 to 3.1 s | 10 to 11 s | 1.46 to 1.50 GB |
| `ces.monthly` | 808,868 | 2.3 s | 9.0 s | 1.50 GB |
| `ces.annual` | 33,152 | 1.3 s | 2.5 s | 0.42 GB |

- About 0.8 s of each run is interpreter start-up. In process, the monthly write is about 1.6 s: stage 0.75 s, checks
  0.2 s, delete 0.2 s, insert 0.35 s.
- With the lake's files evicted from the page cache, `ces.monthly` takes 3.8 s.
- The peak is mostly per-thread working memory, plus the uncompressed temp stage (304 MB): at 4 threads the same
  write peaks at 0.93 GB for 0.5 s more. `open_lake` sets no thread or memory limit; under a 500 MB limit the write
  still completes (3.0 s, spilling 66 MB), and at 16 threads under 250 MB it runs out of memory.
- The plan is one scan of the 8.4M-row raw table (`period` pushed into it), one hash group-by, two small joins and
  one sort; each check that reads raw scans it once more.
- Written: `ces.monthly` as two parquet files (27.1 MB), `ces.annual` as one (1.3 MB). The whole-table delete is
  metadata only, but each build leaves the previous files on disk until DuckLake snapshots are expired, about 28 MB
  a build. Nothing in the repo expires them yet (OEWS has the same pattern).

Correctness of the written tables, 2026-11-06 vintage: unpivoted back to observations they match raw value for value,
both ways (8,065,688 monthly and 323,713 annual cells, none missing, none extra), and match BLS's own flat file as
downloaded on 2026-11-10 digit for digit. The 8,403,729 raw rows are 8,065,688 + 323,713 cells, 3,900 null October
2025 real earnings and 10,428 rows of the 14 data types left in `lake.raw.bls.ces`. Section 10 lists figures to re-check
after a change.

## 9. Deliberately not done

- **A long table**, **paired `_sa` columns**, **a core table without aggregates**: section 1.
- **The 14 other data types.** Quarterly averages (`19`, `20`, `25`, `36`, `37`) and the 3-month average change
  (`26`): 13 adjusted series on 5 aggregate industries, at another frequency, recomputable from the monthly columns.
  Diffusion indexes (`21`-`24`) and collection and response rates (`C1`-`C3`, `RR`): 12 series that describe a set of
  industries or the survey, not the industry whose code they carry. As columns they would be null on all but one or
  two industries; as a third table they are 5,292 rows a `series_id` filter away in `lake.raw.bls.ces`. They also hold every
  lapse oddity (footnotes `D`, `E`, `F`, two absent months), which is why the monthly grid is clean without them.
- **`employment` nullable**: section 5.
- **Identity checks in `ces_checks`** (supersectors sum to total nonfarm): section 10.
- **Skipping a build whose vintage is already written**: it would save the rewrite, and stop a rebuild after a code
  or label change from taking effect.
- **A `month` column, `period`, `series_id`, `publishing_status`, `sort_sequence`**: derivable or unused (section 6).
- **Parsing `naics_code`** into a list or a plain-code column: the lists use three notations (`3361,2,3`,
  `332200;991,9`, `334512,4,6-9`) and a parser would be guessing. The regex in section 7 is the honest subset.
- **A parent industry column or roll-up flags**: section 1. `industry_level = 2` is the one safe filter and needs no
  column.
- **Per-measure preliminary or footnote columns**: one flag is exact (section 1).
- **Keeping vintages** (a table keyed by `dd_as_at_date`): a different, much larger product. DuckLake snapshots
  hold earlier builds for as long as they are not expired.
- **Thousands as published** (`employment_thousands`, `Float64`): matches BLS's printed tables and nothing else in
  the lake.
- **`Int32` employment**: it fits (160 million), but `oews.*.employment` is `bigint` and the payroll columns need it.

## 10. Reference figures a correct build reproduces

All equal in the tables built from the 2026-11-06 vintage, and re-checked against the BLS pages and the BLS public API
on 2026-11-10. They are vintage-bound: the next release can change September and October 2026 and every adjusted
value, and the February 2027 benchmark everything from April 2025 (unadjusted) and 2022 (adjusted). The March 2025
benchmark levels are the most durable.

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

- [March 2025 benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), unadjusted `employment` for 2025-03:
  total nonfarm 157,540,000 (adjusted 158,377,000), total private 133,646,000, manufacturing 12,620,000, government
  23,894,000. The 11 supersectors sum to 157,540,000.
- Total private, adjusted, 2026-10: `aggregate_weekly_payrolls` 177,728,204,000,
  `aggregate_weekly_hours_index_2007` 117.4.
- `ces.annual`, from the lake only (no BLS page): total nonfarm `employment` 1939 30,645,000; 2000 132,011,000; 2020
  142,186,000; 2025 158,457,000. Total private 2025: `employment` 134,948,000, `avg_weekly_hours` 34.3,
  `avg_hourly_earnings` 36.45, `avg_weekly_earnings` 1,248.86, `real_avg_weekly_earnings` 387.63,
  `aggregate_weekly_payrolls` 168,530,592,000.
- Identities, exact in `employment` in all 2,108 (month, adjustment) groups: the sum of `industry_level = 2` is total
  nonfarm; `00` = `05` + `90`; `05` = `06` + `08`; `07` = `08` + `90`; `30` = `31` + `32` (by `supersector_code` of
  the total rows). They are facts about BLS's data on this vintage, good for validating a build by hand, and
  deliberately not `ces_checks`: a month BLS published out of balance would otherwise block the whole table.
