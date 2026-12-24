# OEWS clean tables: how they are derived

Why `duckdata.data.bls.oews` is eight tables, the rules that turn a raw row into a clean one, and how to query
them safely. Related: the [clean data dictionary](oews_clean_data_dictionary.md) (column by column),
[markers and top-coding](methodology_and_comparability.md#markers-and-top-coding) (how to read nulls),
[identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) (codes and outside joins) and
[clean-table-patterns.md](../../../dev/clean-table-patterns.md) (patterns shared with every clean table, with
the reason and measurement behind each). Builds: `dd_clean/bls/_oews.py` (the seven workbook tables) and
`dd_clean/bls/_oews_series.py` (`series`); DDL: `incubator/V10__data_bls_oews_by_question.sql`.

One table per question an analyst asks, so a query with no `where` on a "type" column cannot double count
across geographies or ownerships. Counts were measured on a lake rebuilt on 2026-11-13 holding all 15
workbooks and the May 2025 `time.series` release.

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it | Rows, 2011-2025 | Rows, 2025 |
|---|---|---|---|---:|---:|
| `national_occupation` | US wage and employment of an occupation | `(year, occupation_code)` | `oesm<YY>all`: `area_type` 1, `naics` `000000` | 20,149 | 1,394 |
| `national_industry` | Staffing pattern of an industry | `(year, naics_code, occupation_code)` | `area_type` 1, not cross-industry, not an ownership slice | 2,229,923 | 152,332 |
| `national_ownership` | Public against private pay | `(year, naics_code, ownership, occupation_code)` | `naics` `000001`, `999001`, `999101`, `999201`, `999301`; 611xxx / 622xxx with `own_code` 2, 3 or 5 | 285,014 | 20,140 |
| `state` | An occupation in a state over time | `(year, state_fips, occupation_code)` | `area_type` 2, 3 | 559,114 | 37,408 |
| `metro` | Metro comparisons | `(year, metro_code, occupation_code)` | `area_type` 4 | 2,175,496 | 150,023 |
| `metro_division` | Parts of large metros, 2011-2017 only | `(year, division_code, occupation_code)` | `area_type` 5 | 136,948 | none |
| `nonmetro` | Rural balance of a state | `(year, nonmetro_code, occupation_code)` | `area_type` 6 | 757,298 | 48,689 |
| `series` | The current release as BLS's series, by `series_id` | `(series_id, year)` | `series`, `data_1_alldata`, `area`, `industry`, `occupation` | 6,023,970 | 6,023,970 |

Rows per year (the workbook's rows of each table's scope, repeats merged, [repeated rows](#repeated-rows)):

| Year | national_occupation | national_industry | national_ownership | state | metro | metro_division | nonmetro |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2011 | 819 | 79,080 | 10,080 | 36,637 | 138,711 | 18,583 | 54,660 |
| 2012 | 1,394 | 157,561 | 19,377 | 37,634 | 141,927 | 19,137 | 55,470 |
| 2013 | 1,396 | 158,128 | 19,606 | 37,725 | 142,967 | 19,196 | 55,455 |
| 2014 | 1,394 | 158,860 | 19,584 | 37,717 | 142,974 | 19,143 | 55,333 |
| 2015 | 1,394 | 162,315 | 19,635 | 37,642 | 146,364 | 20,432 | 52,160 |
| 2016 | 1,394 | 163,405 | 19,760 | 37,561 | 146,451 | 20,386 | 51,922 |
| 2017 | 1,376 | 150,242 | 19,671 | 36,992 | 144,554 | 20,071 | 51,254 |
| 2018 | 1,373 | 151,843 | 19,677 | 36,897 | 143,905 | | 47,142 |
| 2019 | 1,316 | 145,865 | 18,886 | 36,382 | 142,410 | | 46,384 |
| 2020 | 1,316 | 144,832 | 18,737 | 36,085 | 140,051 | | 45,308 |
| 2021 | 1,396 | 148,920 | 19,979 | 37,580 | 147,188 | | 47,896 |
| 2022 | 1,395 | 151,023 | 19,935 | 37,569 | 148,204 | | 48,238 |
| 2023 | 1,396 | 152,652 | 19,929 | 37,676 | 149,591 | | 48,559 |
| 2024 | 1,396 | 152,865 | 20,018 | 37,609 | 150,176 | | 48,828 |
| 2025 | 1,394 | 152,332 | 20,140 | 37,408 | 150,023 | | 48,689 |

Areas by year: 54 states in every year (the 50, DC, Guam `66`, Puerto Rico `72`, the Virgin Islands `78`);
metros, divisions and nonmetro areas per `area_vintage` are in
[methodology_and_comparability.md](methodology_and_comparability.md#methodology_code).

## Shape and what is not carried

- **Source**: the all-data workbooks (`duckdata.raw.bls.oews.oesm<YY>all`) for the seven yearly tables, May 2025
  included, so every year follows one set of rules; `time.series` holds one release and feeds only `series`.
- **Codes** are kept as the workbook writes them (`naics_code` `31-33`, `occupation_code` `15-1252`,
  `state_fips` `06`, `metro_code` `10180`), with ownership in its own column; levels are strings
  (`occupation_group`, `industry_level`).
- **Vintages**: `methodology_code` on every row and `area_vintage` on the three sub-state area tables, both
  functions of `year` ([table](methodology_and_comparability.md#methodology_code)). The map is verified through
  2025: a later year fails `labels_found` until a person reads its release notes.
- **Builds**: a workbook table is replaced one year per transaction (a year whose workbook raw does not
  hold keeps its rows); `series` is replaced whole.

Not carried, or deliberately not done:

- **May 1997 to 2010** (per-level legacy `.xls` files) and the **MB3 research estimates for 2015 to 2020**:
  not fetched, see the [sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md#not-collected).
- **`prim_state`** (2020 on): a primary state only, so a filter on it drops multi-state metros from every other
  state. A metro's states are in `metro_name` ([dictionary](oews_clean_data_dictionary.md#duckdatadatablsoewsmetro-metro_division-nonmetro)).
- **`pct_rpt`** (2021 on), **`own_code`** and **`i_group`** as columns: `own_code` drifts
  ([identifiers](identifiers_and_crosswalks.md#industries-and-ownership)) and `i_group` exists only from 2017
  ([routing](#which-workbook-row-lands-in-which-table)). The `annual` / `hourly` flags are dropped too: the other unit's six columns are null.
- **Crosswalks** of occupations, industries or areas across vintages: each year is published as BLS classified
  it. `year` is a vintage label, not a panel index.
- **Per-measure status columns** in the workbook tables: a workbook `*` does not say which footnote applies.
  `series.value_status` has it.
- **Separate SOC / NAICS vintage or wage-ceiling columns**: constant within a `methodology_code`. Area
  definitions stay out of that code (they do not touch national tables), hence `area_vintage`.
- **A wide `series`, or `series` merged into the workbook tables**: it would duplicate the May 2025 workbook
  rows and lose `series_id` and the per-value status ([`series`](#series-timeseries-current-release)).
- **Dropping the single-child occupation groups** to match `time.series`: they are published rows ([`series`](#series-timeseries-current-release)).
- **Dimension tables**: names are inlined beside their codes.

## Which workbook row lands in which table

A workbook row lands in exactly one table. Rows of `area_type` 2 to 6 are all cross-industry (`naics` `000000`,
checked in every year) and go to the area table of their type; `rows_reconcile` fails a year that holds an
`area_type` no table takes. The nation's rows (`area_type` 1) split three ways:

| Workbook `naics` / `own_code` | Table | `naics_code` | `ownership` | 2025 `employment`, all occupations |
|---|---|---|---|---:|
| `000000` | `national_occupation` | (no column) | (no column) | 155,495,730 |
| `000001` | `national_ownership` | `000000` | `private` | 132,782,040 |
| `999001` | `national_ownership` | `000000` | `government` | 22,713,690 |
| `999101` / `999201` / `999301` | `national_ownership` | `000000` | `federal` / `state` / `local` | 2,775,480 / 4,795,000 / 15,143,210 |
| 611xxx, 622xxx, 6 characters, `own_code` 2 / 3 / 5 (12 industries with `5`, 9 with `2`, 9 with `3`, in every year) | `national_ownership` | `naics` | `state` / `local` / `private` | |
| Any other | `national_industry` | `naics` | (no column) | |

- Private + government equals the `000000` total, and federal + state + local equals government, exactly in
  2025 and within rounding in earlier years (2011: 90 jobs apart).
- `national_ownership` is the one workbook table whose ownership values overlap, and needs two filters.
  `government` is the sum of `federal`, `state` and `local`. And the 611xxx / 622xxx slices lie inside the
  `000000` slices and inside each other (`611000` holds `611100`): fix `naics_code` before summing by
  `ownership`. Summed over every `naics_code`, private all-occupations employment of 2025 reads 150,613,510
  against the 132,782,040 of its `000000` row.
- The split is by shape, not by `i_group` (2017 on only): in every year the 611 and 622 industries carry
  `own_code` `235` on their all-owner rows and `2`, `3`, `5` on their slices. `own_code` is otherwise not used.
- `national_industry` therefore has no cross-industry row and no ownership slice. Its 408 `naics_code` values
  of 2025, the cross-industry row and the 35 ownership slices are the 444 codes of `oe.industry`.

## Decode rules

The rule for each column is in its row of the [clean data dictionary](oews_clean_data_dictionary.md). What
holds for all of them:

- A code a rule does not know is left null (no fallback value), and `labels_found` then refuses the year.
  Each rule was checked on all 15 workbooks.
- Measures are strict casts of the workbook's text: `*`, `**`, `#` and `mean_prse` `-100` become null, `#`
  also sets its unit's top-code flag, and any other non-number fails the build. `employment` `99999` is kept
  as published.
- `industry_level` is read from the shape of `naics`, not from `i_group`. The two agree in 2017-2025 except
  on the industries listed as both 3- and 4-digit (`327000`, `455000`, `484000`, `517000`, `523000`, `531000`
  in 2025), where shape gives `naics3`.
- The two untitled industries (`491100` in 2011, `722511` in 2012) take the next year's title from
  `_MISSING_TITLES`; a third would fail `labels_found`.

## Repeated rows

From May 2017 a workbook repeats a row under each group it belongs to, the copies differing only in `o_group`
or `i_group`: an occupation that is a `broad` group and its only `detailed` occupation, and an industry that
is both `3-digit` and `4-digit` (`327000`). The build merges them by key (3,040 to 4,348 keys a year): an
occupation listed `broad` and `detailed` is `detailed`.

`rows_reconcile` asserts that the copies agree: two different names or numbers under one key fail the year.
A number against an empty or marked cell is not a difference, and the number is kept. That happens once in 15
years (May 2017, state government `999201`, occupation `15-2090`: `tot_emp` is `290` on the `broad` row and
`**` on the `detailed` one).

## `series` (time.series, current release)

Long, one row per BLS series (`series_id`) of the current release, because the series and its per-value
status are what `time.series` adds over the workbooks. Columns and counts are in the
[dictionary](oews_clean_data_dictionary.md#duckdatadatablsoewsseries).

- **Adds**: `series_id`; `value_status`, which tells `not_applicable` from `not_released`; BLS's own
  `industry_code` and `area_code` beside the decoded `naics_code`, `ownership` and `area_type`.
- **Same numbers**: its values equal the 2025 workbook's on every shared cell except last-digit rounding of
  `employment_per_1000_jobs` and `location_quotient` (122 and 127 of 235,695 shared state, metro and nonmetro
  rows, `1.33` against `1.34`).
- **Lacks**: every year but the current one; the 290 broad and minor occupation groups with a single
  published child (1,104 national occupation codes against the workbook's 1,394); the nonmetro areas
  `6600001` (Guam) and `7800001` (Virgin Islands); `pct_of_industry_employment`.
- **Names differ** (`National` for `U.S.`, `Sector 22 - Utilities` for `Utilities`, two occupation names);
  each table keeps its source's names.

## Null policy

- **Nullable: the measure columns only** (15 in the national tables, plus `pct_of_industry_employment` or the
  two area measures; `value` in `series`). A null always means "BLS published no number for this cell".
  Nothing is filled or imputed: there is no 0 for a suppressed value, no cap for a top-coded value, no 1.0
  location quotient for the nation, and no annual = hourly x 2,080. `*` and `**` leave no trace but the
  null; `#` also sets a top-code flag.
- **Everything else is NOT NULL**, and DuckLake enforces it through the migration's DDL: keys, names, levels,
  codes, flags and lineage.
- How to read a null pattern, with counts:
  [methodology_and_comparability.md](methodology_and_comparability.md#markers-and-top-coding).

## What a build guarantees

Before a year is written, `oews_checks` asserts four invariants on it, each naming its offending rows:

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | One row per key | A sector with two titles fanning the `sector_name` join out. DuckLake cannot enforce UNIQUE |
| `labels_found` | Only the measures are null | A year after the last verified one (no `methodology_code`); an untitled industry, occupation or area; a sector or an all-owner industry with no row of its own; an `o_group`, NAICS or area code the [decode rules](#decode-rules) do not know |
| `effective_matches_period` | `dd_effective_date` is April 1 of `year + 1` | A workbook stamped under another year's file name, or the release rule changed in `dd_scrape` and not here |
| `rows_reconcile` | The year holds exactly the keys of its workbook's rows for the table, the rows of one key agree on every name, value and flag, and every workbook row is of an `area_type` some table takes | A repeated row whose copies differ ([repeated rows](#repeated-rows)), a frame that is not this year's build (filtered, or another year's), a new `area_type` |

`series` has the same checks per `series_id` (`oews_series_checks`), plus `value_matches_status` (`value` is
null exactly when `value_status` is not `published`) and `single_period` (one `(year, period)`).

## Using the tables

**What adds up** (May 2025; a total is always a row, never a sum, so filter the level before adding):

| Sum | Against | Result |
|---|---|---|
| `national_industry`, `occupation_code = '00-0000'`, `industry_level = 'sector'` | 155,495,730 | 155,495,740 |
| the same at `naics3` | 155,495,730 | 155,495,830; `naics4` and below fall short (146.8M at `naics4`): not every industry is published at every level |
| `national_occupation`, `occupation_group = 'major'` (22 groups) | 155,495,730 | Exact |
| `national_occupation`, `occupation_group = 'detailed'` | 155,495,730 | 13,890 short: withheld occupations stay inside the totals |
| `state`, `occupation_code = '00-0000'`, `state_fips < '60'` (50 states and DC) | the nation | Within 50 jobs in every year but 2024 (+6,130). The territories are not in the national tables |
| `metro` + `nonmetro`, all occupations | the nation | 150,863,000: short of the nation |
| `national_ownership`, `naics_code = '000000'`: `private` + `government` | 155,495,730 | Exact; never add `government` to `federal`, `state`, `local`, and never sum across `naics_code` ([routing](#which-workbook-row-lands-in-which-table)) |

**Joins.**

| From | To | On |
|---|---|---|
| Any workbook table | Another, same year | `(year, occupation_code)`; codes are not comparable across `methodology_code` (SOC) or `area_vintage` (areas) |
| `nonmetro` | `state` | `(year, state_fips)` |
| `state` | `series` | `area_code = state_fips \|\| '00000'`, `area_type = 'state'` |
| `metro` | `series` | `area_code = '00' \|\| metro_code` (all 393 match) |
| `nonmetro` | `series` | `area_code = nonmetro_code` (135 of 137, [`series`](#series-timeseries-current-release)) |
| `national_industry` | `series` | `naics_code`, `occupation_code`, `ownership = 'all'`, `area_type = 'national'` |
| `national_ownership` | `series` | `naics_code`, `ownership`, `occupation_code` |
| `state` | QCEW | `using (year, state_fips)` on the clean `qcew.state_*` (raw: `area_fips = state_fips \|\| '000'`). QCEW has no Guam (`66`) |
| `metro` | QCEW | `using (year, metro_code)` on the clean `qcew.msa_*` (raw: `area_fips = 'C' \|\| left(metro_code, 4)`). Complete from May 2024 only |
| `national_industry` | QCEW | Sector codes as they are; other NAICS codes right-stripped of zeros. Exclude OEWS `99` and `999000`, which would join QCEW's Unclassified |

Match rates by year for the QCEW joins: [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md).

**Reading the rows.**

- Ranking by pay: a top-coded wage is null, and it is the highest. Put a null, flagged
  median first (`order by (hourly_median_wage is null and hourly_wages_top_coded) desc,
  hourly_median_wage desc nulls last`), or the best-paid occupations of 2011-2024 drop out of the ranking
  (the flag alone also marks rows where only p90 is coded). In 2025 BLS publishes most of those percentiles and the flags are rare
  (26 rows of `national_industry`, none of `national_occupation`).
- `employment` 99999 is a BLS placeholder, not a count (31 rows of 2011-2013,
  [dictionary](oews_clean_data_dictionary.md#columns-shared-by-the-seven-workbook-tables)): exclude it from
  sums. With it the detailed occupations of 2013 add up to 100,089 more than All Occupations.
- A workbook table cannot tell an occupation paid in one unit only from a wage that was not released: both
  are null wages with false flags. `series.value_status` tells them apart (`not_applicable`, `not_released`).
- The all-occupations row (`00-0000`) of `national_industry` is named `Industry Total` in 2015-2018 and
  `All Occupations` otherwise; filter on the code.
- `metro_division` rows lie inside `metro` rows: never add the two tables.
- A nonmetro code is an OEWS definition, not stable across `area_vintage`, and joins to nothing outside OEWS.
- New England metros are NECTA codes before 2024 and CBSA codes from 2024, none shared: 9 of the 17 titles match by name.
