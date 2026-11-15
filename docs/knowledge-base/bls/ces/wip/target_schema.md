# CES clean tables: target schema (built as the V12 proof of concept)

The target shape of `lake.data.bls.ces` at the OEWS by-question standard, from the verified claims in
[verified_claims.jsonl](verified_claims.jsonl) (cited as `#001`..`#048`). Built by the proof-of-concept pipeline
(`incubator/V12__data_bls_ces_by_question.sql`, `dd_clean/bls/_ces.py`): every row count, null count and reference
figure below is reproduced by the built tables, and an independent SQL rebuild from raw matches them cell for cell.
Where the build departs from this design, section 6 says so (*Build deviations*). Every number was measured on this worktree's lake, which holds one raw
vintage, `dd_as_at_date` 2026-11-10 13:30 UTC: the Real Earnings upload for October 2026, 8,404,025 observations on
22,049 series (#001). It is not the 2026-11-06 Employment Situation upload the current
[clean_tables.md](../clean_tables.md) was measured on; the two differ only by the 296 October 2026 real-earnings
values (#001, #002). Tables are written `ces.<table>` for `lake.data.bls.ces.<table>`, and S / U are BLS's seasonal
codes (adjusted / not adjusted).

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, all | Rows, latest period | Columns | Replaces |
|---|---|---|---|---:|---:|---:|---|
| `ces.monthly` | An industry's jobs, hours and earnings, month by month (Employment Situation tables B-1 to B-8, the Real Earnings release) | `(date, industry_code, seasonally_adjusted)` | `data_0_allcesseries`, the 27 measure data types, periods `M01`-`M12` | 808,868 | 350 (2026-10); 1,692 (2026-09) | 41 | kept: V8's table and grain; industry columns revised (section 5) |
| `ces.annual` | An industry's annual averages as BLS publishes them | `(year, industry_code)` | the same 27 data types, period `M13` | 33,152 | 850 (2025) | 40 | kept: V8's table and grain; industry columns revised, two columns added (section 5) |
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
| Keep `ces.monthly` and `ces.annual`? | **Kept at the same grain and rows; the industry columns are revised** (the next three rows) and `ces.annual` gains two columns | They already meet the per-cell standard: one row per published cell, wide typed self-describing measure columns, whole units for every count (#025), codes beside names, only measures and the NAICS columns nullable (plus `supersector_code` on levels 0-1, below), nothing imputed, lineage last, one row per raw `01` observation with no measure orphaned (#040). Every cell of the 27 measure types is in them (cell accounting, section 2). What was missing is around them: the two kinds of series they leave out that the release publishes and no table can recompute (diffusion indexes, collection rates), and a verified knowledge base. The build moves from narwhals to lazy polars (section 6) |
| One table per question vs. one hierarchy behind `display_level` | **`ces.monthly` keeps every industry level and both adjustments in one table** (a deviation, section 5) | The question is per industry: every query names an `industry_code`. Splitting does not make detail additive: the level-3 to 7 rows overlap (alternative aggregates at the same level, #021, #019), so a "detail" table still sums to 559,584,000 for 2026-09 adjusted (3.5x), and an adjusted-only table still sums to 1,286,934,000 (8.1x). The only additive slice is `display_level = 2` within one adjustment, exact in all 2,108 (month, adjustment) groups since 1939 (#022). A split would move that one filter into a table name and make B-1, one BLS hierarchy, three tables |
| Supersector column | **`supersector_code` is the industry's level-2 parent, an 8-character `industry_code`** (`30000000`), with its `supersector_name`; null for the 5 industries at levels 0-1. Replaces V8's 2-character code prefix | V8's prefix is not a roll-up: `ce.supersector` names 22 prefixes, and Manufacturing and Trade, transportation, and utilities split into 31, 32 and 41-44, so `group by supersector_name` for 2026-09 adjusted gave 'Manufacturing' 12,662,000 from 1 row beside 'Durable Goods' 31,573,000 from 129 rows. The nearest `display_level = 2` row at or before an industry in `sort_sequence` maps all 845 industries at levels 2-7 to exactly one of the 11 supersectors (`30000000` takes prefixes 30-32, 206 industries; `40000000` takes 40-44, 186; every other parent one prefix) (#047), as OEWS's `sector_code` names a real parent. The 5 industries at levels 0-1 contain several supersectors, so they have none: a null, not a made-up self-parent. Grouping by it still sums the whole subtree unless `display_level = 2` is also filtered |
| Names shared with OEWS and QCEW | **`display_level` (BLS's name, tinyint 0-7) instead of `industry_level`; BLS's free text as `naics_text`; a new `naics_code` in the OEWS form** | In `lake.data.bls.oews` and `lake.data.bls.qcew`, `industry_level` is text (`sector`, `naics3`-`naics6`) and `naics_code` the 6-character workbook form (`336400`, `31-33`) (V9, V10 DDL). CES's integer indentation and free text (`3364`, `3361,2,3`, `part 2382`) under the same names would make a cross-dataset join or filter silently empty. `naics_code` is filled only where it is unambiguous: plain 3-6 digit codes right-padded with zeros to 6, 2-digit codes as written, and `30000000` / `42000000` / `43000000` as `31-33` / `44-45` / `48-49`; 706 of 850 industries, one industry per code (#048). `industry_code` stays CES's 8-digit code and is not QCEW's `industry_code` (`31-33`, `1012`): the docs say so |
| Seasonal adjustment | **Key column `seasonally_adjusted`**, as now | Pattern row "a variant that is a separate estimate as a key column". 8 industries are unadjusted-only and 90919999 starts two months earlier adjusted (#027): paired columns would leave 2,474 rows without a twin |
| Latest data | **No separate table: `where preliminary` is the latest release** | Footnote P is on exactly the two months the latest release estimates for the first or second time (#010). `select * from ces.monthly where preliminary` returns 2,042 rows (all 1,692 of 2026-09, all 350 of 2026-10) holding all 23,858 of the release's new measure cells (22,024 + 1,834, #007), in the layout of BLS's own B tables (October blank where BLS has not published). A `max(date)` filter is wrong: the newest month covers 175 of 850 industries and, within those, hours and earnings mostly stop at September (#006, #007). Open question 1 |
| Diffusion indexes | **New table `ces.diffusion`, wide by span** | A question the release answers ("how broad-based is job growth") that the clean tables cannot: BLS computes them over a 4-digit industry list not in the lake (#038). 2 industries x 430 months, all four spans on every one (860 of 860), P on all four or none (#010). As `ces.monthly` columns they would be null on 848 of 850 industries |
| Collection and response rates | **New table `ces.collection_rates`, one row per month** | They describe the survey, not the industry code they are filed under (#039), so they cannot be industry columns. The four rates share a unit (percent) and a month; with one row per month, a rate missing for a month is a null in its column |
| Quarterly averages (19, 20, 25, 36, 37) and the 3-month average change (26) | **Left in raw** | Every one of their 4,988 values recomputes exactly from the adjusted monthly columns (#037): pattern row "derived columns that recompute exactly are left in raw" |
| Series footnote `I` | **Left in raw**, as now | A per-series attribute (all S series of 257 industries, some of 548, none of 37: #024), so it fits no row of a per-industry table |
| Footnotes `A`, `B`, `E`, `F`, `D` | **`B` becomes `ces.annual.real_earnings_omit_october`; the others are not columns** | `B` marks the 2025 annual real-earnings averages (types 12, 13, 31, 32) as 11-month averages, on all 1,950 of them and no other value (#011): without a column a 2024-to-2025 comparison silently mixes definitions. It covers those four columns of a row, all or none (550 rows of 2025, every one with all its real-earnings cells marked), so the flag is named after them. `A` is exactly the null values (#011), `E`/`F` on 8 collection-rate cells, `D` on two `M13` cells this design leaves out (#009, #039): facts about named cells, for the dictionary |
| Annual table's adjustment | **Constant column `seasonally_adjusted`, always false** | `M13` exists only on U series (#028); averaging S months does not give it (#029). Without the column, the natural join `ces.monthly join ces.annual using (industry_code, year)` fans out over both adjustments: 24 rows for total nonfarm 2025, 20,304 for all of 2025 against 850 annual rows. With it, `using (industry_code, year, seasonally_adjusted)` returns the 12 unadjusted months (10,200 rows for 2025). Not part of the key |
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
| `ces.monthly` | `sum(employment)` for 2026-10: 2,185,083,300 over 350 rows (13.7x); for 2026-09: 2,580,173,000 over 1,692 rows (16.2x) | Total nonfarm adjusted 2026-10: 159,293,000 (`where seasonally_adjusted and display_level = 2` gives exactly 159,293,000; unadjusted, 160,277,000 = `CEU0000000001`) | `seasonally_adjusted`: two estimates of the same jobs. `supersector_code`: a group holds its parent row and every level below it. `display_level`: 0 is total nonfarm, 1 four overlapping aggregates (409,094,000 for 2026-09 S), 2 the 11 supersectors (an exact partition, #022), 3-7 partial and overlapping (alternative aggregates beside their parts, #021; levels that skip, #019). Totals are rows: read them, do not rebuild them |
| `ces.annual` | `sum(employment)` for 2025: 1,285,440,600 over 850 rows (8.1x) | 158,457,000 (`CEU0000000001` `M13`) | `display_level` as above; `display_level = 2` gives 158,458,000, 1,000 over, because each annual average is rounded on its own (#030) |
| `ces.diffusion` | No additive measure: values are percentages of industries. Two rows a month | 2026-10: total private 1-month 57.6 | `industry_code`: `30000000` (manufacturing) industries are also in `05000000`'s index; never average across rows |
| `ces.collection_rates` | One row per month, no additive measure | 2026-10 C1 59.7 | Nothing: the key is the month |

## 4. The latest data, and what is not reachable

Trivial queries for the latest release (the 2026-11-10 vintage):

- `select * from lake.data.bls.ces.monthly where preliminary`: 2,042 rows, the release's September (second estimate for
  the 175 headline industries, first publication for the others, #010) and October (first estimate, 175 industries per
  adjustment). Add `and display_level <= 2 and seasonally_adjusted` for the 16 headline rows a month.
- The latest value of one measure, with its month:
  `select industry_code, seasonally_adjusted, max(date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings_date, max_by(avg_hourly_earnings, date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings from lake.data.bls.ces.monthly where preliminary group by all`.
  The latest month differs by industry and by measure: of the 1,692 (industry, adjustment) pairs, AHE ends in
  2026-10 for 76, in 2026-09 for 1,022 and is absent for 594 (#007). Without the date column, `05000000` S reads 38.00
  (October) beside `60561320` S 27.34 (September) with nothing to tell them apart.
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
| Observation footnotes `A`, `E`, `F`, `D` (`B` is `real_earnings_omit_october`) | 3,902 / 8 / 1 / 2 rows | `A` = the null values; the others are notes on named cells (#009, #011, #039), for the dictionary |
| Series footnote `I` | 8,272 S series | Per series, not per row (#024) |
| `ce.series` `series_title`, `begin_*`, `end_*`; `ce.industry` `publishing_status`, `sort_sequence` (used only to derive `supersector_code`), `selectable`; `ce.supersector` (its 2-character prefixes); `ce.period`, `ce.seasonal`, `ce.datatype` | label tables | Derivable from the rows or constant (#004, #008, #019); `series_id` is `'CE' || S/U || industry_code || data type` (#004) |

## 5. Columns

DuckDB type / polars dtype. Nullable: only where the column says yes. Raw columns are of
`lake.raw.bls.ces.data_0_allcesseries` (`series_id`, `year`, `period`, `value`, `footnote_codes`, lineage) unless named.

### `ces.monthly` (41 columns: V8's, with the industry columns revised)

| Column | DuckDB | polars | Null | From | Rule |
|---|---|---|---|---|---|
| `year` | smallint | Int16 | no | `year` | as published |
| `date` | date | Date | no | `year`, `period` | first day of month `period` (`M01`-`M12`); a period that is not a month fails the parse |
| `industry_code` | varchar | String | no | `series_id` chars 4-11 | verbatim, 8 characters (#004) |
| `industry_name` | varchar | String | no | `ce.industry.industry_name` | left-joined on `industry_code` after the pivot |
| `display_level` | tinyint | Int8 | no | `ce.industry.display_level` | verbatim, 0-7: BLS's indentation, not NAICS depth (#019). Renamed from V8's `industry_level`, which is text with another scale in OEWS and QCEW |
| `supersector_code` | varchar | String | yes | `ce.industry` | the `industry_code` of the industry's level-2 parent: the last `display_level = 2` row at or before it in `sort_sequence` (#047); one of the 11 level-2 codes (`10000000` .. `90000000`), equal to `industry_code` on those 11. Null exactly on the 5 industries at levels 0-1 (`00000000`, `05000000`-`08000000`; 10,540 rows), which contain several supersectors. Not V8's 2-character prefix (#020) |
| `supersector_name` | varchar | String | yes | `ce.industry.industry_name` of the parent | null exactly where `supersector_code` is |
| `naics_code` | varchar | String | yes | `ce.industry.naics_code` | the OEWS / QCEW form, only where unambiguous (#048): a plain 3-6 digit code right-padded with `0` to 6 characters (`3364` -> `336400`, `56132` -> `561320`), a 2-digit code as written (`23`), and `30000000` / `42000000` / `43000000` -> `31-33` / `44-45` / `48-49`. Null for lists, `part` codes and `-` otherwise (144 industries, 152,238 rows). Unique per industry where not null (706 codes) |
| `naics_text` | varchar | String | yes | `ce.industry.naics_code` | BLS's free text verbatim (`3361,2,3`, `part 2382`); `-` (37 industries, 65,080 rows) becomes null (#036). V8's `naics_code`, renamed |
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

### `ces.annual` (40 columns: V8's 37, with the industry columns revised, plus two)

In order: `year`; the seven industry columns of `ces.monthly` (`industry_code`, `industry_name`, `display_level`,
`supersector_code`, `supersector_name`, `naics_code`, `naics_text`, same types and rules); `seasonally_adjusted`; the
27 measure columns in the same order, names, types and nullability; `real_earnings_omit_october`; the three lineage
columns. No `date` or `preliminary`. Raw: the `M13` rows of the U series of the 27 types. `dd_effective_date` is
January 1 of `year` + 1 (#028). Annual hours and earnings are BLS's weighted averages, not means of the months (#029).
`supersector_code` is null on 435 rows (levels 0-1), `naics_code` on 6,334.

| Column | DuckDB | polars | Null | From | Rule |
|---|---|---|---|---|---|
| `seasonally_adjusted` | boolean | Boolean | no | `series_id` char 3 | always false (`annual_unadjusted`); there so that `using (industry_code, year, seasonally_adjusted)` joins `ces.monthly`'s unadjusted months only. Not in the key |
| `real_earnings_omit_october` | boolean | Boolean | no | `footnote_codes` of types 12, 13, 31, 32 | `B` in the list on the row's real-earnings observations (all or none of them): the four real-earnings columns are 11-month averages, October missing because its CPI was never collected (#011). True on 550 rows, all 2025 (every 2025 row with a real-earnings value); false elsewhere |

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
| One read (8,069,884 rows x 8 columns, 372 MB) then an eager `pivot` | 8,069,884 x 8 | 3.50 GB |
| One read, then a lazy `group_by` with one `filter(...).first()` per data type (streaming engine) | 8,069,884 x 8 | 2.90 GB |
| Four reads by year band (1939-1989, 1990-2005, 2006-2015, 2016-2026), each grouped, then concatenated: 1.14 s | 2,842,930 x 8 (2016-2026) | 1.77 GB |

All three push the same filter into the scan (the 27 measure types, `period <> 'M13'`); the bands read 356,802 /
2,247,888 / 2,622,264 / 2,842,930 rows, 8,069,884 in all.

The banded read is the design: under the 4 GB limit with room, and the result (808,868 x 35 before labels, 205 MB) is
written once. `ces.annual` reads 323,713 rows, `ces.diffusion` 3,440 and `ces.collection_rates` 1,852: negligible. The
label table (`ce.industry`, 850 rows, with each industry's parent and NAICS columns derived on it first) is joined after the pivot.

**Checks**, plain asserts on the collected frame before `replace`:

| Check | Tables | What it guards |
|---|---|---|
| `unique_key` | all | a join fanning out |
| `known_data_types` (new, review) | all | every raw data type is one a table takes or one of the six kept in raw (`CES_RAW_ONLY`: 19, 20, 25, 26, 36, 37), so a type BLS adds fails the build instead of reaching no table (41 types on this vintage) |
| `labels_found` | all | only the nullable columns of section 5 are null (an unknown industry, seasonal code or a missing `employment` or diffusion span) |
| `supersector_parent` (new) | monthly, annual | `supersector_code` is one of the 11 `display_level = 2` codes on every row at levels 2-7, the one the industry's code prefix names (`30000000` for 30-32, `40000000` for 40-44, else the prefix's own), and null exactly on levels 0-1 (#047); a new level-2 row or a re-sorted `ce.industry` fails it |
| `naics_code_unique` (new) | monthly, annual | at most one `industry_code` per non-null `naics_code` (706 codes, #048), so a join to OEWS cannot fan out |
| `effective_matches_period` | all | `dd_effective_date` = first of the month after `date`; January 1 of `year` + 1 in `ces.annual` (#041) |
| `values_reconcile` | all | per `year`, non-null cells in the frame = non-null raw values of the table's data types and periods (8,065,984 monthly, 323,713 annual, 3,440 diffusion, 1,850 rates on this vintage); raw is counted in one read of `year` and `value`, not in the build's year bands, so a year no band reads fails |
| `counts_whole` | monthly, annual | no raw value of the 9 count types has a fraction after x 1,000 (#025) |
| `one_vintage` | all | one `dd_as_at_date` and `dd_sourced_at` over the table's raw observations and the built rows (#001) |
| `annual_unadjusted` | annual | no `M13` on an S series (#028), so the constant `seasonally_adjusted = false` is true |
| `footnote_b_scoped` (new) | annual | `B` only on `M13` of types 12, 13, 31, 32, and on all or none of a row's such observations (#011); anything else would make `real_earnings_omit_october` describe the wrong cells |
| `preliminary_whole_row` (new) | monthly, diffusion | `P` on all or none of a row's observations (0 mixed of 2,042 keys, #010); today a mixed row would silently read as preliminary |
| `fixed_adjustment` (new) | diffusion, collection_rates | 21-23 only S, 24 only U; C1-C3 only on `CEU00000000`, RR only on `CEU05000000` (#038, #039): these tables have no adjustment or industry column for a stray series to land in |
| A test pinning every measure column to its raw data type on hand-computed rows | all | two measures swapped, which a reconcile cannot see |
| A test pinning `naics_code` and `supersector_code` on hand rows: `3364` -> `336400`, `56132` -> `561320`, `23` -> `23`, `236118` -> `236118`, `30000000` -> `31-33`, `42000000` -> `44-45`, `3361,2,3` and `part 2382` -> null; `31336100` -> `30000000`, `41423000` -> `40000000`, `05000000` -> null | monthly, annual | a padding or parent rule drifting |

No accounting identity is asserted (#022, #030 stay reference figures), as in the patterns doc.

**Build deviations** (the proof of concept against the design above):

- *Read*: the proof of concept read `ces.monthly`'s 8,069,884 observations in one read (4.0-4.4 GB peak RSS with its
  checks). The optimisation stage reads them in the four year bands above, as designed, and reproduces the four tables
  exactly (row count, a hash of every row and every column's nulls). Each band is merged by spreading each observation to
  its measure's column and taking one `max` per column (a `filter(...).max()` per data type held more), then collected
  before the next is read; the checks reduce each band of raw observations to its offending rows the same way. Measured
  with `/usr/bin/time -v` (2026-11-15, `dd-clean bls build <table>`, checks included): `ces.monthly` 2.0-2.2 GB in about
  4 s, bounded by the largest band (2,842,930 rows x 8 columns, 2016 on) and its 27-column merge; `ces.annual` 0.55 GB,
  `ces.diffusion` and `ces.collection_rates` 0.25 GB each, read whole (four reads cost them 45 MB more). Also measured,
  and not taken: the streaming engine (no gain), matching footnotes by regex instead of splitting them (0.07 GB), and
  bands of 8 / 4 / 2 years after 1990 (the merge alone at 1.54 / 1.34 / 1.21 GB against 1.74 GB, for 0.05 / 0.2 / 0.7 s
  more and up to 20 reads): the four designed bands keep the build well inside the 10 GB a process may use.
- *`supersector_parent`* also checks the code prefix (the rule #047 measured with 0 mismatches). As first written the
  check could not see a re-sorted `ce.industry`: moving `65000000` to the front made `65621100`'s nearest level-2 row
  `60000000`, still one of the 11 codes, so the check passed on a wrong parent. With the prefix rule it fails.
- *`fixed_adjustment`* runs right after `unique_key`: a stray series (a `CEU..21`, a `C1` under another industry) is
  dropped by the pivot, so `values_reconcile` would otherwise fail first and name it only as a count.
- *One snapshot* (review): every read of a build (the bands, `ce.industry`, the checks' raw re-reads) is of the lake
  snapshot the build started on (DuckLake `at (version => n)`, `CesBuild.version`). Unpinned, a fetch committed by
  another process between two band reads wrote `ces.monthly` from two uploads with every check passing, since each
  check re-read raw at its own, later snapshot.
- *`ces.annual.seasonally_adjusted`* is derived from the series code like `ces.monthly`'s (`U` false), not written as a
  literal; `annual_unadjusted` (no `M13` on a series whose code is not `U`) makes it always false.

**Migration**: `incubator/V12__data_bls_ces_by_question.sql`. It drops and recreates `lake.data.bls.ces.monthly` and
`lake.data.bls.ces.annual` with the columns of section 5 (renames `industry_level` -> `display_level` and
`naics_code` -> `naics_text`, a new `naics_code`, `supersector_code` / `supersector_name` redefined and nullable, and
in `annual` the two new columns), and creates `lake.data.bls.ces.diffusion` and `lake.data.bls.ces.collection_rates`;
`not null` on every column not marked nullable. No data migration: the next build replaces every table whole.
`clean_tables.md` must then say that `supersector_code` is the level-2 parent (grouping by it sums the whole subtree
unless `display_level = 2` is also filtered), that CES `industry_code` is not QCEW's, and that `naics_code` joins
`oews.national_industry.naics_code` like for like only by ownership: every CES industry with a `naics_code` is private
(#049) while OEWS's 611xxx / 622xxx `national_industry` rows are all-owner, so those join
`oews.national_ownership` with `ownership = 'private'` (and QCEW its private rows). The join coverage is unmeasured
(this worktree's OEWS tables are empty); its measurement on the main lake includes the 61, 62, 611xxx and 622xxx codes.

**Deviations from [clean-table-patterns.md](../../../../dev/clean-table-patterns.md)**:

- *One table per question an analyst asks, so a query with no filter cannot double count*: not met by `ces.monthly`
  (16.2x for 2026-09) or `ces.annual` (8.1x for 2025). Section 1 gives the measured alternatives (3.5x for a detail
  table, 8.1x for an adjusted-only table) and why a split only renames the `display_level = 2` filter.
- *Lazy narwhals frames over DuckDB relations, used for CES*: replaced by lazy polars through `dd_clean._polars`, as
  OEWS, with the monthly read in four year bands (2.0-2.2 GB with its checks against 4.0-4.4 GB in one read). The row moves to "Used for
  QCEW" and the banded read becomes a new row.
- *Codes verbatim beside names*: `ces.collection_rates` carries no `industry_code`. The series are filed under
  `00000000` and `05000000` but measure the survey; the total-private scope of RR is in its column name (`private_`).
- *Only measures are nullable*: `supersector_code` / `supersector_name` (levels 0-1, which contain several
  supersectors) and `naics_code` (a list or `part` code) are derived columns that are null where no single value
  exists; `naics_text` is the free text whose sentinel `-` becomes null.
- *Translating codes to a canonical scheme, every rule leaving an unknown code null for `labels_found`*: `naics_code` is a
  second translation (after `oews.series`), into the OEWS form, and its null is by design, so no check refuses an
  unknown shape; `naics_code_unique` and the hand-row test guard it instead. `labels_found` refuses an unknown
  industry, seasonal code or level; `known_data_types` an unknown data type.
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
| 13 | 3-month average change, October 2026 (left in raw; must recompute) | `select industry_code, round((employment - lag(employment, 3) over (partition by industry_code order by date)) / 3000.0) from ces.monthly where industry_code in ('00000000', '05000000') and seasonally_adjusted qualify date = '2026-10-01'` | CES0000000026 137; CES0500000026 126 |
| 14 | March 2025 benchmark levels ([cesbmart](https://www.bls.gov/web/empsit/cesbmart.htm)) | `select industry_code, seasonally_adjusted, employment from ces.monthly where industry_code in ('00000000', '05000000', '30000000', '90000000') and date = '2025-03-01'` | total nonfarm U 157,540 thousand, S 158,377 thousand; total private U 133,646, manufacturing U 12,620, government U 23,894 |
| 15 | Total private aggregates, adjusted, 2026-10 | `select aggregate_weekly_payrolls, aggregate_weekly_hours_index_2007 from ces.monthly where industry_code = '05000000' and seasonally_adjusted and date = '2026-10-01'` | CES0500000057 177,728,204 thousand dollars; CES0500000016 117.4 |
| 16 | The supersector identity | `select sum(employment) from ces.monthly where seasonally_adjusted and display_level = 2 and date = '2026-10-01'` | 159,293 thousand = CES0000000001 |
| 17 | Supersector parents (#047) | `select supersector_code, count(distinct industry_code) from ces.monthly group by 1 order by 1` | null 5; `10000000` 22, `20000000` 52, `30000000` 206, `40000000` 186, `50000000` 27, `55000000` 64, `60000000` 102, `65000000` 72, `70000000` 45, `80000000` 48, `90000000` 21 |
| 18 | NAICS bridge (#048) | `select naics_code, industry_code from ces.annual where year = 2025 and naics_code in ('23', '31-33', '336400', '561320')` | `23` 20000000; `31-33` 30000000; `336400` 31336400; `561320` 60561320 |
| 19 | Footnote `B` | `select year, count(*) from ces.annual where real_earnings_omit_october group by 1` | 2025: 550 |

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

## 9. Review

Two critics (analyst, fidelity) reviewed the first draft. Every finding was reproduced on this lake before it was acted on:

1. **Supersector prefix is not a roll-up (analyst, major): accepted.** Reproduced: for 2026-09 S, `group by supersector_code` gave Construction 38,195,900 over 44 rows, 'Manufacturing' 1 row and 'Durable Goods' 129 rows; `ce.supersector` has 22 codes. `supersector_code` / `supersector_name` are now the level-2 parent from `sort_sequence` (#047, 845 industries to 11 parents, 0 mismatches against the prefix sets), null on the 5 level-0/1 industries rather than a self-parent, with a `supersector_parent` check.
2. **Names shared with OEWS / QCEW mean different things (analyst, major): accepted.** Reproduced: V9/V10 declare `industry_level` varchar and OEWS `naics_code` 6-character; CES lengths 2-6 are 15/73/216/268/131. `industry_level` -> `display_level`, free text -> `naics_text`, and a new `naics_code` in the OEWS form for the 706 unambiguous industries, unique (#048), pinned by a hand-row test. The join to OEWS itself could not be measured (OEWS tables empty here), which the docs state instead of claiming coverage.
3. **Latest-value query hides the month (analyst, minor): accepted.** Reproduced 1,022 / 76 / 594 pairs ending September / October / never, 38.00 (Oct) beside 27.34 (Sep). The query in section 4 now returns `avg_hourly_earnings_date`, and the text says the latest month differs by industry and measure.
4. **2025 annual real earnings are 11-month averages with no mark (analyst, minor): accepted with a corrected count.** `B` is on all 1,950 2025 real-earnings averages and nothing else, all or none per row. The flag `real_earnings_omit_october` is true on 550 rows, not the finding's 549: 549 rows have all-employee real earnings and one more has production real earnings only. Guarded by `footnote_b_scoped`.
5. **Monthly-to-annual join fans out over adjustments (analyst, minor): accepted.** Reproduced 24 rows and 3,802,968,000 for total nonfarm 2025, 20,304 rows for all of 2025. `ces.annual.seasonally_adjusted` (constant false) makes the three-column join return 10,200 rows (850 x 12).
6. **Memory baseline measured a different read (fidelity, minor): accepted.** Re-measured all three approaches with the same pushed-down filter (8,069,884 x 8): eager pivot 3.50 GB, one-read lazy group_by 2.90 GB, banded 1.77 GB in 1.14 s. The design is unchanged.
7. **"Seven" industry columns of `ces.annual` were six (fidelity, minor): accepted, and resolved by fix 2.** With `naics_text` added there are now seven, listed by name; `ces.annual` is 40 columns (year + 7 + `seasonally_adjusted` + 27 + flag + 3).
8. **Reference figures #13 and #14 could not return their listed values (fidelity, minor): accepted.** Reproduced 137 / 126 and the March 2025 levels from raw. #13 is partitioned and filters both industries; #14 filters the four industries it lists.
