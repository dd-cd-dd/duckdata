# CES clean tables: target schema (design, not yet built)

The target shape of `lake.data.bls.ces` at the OEWS by-question standard, from the verified claims in
[verified_claims.jsonl](verified_claims.jsonl) (cited as `#001`..`#046`). Nothing here is built yet: this is the
input to the proof-of-concept pipelines. Every number was measured on this worktree's lake, which holds one raw
vintage, `dd_as_at_date` 2026-11-10 13:30 UTC: the Real Earnings upload for October 2026, 8,404,025 observations on
22,049 series (#001). It is not the 2026-11-06 Employment Situation upload the current
[clean_tables.md](../clean_tables.md) was measured on; the two differ only by the 296 October 2026 real-earnings
values (#001, #002). Tables are written `ces.<table>` for `lake.data.bls.ces.<table>`, and S / U are BLS's seasonal
codes (adjusted / not adjusted).

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, all | Rows, latest period | Columns | Replaces |
|---|---|---|---|---:|---:|---:|---|
| `ces.monthly` | An industry's jobs, hours and earnings, month by month (Employment Situation tables B-1 to B-8, the Real Earnings release) | `(date, industry_code, seasonally_adjusted)` | `data_0_allcesseries`, the 27 measure data types, periods `M01`-`M12` | 808,868 | 350 (2026-10); 1,692 (2026-09) | 40 | kept: V8's table, shape unchanged |
| `ces.annual` | An industry's annual averages as BLS publishes them | `(year, industry_code)` | the same 27 data types, period `M13` | 33,152 | 850 (2025) | 37 | kept: V8's table, shape unchanged |
| `ces.diffusion` | How broad-based is job growth (share of industries adding jobs) | `(date, industry_code)` | data types 21, 22, 23, 24 | 860 | 2 (2026-10) | 12 | new |
| `ces.collection_rates` | How complete was the sample behind a month's estimate | `(date)` | data types C1, C2, C3, RR, periods `M01`-`M12` | 550 | 1 (2026-10) | 9 | new |

Row counts are of raw, not of the existing tables: distinct `(seasonal, industry, year, period)` of the 27 measure
types outside `M13` = 808,868 (350 for 2026 M10, 1,692 for M09); distinct `(industry, year)` of their `M13` rows =
33,152 (850 for 2025); distinct `(industry, year, period)` of types 21-24 = 860; distinct `(year, period)` of C1-RR
outside `M13` = 550 (1981-01 to 2026-10). The existing `ces.monthly` and `ces.annual` already hold exactly these rows,
built from this vintage (#040).

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Keep `ces.monthly` and `ces.annual`? | **Kept, shape and DDL unchanged** | They already meet the per-cell standard: one row per published cell, wide typed self-describing measure columns, whole units for every count (#025), codes beside names, only measures and `naics_code` nullable, nothing imputed, lineage last, one row per raw `01` observation with no measure orphaned (#040). Every cell of the 27 measure types is in them (cell accounting, section 2). What was missing is around them: the two kinds of series they leave out that the release publishes and no table can recompute (diffusion indexes, collection rates), and a verified knowledge base. The build moves from narwhals to lazy polars (section 6) |
| One table per question vs. one hierarchy behind `industry_level` | **`ces.monthly` keeps every industry level and both adjustments in one table** (a deviation, section 5) | The question is per industry: every query names an `industry_code`. Splitting does not make detail additive: the level-3 to 7 rows overlap (alternative aggregates at the same level, #021, #019), so a "detail" table still sums to 559,584,000 for 2026-09 adjusted (3.5x), and an adjusted-only table still sums to 1,286,934,000 (8.1x). The only additive slice is `industry_level = 2` within one adjustment, exact in all 2,108 (month, adjustment) groups since 1939 (#022). A split would move that one filter into a table name and make B-1, one BLS hierarchy, three tables |
| Seasonal adjustment | **Key column `seasonally_adjusted`**, as now | Pattern row "a variant that is a separate estimate as a key column". 8 industries are unadjusted-only and 90919999 starts two months earlier adjusted (#027): paired columns would leave 2,474 rows without a twin |
| Latest data | **No separate table: `where preliminary` is the latest release** | Footnote P is on exactly the two months the latest release estimates for the first or second time (#010). `select * from ces.monthly where preliminary` returns 2,042 rows (all 1,692 of 2026-09, all 350 of 2026-10) holding all 23,858 of the release's new measure cells (22,024 + 1,834, #007), in the layout of BLS's own B tables (October blank where BLS has not published). A `max(date)` filter is wrong: the newest month covers 175 of 850 industries and, within those, hours and earnings mostly stop at September (#006, #007). Open question 1 |
| Diffusion indexes | **New table `ces.diffusion`, wide by span** | A question the release answers ("how broad-based is job growth") that the clean tables cannot: BLS computes them over a 4-digit industry list not in the lake (#038). 2 industries x 430 months, all four spans on every one (860 of 860), P on all four or none (#010). As `ces.monthly` columns they would be null on 848 of 850 industries |
| Collection and response rates | **New table `ces.collection_rates`, one row per month** | They describe the survey, not the industry code they are filed under (#039), so they cannot be industry columns. The four rates share a unit (percent) and a month; with one row per month, a rate missing for a month is a null in its column |
| Quarterly averages (19, 20, 25, 36, 37) and the 3-month average change (26) | **Left in raw** | Every one of their 4,988 values recomputes exactly from the adjusted monthly columns (#037): pattern row "derived columns that recompute exactly are left in raw" |
| Series footnote `I` | **Left in raw**, as now | A per-series attribute (all S series of 257 industries, some of 548, none of 37: #024), so it fits no row of a per-industry table |
| Footnotes `A`, `B`, `E`, `F`, `D` | **Not columns** | `A` is exactly the null values (#011). `B` is on all 2025 annual real-earnings averages and no other value, `E`/`F` on 8 collection-rate cells, `D` on two `M13` cells this design leaves out (#009, #039): facts about named cells, for the dictionary |
| Annual table's adjustment | **None**, as now | `M13` exists only on U series (#028); averaging S months does not give it (#029) |
| Vintages | **One vintage, replaced whole**, as now | Each upload restates every series and the benchmark revises 21 months unadjusted and 5 years adjusted with no row mark (#013); rows kept from an earlier upload would mix vintages. The lake cannot answer first-print questions (#003): open question 3 |

## 2. Which raw row lands in which table

Every raw observation lands in at most one table; the 8,404,025 account exactly:

| Raw rows (`data_type_code`, period) | Table | Rows | Values |
|---|---|---:|---:|
| 27 measure types, `M01`-`M12` | `ces.monthly`, one cell per observation | 8,069,884 | 8,065,984 non-null; 3,900 null (October 2025 real earnings, footnote `A`) |
| 27 measure types, `M13` | `ces.annual` | 323,713 | 323,713 |
| 21, 22, 23, 24 | `ces.diffusion` | 3,440 | 3,440 |
| C1, C2, C3, RR, `M01`-`M12` | `ces.collection_rates` | 1,852 | 1,850 non-null; 2 null (C1 2025-10, C2 2025-09, footnote `A`) |
| 19, 20, 25, 26, 36, 37 | none (recompute, #037) | 4,988 | |
| C1, C2, C3, RR, `M13` | none (left out, section 4) | 148 | |
| **Total** | | **8,404,025** | |

Measure types (`CES_MEASURES`): 01, 02, 03, 04, 06, 07, 08, 09, 10, 11, 12, 13, 15, 16, 17, 30, 31, 32, 33, 34, 35,
56, 57, 58, 81, 82, 83. A `ces.monthly` row exists for each raw `(seasonal, industry_code, year, period)` with an `01`
observation; every other measure observation has one (0 orphans, #040). `ces.diffusion` maps 21-23 from S series and
24 from U series only, and `ces.collection_rates` C1-C3 from `CEU00000000` and RR from `CEU05000000` only; any other
combination fails an assumption check (section 6).

## 3. Double counting, table by table

| Table | Unfiltered sum of the headline measure, latest period | BLS figure | What nests, behind which column |
|---|---|---|---|
| `ces.monthly` | `sum(employment)` for 2026-10: 2,185,083,300 over 350 rows (13.7x); for 2026-09: 2,580,173,000 over 1,692 rows (16.2x) | Total nonfarm adjusted 2026-10: 159,293,000 (`where seasonally_adjusted and industry_level = 2` gives exactly 159,293,000; unadjusted, 160,277,000 = `CEU0000000001`) | `seasonally_adjusted`: two estimates of the same jobs. `industry_level`: 0 is total nonfarm, 1 four overlapping aggregates (409,094,000 for 2026-09 S), 2 the 11 supersectors (an exact partition, #022), 3-7 partial and overlapping (alternative aggregates beside their parts, #021; levels that skip, #019). Totals are rows: read them, do not rebuild them |
| `ces.annual` | `sum(employment)` for 2025: 1,285,440,600 over 850 rows (8.1x) | 158,457,000 (`CEU0000000001` `M13`) | `industry_level` as above; `industry_level = 2` gives 158,458,000, 1,000 over, because each annual average is rounded on its own (#030) |
| `ces.diffusion` | No additive measure: values are percentages of industries. Two rows a month | 2026-10: total private 1-month 57.6 | `industry_code`: `30000000` (manufacturing) industries are also in `05000000`'s index; never average across rows |
| `ces.collection_rates` | One row per month, no additive measure | 2026-10 C1 59.7 | Nothing: the key is the month |

## 4. The latest data, and what is not reachable

Trivial queries for the latest release (the 2026-11-10 vintage):

- `select * from lake.data.bls.ces.monthly where preliminary`: 2,042 rows, the release's September (second estimate for
  the 175 headline industries, first publication for the others, #010) and October (first estimate, 175 industries per
  adjustment). Add `and industry_level <= 2 and seasonally_adjusted` for the 16 headline rows a month.
- The latest value of one measure regardless of month:
  `select industry_code, seasonally_adjusted, max_by(avg_hourly_earnings, date) filter (where avg_hourly_earnings is not null) from lake.data.bls.ces.monthly where preliminary group by all`.
- `select * from lake.data.bls.ces.annual where year = 2025`: 850 rows. 2026 has no annual average until the January
  2027 release (#028).
- `select * from lake.data.bls.ces.diffusion where preliminary`: 4 rows (2026-09 and 2026-10, both industries).
- `select * from lake.data.bls.ces.collection_rates order by date desc limit 3`: C1 to 2026-10, C2 to 2026-09, C3 and
  RR to 2026-08 (#039).

History rides along: the ce file restates every series from its first month (1939 for 26 industries), so every table
holds full history under the same rules.

Not reachable from the clean tables, and why:

| Raw content | Size | Why left out |
|---|---|---|
| Quarterly averages 19, 20, 25, 36, 37 | 11 series, 2,886 values | Each equals a rounded quarterly mean or ratio of the adjusted monthly columns on every value (#037) |
| 3-month average change 26 | 2 series, 2,102 values | Equals `round((employment_t - employment_t-3) / 3000)` thousand on every value (#037) |
| Annual averages of the collection and response rates (C1-RR, `M13`) | 4 series, 148 values | A yearly mean of a monthly survey rate, outside every table's grain; the 2025 C1 and C2 values omit one month (footnote `D`). Open question 2 |
| Observation footnotes `A`, `B`, `E`, `F`, `D` | 3,902 / 1,950 / 8 / 1 / 2 rows | `A` = the null values; the others are notes on named cells (#009, #011, #039), for the dictionary |
| Series footnote `I` | 8,272 S series | Per series, not per row (#024) |
| `ce.series` `series_title`, `begin_*`, `end_*`; `ce.industry` `publishing_status`, `sort_sequence`, `selectable`; `ce.period`, `ce.seasonal`, `ce.datatype` | label tables | Derivable from the rows or constant (#004, #008, #019); `series_id` is `'CE' || S/U || industry_code || data type` (#004) |

## 5. Columns

DuckDB type / polars dtype. Nullable: only where the column says yes. Raw columns are of
`lake.raw.bls.ces.data_0_allcesseries` (`series_id`, `year`, `period`, `value`, `footnote_codes`, lineage) unless named.

### `ces.monthly` (40 columns, unchanged from V8)

| Column | DuckDB | polars | Null | From | Rule |
|---|---|---|---|---|---|
| `year` | smallint | Int16 | no | `year` | as published |
| `date` | date | Date | no | `year`, `period` | first day of month `period` (`M01`-`M12`); a period that is not a month fails the parse |
| `industry_code` | varchar | String | no | `series_id` chars 4-11 | verbatim, 8 characters (#004) |
| `industry_name` | varchar | String | no | `ce.industry.industry_name` | left-joined on `industry_code` after the pivot |
| `industry_level` | tinyint | Int8 | no | `ce.industry.display_level` | verbatim, 0-7: BLS's indentation, not NAICS depth (#019) |
| `supersector_code` | varchar | String | no | `industry_code` chars 1-2 | equal to `ce.series.supersector_code` on all 22,049 series (#004); a code prefix, not a roll-up key (#020) |
| `supersector_name` | varchar | String | no | `ce.supersector.supersector_name` | left-joined |
| `naics_code` | varchar | String | yes | `ce.industry.naics_code` | verbatim free text; `-` (37 industries, 65,080 rows) becomes null (#036) |
| `seasonally_adjusted` | boolean | Boolean | no | `series_id` char 3 | `S` true, `U` false, any other null (refused by `labels_found`) |
| `employment` | bigint | Int64 | no | type 01 | `round(value x 1000)`, jobs |
| `women_employment` | bigint | Int64 | yes | 10 | x 1000 |
| `production_employment` | bigint | Int64 | yes | 06 | x 1000 |
| `avg_weekly_hours` | double | Float64 | yes | 02 | as published |
| `avg_weekly_overtime_hours` | double | Float64 | yes | 04 | as published (manufacturing only) |
| `avg_hourly_earnings` | double | Float64 | yes | 03 | USD |
| `avg_hourly_earnings_excl_overtime` | double | Float64 | yes | 15 | USD |
| `avg_weekly_earnings` | double | Float64 | yes | 11 | USD |
| `real_avg_hourly_earnings` | double | Float64 | yes | 13 | 1982-84 USD, CPI-U (#033) |
| `real_avg_weekly_earnings` | double | Float64 | yes | 12 | 1982-84 USD, CPI-U |
| `aggregate_weekly_hours` | bigint | Int64 | yes | 56 | x 1000, hours |
| `aggregate_weekly_overtime_hours` | bigint | Int64 | yes | 58 | x 1000 |
| `aggregate_weekly_payrolls` | bigint | Int64 | yes | 57 | x 1000, USD |
| `aggregate_weekly_hours_index_2007` | double | Float64 | yes | 16 | 2007 = 100 (#032) |
| `aggregate_weekly_payrolls_index_2007` | double | Float64 | yes | 17 | 2007 = 100 |
| `production_avg_weekly_hours` | double | Float64 | yes | 07 | |
| `production_avg_weekly_overtime_hours` | double | Float64 | yes | 09 | |
| `production_avg_hourly_earnings` | double | Float64 | yes | 08 | USD |
| `production_avg_hourly_earnings_excl_overtime` | double | Float64 | yes | 33 | USD |
| `production_avg_weekly_earnings` | double | Float64 | yes | 30 | USD |
| `production_real_avg_hourly_earnings` | double | Float64 | yes | 32 | 1982-84 USD, CPI-W |
| `production_real_avg_weekly_earnings` | double | Float64 | yes | 31 | 1982-84 USD, CPI-W |
| `production_aggregate_weekly_hours` | bigint | Int64 | yes | 81 | x 1000 |
| `production_aggregate_weekly_overtime_hours` | bigint | Int64 | yes | 83 | x 1000 |
| `production_aggregate_weekly_payrolls` | bigint | Int64 | yes | 82 | x 1000, USD |
| `production_aggregate_weekly_hours_index_2002` | double | Float64 | yes | 34 | 2002 = 100 |
| `production_aggregate_weekly_payrolls_index_2002` | double | Float64 | yes | 35 | 2002 = 100 |
| `preliminary` | boolean | Boolean | no | `footnote_codes` | `P` in the list (membership, not equality) on the row's observations; all or none of them (#010) |
| `dd_effective_date` | date | Date | no | lineage | max per key; the first of the month after `date` (#041) |
| `dd_as_at_date` | timestamptz | Datetime(us, UTC) | no | lineage | max per key |
| `dd_sourced_at` | timestamptz | Datetime(us, UTC) | no | lineage | max per key |

Null measures have three causes only, none of them suppression (#012): the industry does not publish the measure
(`publishing_status` predicts it exactly, #008; a government row has 25 always-null measures, #034), the month
precedes the measure's start (all-employee hours and earnings from 2006-03, #035), or October 2025 real earnings
(#011). In the newest month a null can also mean "not yet published" (#007).

### `ces.annual` (37 columns, unchanged from V8)

`year`, the seven industry columns of `ces.monthly` (`industry_code` .. `naics_code`, same types and rules), the 27
measure columns in the same order, names, types and nullability, then the three lineage columns. No `date`,
`seasonally_adjusted` or `preliminary`. Raw: the `M13` rows of the U series of the 27 types. `dd_effective_date` is
January 1 of `year` + 1 (#028). Annual hours and earnings are BLS's weighted averages, not means of the months (#029);
the 2025 real-earnings values are 11-month averages (footnote `B`, #011).

### `ces.diffusion` (12 columns, new)

| Column | DuckDB | polars | Null | From | Rule |
|---|---|---|---|---|---|
| `year` | smallint | Int16 | no | `year` | |
| `date` | date | Date | no | `year`, `period` | as `ces.monthly` |
| `industry_code` | varchar | String | no | `series_id` chars 4-11 | `05000000` or `30000000` |
| `industry_name` | varchar | String | no | `ce.industry.industry_name` | left-joined |
| `diffusion_index_1_month` | double | Float64 | no | type 21, S | percent of industries with rising employment (unchanged counted half), seasonally adjusted |
| `diffusion_index_3_month` | double | Float64 | no | 22, S | as above |
| `diffusion_index_6_month` | double | Float64 | no | 23, S | as above |
| `diffusion_index_12_month` | double | Float64 | no | 24, U | not seasonally adjusted, BLS's method (#038) |
| `preliminary` | boolean | Boolean | no | `footnote_codes` | `P` in the list; all four spans agree (#010) |
| `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` | date, timestamptz, timestamptz | Date, Datetime(us, UTC) x2 | no | lineage | max per key |

The four measures are declared `not null`, as `employment` is: all four exist on all 860 rows (#038). A month
published with fewer spans fails `labels_found` and becomes a deliberate migration.

### `ces.collection_rates` (9 columns, new)

| Column | DuckDB | polars | Null | From | Rule |
|---|---|---|---|---|---|
| `year` | smallint | Int16 | no | `year` | |
| `date` | date | Date | no | `year`, `period` | `M01`-`M12` only |
| `collection_rate_first_closing_pct` | double | Float64 | yes | `CEU00000000C1` | percent, as published; 549 of 550 non-null |
| `collection_rate_second_closing_pct` | double | Float64 | yes | `CEU00000000C2` | 545 non-null |
| `collection_rate_third_closing_pct` | double | Float64 | yes | `CEU00000000C3` | 547 non-null |
| `private_response_rate_third_closing_pct` | double | Float64 | yes | `CEU05000000RR` | total private, from 2009-04; 209 non-null |
| `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` | date, timestamptz, timestamptz | Date, Datetime(us, UTC) x2 | no | lineage | max per key |

A row exists for every month with at least one rate observation (550, 1981-01 to 2026-10). A null is one of: not yet
closed (C2 for 2026-10, C3 and RR for 2026-09 and 2026-10), not yet started (C2 before 1981-03, RR before 2009-04),
the two absent months (C2 1982-05, C3 1981-02), or the two lapse nulls (C1 2025-10, C2 2025-09) (#039). No
`preliminary`: no rate carries `P`.

## 6. Build, checks and migration

**Build.** Lazy polars through `dd_clean._polars`: `read` with the projection and a SQL `where` on data type and period
pushed into the DuckLake scan, rules as polars expressions, `replace` once per table with `where true`. Grain: **whole
table**, in one transaction, because every upload restates every series (#013). Memory, measured on this lake (single
process, peak RSS):

| Approach for `ces.monthly` | Largest read | Peak RSS |
|---|---|---:|
| One read (8,080,164 rows x 8 columns, 373 MB) then an eager `pivot` | 8,080,164 x 8 | 3.52 GB |
| One read, then a lazy `group_by` with one `filter(...).first()` per data type | 8,080,164 x 8 | 2.87 GB |
| Four reads by year band (1939-1989, 1990-2005, 2006-2015, 2016-2026), each grouped, then concatenated: 1.19 s | 2,842,930 x 8 (2016-2026) | 1.80 GB |

The banded read is the design: under the 4 GB limit with room, and the result (808,868 x 35 before labels, 205 MB) is
written once. `ces.annual` reads 323,713 rows, `ces.diffusion` 3,440 and `ces.collection_rates` 1,852: negligible. The
label tables (`ce.industry` 850 rows, `ce.supersector` 22) are joined after the pivot.

**Checks**, plain asserts on the collected frame before `replace`:

| Check | Tables | What it guards |
|---|---|---|
| `unique_key` | all | a join fanning out |
| `labels_found` | all | only the nullable columns of section 5 are null (an unknown industry, seasonal code or a missing `employment` or diffusion span) |
| `effective_matches_period` | all | `dd_effective_date` = first of the month after `date`; January 1 of `year` + 1 in `ces.annual` (#041) |
| `values_reconcile` | all | per `year`, non-null cells in the frame = non-null raw values of the table's data types and periods (8,065,984 monthly, 323,713 annual, 3,440 diffusion, 1,850 rates on this vintage) |
| `counts_whole` | monthly, annual | no raw value of the 9 count types has a fraction after x 1,000 (#025) |
| `one_vintage` | all | one `dd_as_at_date` over the table's raw observations (#001) |
| `annual_unadjusted` | annual | no `M13` on an S series (#028) |
| `preliminary_whole_row` (new) | monthly, diffusion | `P` on all or none of a row's observations (0 mixed of 2,042 keys, #010); today a mixed row would silently read as preliminary |
| `fixed_adjustment` (new) | diffusion, collection_rates | 21-23 only S, 24 only U; C1-C3 only on `CEU00000000`, RR only on `CEU05000000` (#038, #039): these tables have no adjustment or industry column for a stray series to land in |
| A test pinning every measure column to its raw data type on hand-computed rows | all | two measures swapped, which a reconcile cannot see |

No accounting identity is asserted (#022, #030 stay reference figures), as in the patterns doc.

**Migration**: `incubator/V12__data_bls_ces_indicators.sql`, creating `lake.data.bls.ces.diffusion` and
`lake.data.bls.ces.collection_rates` with the columns of section 5, `not null` on every column not marked nullable.
`ces.monthly` and `ces.annual` keep V8's DDL; no data migration is needed, since the next build replaces both.

**Deviations from [clean-table-patterns.md](../../../../dev/clean-table-patterns.md)**:

- *One table per question an analyst asks, so a query with no filter cannot double count*: not met by `ces.monthly`
  (16.2x for 2026-09) or `ces.annual` (8.1x for 2025). Section 1 gives the measured alternatives (3.5x for a detail
  table, 8.1x for an adjusted-only table) and why a split only renames the `industry_level = 2` filter.
- *Lazy narwhals frames over DuckDB relations, used for CES*: replaced by lazy polars through `dd_clean._polars`, as
  OEWS, with the monthly read in four year bands (1.80 GB against 2.87 GB in one read). The row moves to "Used for
  QCEW" and the banded read becomes a new row.
- *Codes verbatim beside names*: `ces.collection_rates` carries no `industry_code`. The series are filed under
  `00000000` and `05000000` but measure the survey; the total-private scope of RR is in its column name (`private_`).
- *Wide, one typed column per measure*: kept; `ces.diffusion` is wide by span, because each span has exactly one
  adjustment (#038), so the S/U code is not a key there.

## 7. Reference figures

Each value measured from raw in this vintage (2026-11-10 13:30 UTC); the build must reproduce it from the target
table. Vintage-bound: the December 2026 release can revise September-October 2026, the February 2027 benchmark much
more (#013).

| # | Figure (BLS source) | Query against the target table | Value from raw |
|---:|---|---|---|
| 1 | Total nonfarm, adjusted, October 2026 ([empsit.nr0](https://www.bls.gov/news.release/empsit.nr0.htm): "rose by 165,000 in October") | `select employment - lag(employment) over (order by date), employment from ces.monthly where industry_code = '00000000' and seasonally_adjusted and date >= '2026-07-01'` | CES0000000001: 158,882 / 159,068 / 159,128 / 159,293 thousand for Jul-Oct: Aug +186,000, Sep +60,000, Oct +165,000; 2026-10 `employment` 159,293,000 |
| 2 | Total private average hourly earnings, adjusted ("increased by 14 cents, or 0.4 percent, to $38.00"; +3.1% over the year) | `select date, avg_hourly_earnings, avg_weekly_hours from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date in ('2025-10-01', '2026-09-01', '2026-10-01')` | CES0500000003: 36.85 / 37.86 / 38.00; CES0500000002: 34.2 / 34.4 / 34.4 |
| 3 | Total private average weekly earnings and production AHE, adjusted, 2026-10 (Tables B-3, B-8) | `select avg_weekly_earnings, production_avg_hourly_earnings from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date = '2026-10-01'` | CES0500000011 1,307.20; CES0500000008 32.75 |
| 4 | Table B-1, adjusted, 2026-10: total private, manufacturing, retail, health care and social assistance, federal | `select industry_code, employment from ces.monthly where seasonally_adjusted and date = '2026-10-01' and industry_code in ('05000000', '30000000', '42000000', '65620000', '90910000')` | 135,961,000; 12,681,000; 15,501,300; 24,004,600; 2,677,000 |
| 5 | Table B-1 detail, temporary help services (a level-6 industry in the first release) | `select date, seasonally_adjusted, employment from ces.monthly where industry_code = '60561320' and date >= '2026-08-01'` | S 2,513.0 / 2,507.4 / 2,526.0 thousand Aug-Oct (U Oct 2,631.2) |
| 6 | Unadjusted total nonfarm ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CEU0000000001)) | `select date, employment from ces.monthly where industry_code = '00000000' and not seasonally_adjusted and date >= '2026-09-01'` | CEU0000000001: 159,254 (Sep), 160,277 (Oct) thousand |
| 7 | Annual average total nonfarm 2025 (API, `M13`) | `select employment from ces.annual where industry_code = '00000000' and year = 2025` | 158,457 thousand |
| 8 | Total private annual averages 2025 | `select employment, avg_weekly_hours, avg_hourly_earnings, avg_weekly_earnings, real_avg_weekly_earnings, aggregate_weekly_payrolls from ces.annual where industry_code = '05000000' and year = 2025` | CEU0500000001 134,948 thousand; 02 34.3; 03 36.45; 11 1,248.86; 12 387.63; 57 168,530,592 thousand dollars |
| 9 | Real earnings, October 2026 ([realer.nr0](https://www.bls.gov/news.release/realer.nr0.htm): AE real AHE unchanged, PE real AHE +0.1%) | `select date, real_avg_hourly_earnings, production_real_avg_hourly_earnings from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date in ('2025-10-01', '2026-09-01', '2026-10-01')` | CES0500000013: null (A) / 11.26 / 11.26; CES0500000032: null (A) / 9.89 / 9.90 |
| 10 | Diffusion index, total private, 1-month span ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CES0500000021)) | `select date, diffusion_index_1_month, preliminary from ces.diffusion where industry_code = '05000000' and date >= '2026-08-01'` | 59.4 / 54.2 (P) / 57.6 (P); manufacturing (CES3000000021) 68.8 / 51.4 / 62.5 |
| 11 | 12-month diffusion, total private, 2026-10 | `select diffusion_index_12_month from ces.diffusion where industry_code = '05000000' and date = '2026-10-01'` | CEU0500000024 51.8 |
| 12 | Collection rates | `select * from ces.collection_rates where date >= '2026-08-01' order by date` | C1 64.7 / 53.1 / 59.7; C2 90.6 / 86.5 / null; C3 91.1 / null / null; RR 42.8 / null / null (Aug / Sep / Oct) |
| 13 | 3-month average change, October 2026 (left in raw; must recompute) | `select round((employment - lag(employment, 3) over (order by date)) / 3000.0) from ces.monthly where industry_code = '00000000' and seasonally_adjusted qualify date = '2026-10-01'` | CES0000000026 137; CES0500000026 126 |
| 14 | March 2025 benchmark levels ([cesbmart](https://www.bls.gov/web/empsit/cesbmart.htm)) | `select seasonally_adjusted, employment from ces.monthly where industry_code = '00000000' and date = '2025-03-01'` | U 157,540 thousand, S 158,377 thousand; total private U 133,646, manufacturing U 12,620, government U 23,894 |
| 15 | Total private aggregates, adjusted, 2026-10 | `select aggregate_weekly_payrolls, aggregate_weekly_hours_index_2007 from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date = '2026-10-01'` | CES0500000057 177,728,204 thousand dollars; CES0500000016 117.4 |
| 16 | The supersector identity | `select sum(employment) from ces.monthly where seasonally_adjusted and industry_level = 2 and date = '2026-10-01'` | 159,293 thousand = CES0000000001 |

## 8. Open questions for the owner

1. **A `latest` convenience table or view.** The design answers "latest" with `where preliminary` (two months side by
   side, BLS's own layout). A per-measure "latest value and its month" needs `max_by` per column (section 4). A view
   `ces.latest` with one row per `(industry_code, seasonally_adjusted)` and the latest value of each measure would be
   trivial to read but would mix months within a row (October employment beside September hours for 106 of the 175
   October industries, #007), unless each measure carries its own month. Add it, or keep `where preliminary`?
2. **Collection-rate annual averages** (148 values): leave in raw, or add an annual grain to `ces.collection_rates`
   (a `year`-keyed second table, for 4 series)?
3. **Vintages.** First-print questions ("how much was last month revised?") need every upload kept, keyed by
   `dd_as_at_date` (two uploads a month, #002), a product the patterns doc lists as not done. Worth starting now that
   the lake holds none (#003)?
4. **A summable supersector table.** If the 16.2x unfiltered sum in `ces.monthly` is judged too risky, a small
   `ces.supersector` table (the 11 level-2 rows plus total nonfarm, both adjustments, about 23k rows) would duplicate
   rows of `ces.monthly` for the one additive question. Rejected here as duplication; the owner may weigh the trap
   differently.
