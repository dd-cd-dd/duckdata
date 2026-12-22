# CES clean tables: how they are derived

Why `data.bls.ces` is four tables, the rules that turn a raw observation into a cell of one, and how to query them
without double counting. Columns, row counts and spans are in the
[clean data dictionary](ces_clean_data_dictionary.md); codes in
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md); what the measures mean and how BLS revises them in
[methodology_and_comparability.md](methodology_and_comparability.md). The build is `dd_clean/bls/_ces.py`, the DDL
`incubator/V12__data_bls_ces_by_question.sql`; patterns shared with every other clean table are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md). Naming and the reference vintage are in the
[README](README.md).

| Table | Analyst question |
|---|---|
| `monthly` | An industry's jobs, hours and earnings, month by month (Employment Situation tables B-1 to B-8, the Real Earnings release) |
| `annual` | An industry's annual averages as BLS publishes them |
| `diffusion` | How broad-based job growth is |
| `collection_rates` | How complete the sample behind a month's estimate was |

## Decisions

| Question | Decision | Why |
|---|---|---|
| Tables | **Four, one per question**; `monthly` keeps every industry level and both adjustments | Every query names an `industry_code`. Splitting by level would not make detail additive: levels 3-7 overlap ([what adds up](#what-adds-up)) |
| A second grain | **`annual`, BLS's annual averages (`M13`)** | Monthly cannot reproduce them: annual hours and earnings are weighted ([annual averages](methodology_and_comparability.md#annual-averages-m13)) |
| Diffusion indexes and survey rates | **Tables of their own** | No table can recompute them, and as `monthly` columns they would be null on 848 of 850 industries |
| Shape | **Wide: one typed column per measure, all 27 per-industry data types** | A row is one line of a BLS table. The aggregates and indexes are kept because they do not recompute: BLS derives them from unrounded estimates, so `aggregate_weekly_hours` differs from `employment x avg_weekly_hours` by up to 0.15% (0.45% for production employees) |
| Seasonal adjustment | **A key column, `seasonally_adjusted`** | The two are separate estimates; 8 industries exist only unadjusted. Every query filters it |
| Units | **Whole units, `bigint`, for everything BLS publishes in thousands**: three employment columns in jobs, four aggregate-hours columns in hours, two payroll columns in dollars | `159293.0` is not jobs; `data.bls.oews.*` stores jobs. The conversion is exact: no such value has more than one decimal |
| Month | **`date`, the first of the month, plus `year`** | `year` joins `annual` and OEWS. No `month` column: `month(date)` |
| Measure names | **Employee group and base year in the name** (`production_avg_hourly_earnings`, `aggregate_weekly_hours_index_2007`) | No prefix is all employees. The twelve `production_` columns mirror the twelve all-employee hours and earnings columns. All-employee indexes are 2007 = 100, production ones 2002 = 100 |
| Names shared with OEWS and QCEW | **`display_level`, `naics_text`, `naics_code`** | `naics_code` is in the OEWS workbook form (`336400`, `31-33`) and `naics_text` is BLS's text (QCEW's unpadded form where it is one code), so a cross-dataset join is not silently empty. `industry_code` stays CES's 8-digit code: it is not QCEW's `industry_code` |
| Parent column | **`supersector_industry_code`: the level-2 parent, an 8-character `industry_code`**; null on the 5 industries at levels 0-1 | The 2-character code prefix is not a roll-up: manufacturing splits into prefixes 31 and 32, trade, transportation and utilities into 41-44. No immediate parent: BLS's file has none ([identifiers](identifiers_and_crosswalks.md#display_level-and-sort_sequence)) |
| Latest data and flags | **`where preliminary` is the latest release** (`monthly`, `diffusion`); **`real_earnings_omit_october`** (`annual`) | Footnote `P` is on every observation of a row or none, on exactly the two months the latest release estimates. A `max(date)` filter is wrong ([the latest data](#the-latest-data)) |
| `annual.seasonally_adjusted` | **Kept, always false** | So that `join ... using (industry_code, year, seasonally_adjusted)` takes the 12 unadjusted months instead of fanning out over both adjustments |
| History | **None: a build replaces the whole table** | Every CES upload restates every series, so rows kept from an earlier build would mix vintages inside one series |

## Which raw row lands in which table

Every raw observation lands in at most one table, and the 8,404,025 (2026-11-10 upload) account exactly:

| Raw rows (data type, period) | Table | Rows | Values |
|---|---|---:|---:|
| 27 measure types, `M01`-`M12` | `monthly`, one cell per observation | 8,069,884 | 8,065,984; 3,900 null (October 2025 real earnings, footnote `A`) |
| 27 measure types, `M13` | `annual` | 323,713 | 323,713 |
| 21, 22, 23 (adjusted series), 24 (unadjusted series) | `diffusion` | 3,440 | 3,440 |
| C1, C2, C3 (`CEU00000000`), RR (`CEU05000000`), `M01`-`M12` | `collection_rates` | 1,852 | 1,850; 2 null (C1 2025-10, C2 2025-09, footnote `A`) |
| 19, 20, 25, 26, 36, 37 (`CES_RAW_ONLY`) | none: they recompute ([deliberately not done](#deliberately-not-done)) | 4,988 | |
| C1, C2, C3, RR, `M13` | none: outside every grain | 148 | |
| **Total** | | **8,404,025** | |

The 27 measure types (`CES_MEASURES`, in column order) are 01, 10, 06; 02, 04, 03, 15, 11, 13, 12, 56, 58, 57, 16, 17;
07, 09, 08, 33, 30, 32, 31, 81, 83, 82, 34, 35. A `monthly` row exists for each (adjustment, industry, month) with an
employment (01) observation, and every other measure observation has one (0 orphans).

## Rules column by column

Where a column is not BLS's value as published. Semantics are in the [dictionary](ces_clean_data_dictionary.md).

| Output | Rule |
|---|---|
| `industry_code`, `seasonally_adjusted`, the data type | Sliced from `series_id`, so `ce.series` is never read. `S` is true, `U` false |
| Counts (`CES_COUNTS`: the three employment and six `aggregate_` hours and payroll columns) | `round(value x 1000)` as `bigint`. Round before the cast: in binary floating point `515.3 x 1000` is `515299.99999999994` |
| `industry_name`, `display_level` | `ce.industry`, left-joined on `industry_code` after the pivot |
| `supersector_industry_code`, `supersector_industry_name` | The last `display_level = 2` row at or before the industry in `ce.industry.sort_sequence` (the industry itself on a level-2 row); null on levels 0-1. `30000000` takes the codes prefixed 30-32 (206 industries), `40000000` those prefixed 40-44 (186), every other supersector its own prefix |
| `naics_code` | From BLS's text: a 2-digit code as written (`23`); a plain 3- to 6-digit code right-padded with `0` to 6 characters (`3364` -> `336400`); `31-33`, `44-45`, `48-49` for `30000000`, `42000000` and `43000000`, where BLS prints `-`. Null otherwise: 110 lists and `part` codes, 34 other `-` |
| `naics_text` | BLS's text verbatim; its sentinel `-` (37 industries) becomes null |
| `preliminary`, `real_earnings_omit_october` | `P` (resp. `B` on the real-earnings observations) is in the comma-separated `footnote_codes` of the row's observations: membership, not equality (one raw value is `E,F`) |
| Lineage | `max` per key of the row's raw observations, which share a period and an upload. `ce.industry` contributes none: a label re-upload must not mask the values' vintage |

## Null policy

Nullable (`CES_NULLABLE`): the measures other than `employment`, `supersector_industry_code` /
`supersector_industry_name`, `naics_code` and `naics_text` in `monthly` and `annual`; the four rates in
`collection_rates`; nothing in `diffusion`. Everything else is NOT NULL in V12. A null measure always means "BLS
published no number for this industry, period and measure": nothing is filled or imputed, and CES has no disclosure
suppression. `employment` and the four diffusion spans are NOT NULL although BLS does not promise them; a row
without one fails the build.

A null in `monthly`, by cause (non-null rows of 808,868, 2026-11-10 upload):

| Columns | Non-null rows | Why the rest are null |
|---|---:|---|
| `employment` | 808,868 | Never null |
| `women_employment` | 572,180 | Published for 608 of 850 industries, from 1959 at the earliest |
| `production_employment` and the seven `production_` hours, earnings, aggregate and index columns that are neither overtime nor real | 400,788 | Published for 426 private industries; none for government, total nonfarm or service-providing |
| `production_real_avg_hourly_earnings`, `production_real_avg_weekly_earnings` | 396,312 | As above, from 1964; never for October 2025 |
| The seven all-employee hours, earnings, aggregate and index columns that are neither overtime nor real | 271,282 | Published for 549 private industries, from March 2006 |
| `real_avg_hourly_earnings`, `real_avg_weekly_earnings` | 270,184 | As above; never for October 2025 |
| `avg_weekly_overtime_hours`, `avg_hourly_earnings_excl_overtime`, `aggregate_weekly_overtime_hours` | 35,080 | Manufacturing only (71 industries), from March 2006 |
| The three `production_` overtime columns | 47,142 | Manufacturing only (48 industries), from 1956 |
| `naics_text` | 743,788 | 37 industries have no NAICS code (`-`) |
| `naics_code` | 656,630 | 144 industries have a list, a `part` code or `-` |
| `supersector_industry_code`, `supersector_industry_name` | 798,328 | The 5 industries at levels 0-1 |

`ce.industry.publishing_status` predicts which measures an industry has exactly
([identifiers](identifiers_and_crosswalks.md#publishing_status)). In the newest month a null can also mean "not yet
published" ([the latest data](#the-latest-data)). The October 2025 real-earnings nulls are permanent
([the 2025 lapse](methodology_and_comparability.md#the-2025-lapse-in-appropriations)).

## What a build guarantees

A build replaces the whole table in one transaction, reads raw's current upload at one lake snapshot
(`CesBuild.version`; see [clean-table-patterns.md](../../../dev/clean-table-patterns.md)), refuses an empty result,
and runs `ces_checks` before the write. Each check names its first offending rows:

| Check | Tables | What it guards |
|---|---|---|
| `unique_key` | all | No duplicate key (a join fanning out, year bands overlapping) |
| `fixed_adjustment` (raw) | diffusion, collection_rates | 21-23 only adjusted, 24 only unadjusted; C1-C3 only on `CEU00000000`, RR only on `CEU05000000` |
| `known_data_types` (raw) | all | Every raw data type is one a table takes or one of the six `CES_RAW_ONLY` |
| `labels_found` | all | Only the `CES_NULLABLE` columns are null |
| `supersector_parent` | monthly, annual | `supersector_industry_code` is one of the 11 supersectors, the one the code prefix names, on levels 2-7; null on levels 0-1 |
| `naics_code_unique` | monthly, annual | At most one `industry_code` per `naics_code`, so a join to OEWS cannot fan out |
| `effective_matches_period` | all | `dd_effective_date` is the first of the month after `date`; January 1 of `year` + 1 in `annual` |
| `values_reconcile` (raw) | all | Per `year`, non-null cells equal raw's non-null values (8,065,984 monthly, 323,713 annual, 3,440 diffusion, 1,850 rates) |
| `counts_whole` (raw) | monthly, annual | No thousands value has a fraction left after x 1,000 |
| `one_vintage` (raw) | all | One `dd_as_at_date` and `dd_sourced_at` across the raw observations and the built rows |
| `annual_unadjusted` (raw) | annual | No `M13` on an adjusted series |
| `footnote_b_scoped` (raw) | annual | `B` only on `M13` of types 12, 13, 31, 32, on all or none of a row's such observations |
| `preliminary_whole_row` (raw) | monthly, diffusion | `P` on all or none of a row's observations |

`values_reconcile` counts cells, so it cannot see a value in the wrong column: tests pin every measure column to
its data type on hand-computed rows. No accounting identity is asserted, because one month BLS published out of
balance would block the whole table; [the reference figures](#reference-figures-a-correct-build-reproduces) are the check instead.

## Querying the tables

### The latest data

| Query | Returns |
|---|---|
| `select * from duckdata.data.bls.ces.monthly where preliminary` | The latest release (2026-11-10 upload): 2,042 rows, all 1,692 of 2026-09 and the 350 of 2026-10. Add `and seasonally_adjusted and display_level <= 2` for the 16 headline rows a month |
| `select * from duckdata.data.bls.ces.annual where year = (select max(year) from duckdata.data.bls.ces.annual)` | 850 rows, 2025. A year has no annual average until the following January's release |
| `select * from duckdata.data.bls.ces.diffusion where preliminary` | 4 rows: the two latest months, total private and manufacturing |
| `select * from duckdata.data.bls.ces.collection_rates order by date desc limit 3` | The three latest months; each closing ends a month after the one before |

The latest month is not complete: 2026-10 has 175 industries per adjustment against 850 for 2026-09, and fewer
with hours and earnings ([latest-month coverage](methodology_and_comparability.md#latest-month-coverage)). So
`where date = (select max(date) ...)` keeps a fifth of the industries, and a per-industry latest value needs its own
month:

```sql
select industry_code, seasonally_adjusted,
       max(date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings_date,
       max_by(avg_hourly_earnings, date) filter (where avg_hourly_earnings is not null) as avg_hourly_earnings
from duckdata.data.bls.ces.monthly where preliminary group by all
```

Without the date column, `05000000` adjusted reads 38.00 (October) beside `60561320` adjusted 27.34 (September)
with nothing to tell them apart.

### What adds up

A total is always a row: `industry_code = '00000000'` is total nonfarm, `'05000000'` total private. Only
`employment` at `display_level = 2` (the 11 supersectors) within one adjustment sums to total nonfarm.

| Sum of `employment` | Result |
|---|---|
| `monthly`, `display_level = 2`, one adjustment | Equals total nonfarm exactly in all 2,108 (month, adjustment) groups since 1939-01 |
| `monthly`, 2026-09 adjusted (2026-11-10 upload), by `display_level` | 0: 159,128,000; 1: 409,094,000 (four overlapping aggregates); 2: 159,128,000; 3: 141,943,900; 4: 164,789,100; 5: 138,458,300; 6: 72,991,700; 7: 41,401,000 |
| `monthly`, `group by supersector_industry_code` without a level filter | The whole subtree, total row included: `65000000` sums to 140,802,400 against its own 28,005,000 |
| `monthly`, both adjustments | Two estimates of the same jobs: never add them |
| `annual`, `display_level = 2` | Total nonfarm to within 3,000 (exact in 31 of 87 years): each annual average is rounded on its own |

Below level 2, parts rounded to 100 jobs do not add to totals rounded to 1,000 (`40000000` against its four
components is off by up to 500), children can overlap or be incomplete
([identifiers](identifiers_and_crosswalks.md#overlapping-aggregates-and-incomplete-detail)), and `diffusion` has no
additive measure.

### Joins

| From | To | On |
|---|---|---|
| `monthly` | `annual` | `using (industry_code, year, seasonally_adjusted)`: the 12 unadjusted months |
| `monthly` | `diffusion` | `(date, industry_code)`, for `05000000` and `30000000` |
| `monthly`, `annual` | `data.bls.oews.national_industry` | `using (naics_code, year)`; CES `date` in May and `not seasonally_adjusted`. For 611xxx, 622xxx and sector `61` use `data.bls.oews.national_ownership` with `ownership = 'private'` (`611000` for the sector): OEWS's `national_industry` rows there include state and local schools and hospitals, CES's do not |
| `05000000` / `00000000` | `data.bls.oews.national_ownership` (`naics_code = '000000'`, `ownership = 'private'`) / `data.bls.oews.national_occupation` (`occupation_code = '00-0000'`) | `year`, May, unadjusted. Levels differ by scope ([crosswalks](identifiers_and_crosswalks.md#oews)) |
| `monthly` | `data.bls.qcew.national_quarterly` | QCEW `industry_code = coalesce(naics_text, naics_code)`, `ownership_code = '5'`, `year`, the quarter of `date` and its `employment_month<n>`; `not seasonally_adjusted` |
| `00000000`, `05000000`, government (`90910000`, `90920000`, `90930000`) | `data.bls.qcew.national_quarterly` | QCEW `ownership` `all` (`aggregation_level = 'total'`), `private`, and `federal`, `state`, `local` (`aggregation_level = 'ownership_total'`): CES government is an ownership, not NAICS 92 |
| `monthly` | `data.bls.sae.state_monthly` | See the [SAE clean tables](../sae/clean_tables.md) |

`industry_code` is CES's 8-digit code: it never joins QCEW's `industry_code` or OEWS's `naics_code` as it is.

CES industries against QCEW private employment, month by month:

```sql
select c.date, c.industry_code, c.industry_name, c.employment as ces_jobs,
       case month(c.date) % 3 when 1 then q.employment_month1
                              when 2 then q.employment_month2
                              else q.employment_month3 end as qcew_jobs
from duckdata.data.bls.ces.monthly c
join duckdata.data.bls.qcew.national_quarterly q
  on q.industry_code = coalesce(c.naics_text, c.naics_code)
 and q.year = c.year and q.quarter = quarter(c.date) and q.ownership_code = '5'
where not c.seasonally_adjusted and c.date >= '2022-01-01'
```

OEWS occupational shares applied to a CES industry level for the same May:

```sql
select c.industry_name, o.occupation_name, o.pct_of_industry_employment,
       round(c.employment * o.pct_of_industry_employment / 100) as jobs
from duckdata.data.bls.ces.monthly c
join duckdata.data.bls.oews.national_industry o using (naics_code, year)
where c.industry_code = '31336400' and c.date = '2025-05-01' and not c.seasonally_adjusted
  and o.occupation_group = 'major'
order by jobs desc
```

Match rates, measured on 2026-11-16 over the 706 industries with a `naics_code`:

- **QCEW**: all 706 match in every month from 2022 Q1 to 2026 Q1 (36,006 rows, median CES/QCEW 1.003); 619-628 a
  quarter in 1990-2021, because QCEW keeps each year's NAICS edition while CES is on NAICS 2022, and some earlier
  matches are another industry under the same code (`516`, `5161`, `51611` before 2007; `5171` before 2017). Rail
  (`482`, outside state UI), `813` (2.05), `5241` (1.34) and taxis (`4853`, 0.50) differ by scope.
- **OEWS**: 309 match in each May 2022-2025 (9 of them through `national_ownership`), 281 in 2017-2021 and 326-330
  in 2011-2016; the rest are finer than OEWS publishes (`561312` under `561300`) or sit under its `A` groups
  (`423300` under `4230A1`).
- The 110 lists and partials (`621,2,3`, `part 238`) never match either.

### Reading the rows

- **Always filter `seasonally_adjusted`**: true for month-to-month change, false for levels compared with `annual`,
  QCEW or OEWS.
- **Only job counts add across industries.** Hours, earnings and indexes are averages or ratios: read the
  aggregate's own row, or weight by the aggregates
  (`sum(aggregate_weekly_payrolls) / sum(aggregate_weekly_hours)`).
- **Annual figures come from `annual`**, never from averaging `monthly`
  ([annual averages](methodology_and_comparability.md#annual-averages-m13)).
- **Months are contiguous** within an (industry, adjustment), so `lag(employment) over (partition by industry_code,
  seasonally_adjusted order by date)` is the previous month. Industries start at different dates: an early month has
  fewer rows and more nulls, not zero employment. No row order is promised: `order by` when order matters.

Values are revised in place and `preliminary` rows first
([revisions](methodology_and_comparability.md#revisions)); units and deflators are in the
[dictionary](ces_clean_data_dictionary.md). Use the published derived columns: monthly `avg_weekly_earnings` is
hours x hourly earnings to the cent only in decimal arithmetic (`round(avg_weekly_hours * avg_hourly_earnings, 2)`
on the doubles misses 8,554 of 672,070 values in the 2026-11-10 upload), and the annual one is not the product at all.

## Deliberately not done

- **Quarterly averages and the 3-month average change** (data types 19, 20, 25, 36, 37 and 26; 4,988 values) stay in
  `raw.bls.ces`: every one recomputes exactly from the adjusted monthly columns. Over the quarter's three months,
  data type 25 is `round(avg(employment) / 1000)` thousand, 19 `round(sum(aggregate_weekly_hours) / sum(employment),
  1)` (20, 36, 37 likewise with the overtime and production columns), 26 `round((employment - lag(employment, 3)) /
  3000)` thousand.
- **The annual averages of the collection rates** (`M13`, 148 values) stay in raw: outside every table's grain.
- **A table keyed by `dd_as_at_date`** (every upload kept): first-print questions ("how much was August revised?")
  need it, and it is a different, much larger product. Raw keeps each upload it fetched, but a build reads only the
  current one ([which upload](../../../sourcing/bls/README.md#which-upload-is-current)).
- **Series footnote `I`**, `publishing_status`, `sort_sequence`, `series_id` and the begin/end periods stay in
  `raw.bls.ces`. `series_id` is `'CE' || (case when seasonally_adjusted then 'S' else 'U' end) || industry_code ||
  <data type>`.
- **Parsing `naics_text` lists** (`3361,2,3`, `332200;991,9`, `334512,4,6-9`): three notations, and a parser would be
  guessing.

## Reference figures a correct build reproduces

Each equals the built tables of the 2026-11-10 vintage and BLS's own publication. Figures to re-check after a
change, not `ces_checks`. All but the benchmark levels and the pre-2025 annual averages are vintage-bound: the next
release can revise the two preliminary months and every adjusted value.

`employment`, [Employment Situation Table B-1](https://www.bls.gov/news.release/empsit.t17.htm), in jobs:

| Industry (`industry_code`) | Unadjusted 2025-10 | Unadjusted 2026-10 | Adjusted 2025-10 | Adjusted 2026-09 | Adjusted 2026-10 |
|---|---:|---:|---:|---:|---:|
| Total nonfarm (`00000000`) | 159,355,000 | 160,277,000 | 158,408,000 | 159,128,000 | 159,293,000 |
| Total private (`05000000`) | 135,666,000 | 136,624,000 | 135,018,000 | 135,802,000 | 135,961,000 |
| Manufacturing (`30000000`) | 12,606,000 | 12,693,000 | 12,603,000 | 12,662,000 | 12,681,000 |

| # | Figure (source) | Query | Value |
|---:|---|---|---|
| 1 | Total nonfarm adjusted change ([empsit.nr0](https://www.bls.gov/news.release/empsit.nr0.htm): "rose by 165,000 in October") | `select date, employment - lag(employment) over (order by date) from duckdata.data.bls.ces.monthly where industry_code = '00000000' and seasonally_adjusted and date >= '2026-07-01'` | +186,000 (Aug), +60,000 (Sep), +165,000 (Oct) |
| 2 | Total private hourly and weekly earnings, adjusted ([Table B-3](https://www.bls.gov/news.release/empsit.t19.htm)) | `avg_hourly_earnings`, `avg_weekly_earnings`, `industry_code = '05000000'`, 2025-10 and 2026-10 | 36.85 / 1,260.27; 38.00 / 1,307.20 |
| 3 | March 2025 benchmark ([cesbmart](https://www.bls.gov/web/empsit/cesbmart.htm)), unadjusted 2025-03 | `industry_code in ('00000000', '05000000', '30000000', '90000000')` | 157,540,000 (adjusted 158,377,000); 133,646,000; 12,620,000; 23,894,000. The 11 supersectors sum to 157,540,000 |
| 4 | Annual averages, total nonfarm ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CEU0000000001), `M13`) | `select year, employment from duckdata.data.bls.ces.annual where industry_code = '00000000'` | 1939 30,645,000; 2000 132,011,000; 2020 142,186,000; 2025 158,457,000 |
| 5 | Total private, 2025 annual | `employment`, `avg_weekly_hours`, `avg_hourly_earnings`, `avg_weekly_earnings`, `real_avg_weekly_earnings`, `aggregate_weekly_payrolls` | 134,948,000; 34.3; 36.45; 1,248.86; 387.63; 168,530,592,000 |
| 6 | Footnote `B` | `select year, count(*) from duckdata.data.bls.ces.annual where real_earnings_omit_october group by 1` | 2025: 550 |
| 7 | Diffusion, 1-month ([API](https://api.bls.gov/publicAPI/v1/timeseries/data/CES0500000021)) | `select date, industry_code, diffusion_index_1_month, preliminary from duckdata.data.bls.ces.diffusion where date >= '2026-08-01'` | total private 59.4 / 54.2 (P) / 57.6 (P); manufacturing 68.8 / 51.4 (P) / 62.5 (P) |
| 8 | Collection rates | `select * from duckdata.data.bls.ces.collection_rates where date >= '2026-08-01' order by date` | C1 64.7 / 53.1 / 59.7; C2 90.6 / 86.5 / null; C3 91.1 / null / null; RR 42.8 / null / null |
