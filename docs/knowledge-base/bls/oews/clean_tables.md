# OEWS clean tables: how they are derived

Why `lake.data.bls.oews` is eight tables, and the rules that turn a raw row into a clean one. Column by column
they are in the [clean data dictionary](oews_clean_data_dictionary.md); how to read their nulls is in
[methodology_and_comparability.md](methodology_and_comparability.md#markers-and-top-coding), and the codes of
the workbooks and `time.series` in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md). The builds
are `dd_clean/bls/_oews.py` (the seven workbook tables) and `dd_clean/bls/_oews_series.py` (`series`), the DDL
`incubator/V10__data_bls_oews_by_question.sql`; the patterns shared with every other clean table are in
[clean-table-patterns.md](../../../dev/clean-table-patterns.md).

The lens is one table per question an analyst asks, so that a query with no `where` on a "type" column cannot
double count across geographies or ownerships, and no query mixes vintages without seeing a code change.
Counts were measured on a lake rebuilt from scratch on 2026-11-13, holding all 15 workbooks and the
`time.series` release as BLS served them at `dd_sourced_at`. Tables are written `oews.<table>` for short
(`oews.state` is `lake.data.bls.oews.state`); a raw table such as `oews.oesm25all` is `lake.raw.bls.oews.<table>`.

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

Rows per year (the workbook's rows of each table's scope, repeats merged, section 4):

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

## 1. Decisions

| Question | Decision | Why |
|---|---|---|
| Shape | **One table per analyst question**: three national tables (occupation, industry, ownership), four area tables, one `series` | V7's `national` held three populations in one key (the cross-industry row, industries, ownership slices of both), so a `group by occupation_code` added them together; its `geo` held divisions beside the metros they lie in, national rows with two always-null measures, and state and CBSA codes buried in one 7-character `geo_area` |
| Source | **The all-data workbooks (`oesm<YY>all`) for the seven yearly tables, May 2025 included; `time.series` only for `series`** | `time.series` holds one release. One source for every year means one set of rules and one vintage of names per year. The series is what `time.series` adds over the workbooks, so it is kept long, by `series_id` (section 5) |
| Codes | **As the workbook writes them** (`naics_code` `31-33`, `occupation_code` `15-1252`, `state_fips` `06`, `metro_code` `10180`), ownership in its own column | They join SOC, O*NET, Census and `lake.data.bls.qcew` (`31-33`, an ownership column) without decoding; ownership stops being a suffix an analyst must know. `series` keeps BLS's `industry_code` and `area_code` beside the decoded columns |
| Levels | **`Literal` strings** (`occupation_group`, `industry_level`) | Self-describing; in V7's integers `total` and `major` shared 0 |
| Vintages | **`methodology_code` on every row, `area_vintage` on the three sub-state area tables**, both pure functions of `year` | `where methodology_code = 'M22'` is one consistent panel; an area code is comparable only within one `area_vintage`. The map carries a last verified year (2025): a later year fails `labels_found` until a person reads its release notes, so a new method is never silently labelled `M25`. Area definitions stay out of the code (they do not touch national tables and would add 3 codes) |
| Grain of a build | **One year per transaction for the workbook tables (delete the year, insert it); `series` replaced whole** | A year is one workbook: a failed year keeps its previous rows and the others still land, memory stays at one table's rows of one workbook (at most 185k), a re-posted year can be rebuilt alone. `time.series` is one release, so rows kept from an earlier build would mix releases |
| Measure names | **Self-describing** (`hourly_median_wage`, not `hourly_median`) | Spelled out once, read forever. The RSE columns carry a `_pct` suffix |
| Sector parent | **`sector_code` + `sector_name`** on `national_industry` | The same year's sector row whose code is, or whose range holds, the first two digits of `naics` |

## 2. Which workbook row lands in which table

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
- The split is by shape, not by `i_group`, which exists only from 2017 and names the slices only from 2019. In
  every year the 611 and 622 industries carry `own_code` `235` on their all-owner rows and `2`, `3`, `5` on
  their slices. `own_code` is otherwise not used: its nulls (1,154 rows of `999000` in 2016) and its drift (`5`
  for `1235` in 2012, `35` for 721120 and 713200 in 2014) do not reach the tables.
- `national_industry` therefore has no cross-industry row and no ownership slice: 455 `naics_code` values in
  2011, 454 in 2012-2014, 464 in 2015-2016, 414 in 2017-2021, 408 from 2022. With the cross-industry row and
  the 35 ownership slices these are the 444 codes of `oe.industry` (May 2025).

## 3. Decode rules

Every rule leaves a code it does not know null (no fallback value), and `labels_found` then refuses the year
instead of the build guessing. Each was checked on all 15 workbooks.

| Output | Rule |
|---|---|
| `industry_level` | By the shape of `naics`: under 6 characters `sector`; ends `000` `naics3`; ends `00` or holds a letter (`3250A1`) `naics4`; ends `0` `naics5`; else `naics6`. Equals `i_group` in 2017-2025 except the industries listed as both 3- and 4-digit (`327000`, `455000`, `484000`, `517000`, `523000`, `531000` in 2025), where shape wins (`naics3`). No `6-digit` `i_group` code ends in `0` (2017-2025) |
| `sector_code`, `sector_name` | The same year's sector row whose code is the first two digits of `naics` or whose range holds them (`327000` -> `31-33`, `491100` -> `48-49`, `999300` -> `99`); every national industry finds one. The same 20 sectors in every year |
| `industry_name` | `naics_title`. Untitled `491100` (2011) and `722511` (2012) take the next year's title (`_MISSING_TITLES`); a third would fail `labels_found`. In `national_ownership` a 611/622 slice takes its industry's all-owner (`own_code` `235`) title, since 2011-2015 titles name the owner, and the five `000000` slices are `Cross-industry` |
| `occupation_group` | `o_group`, `detail` -> `detailed`. In 2011 only the total and major rows have an `o_group`; the 796 other codes are detailed occupations, so a blank is `detailed` in that year only |
| `state_fips`, `metro_code`, `division_code`, `nonmetro_code` | The workbook's `area` as written: 2, 5, 5 and 7 characters. `nonmetro.state_fips` is the first two characters of `nonmetro_code` |
| `methodology_code`, `area_vintage` | From `year` (`OEWS_VINTAGES`); tables and evidence in [methodology_and_comparability.md](methodology_and_comparability.md#methodology_code) |
| Measures | Strict casts of the workbook's text. `*`, `**` and `#` become null, as does `mean_prse` `-100` (no RSE published: 1,332 rows in the 2011, 2012 and 2014 workbooks); `#` also sets its unit's top-code flag; any other non-number fails the build. `employment` 99999 (31 placeholder rows: 26 in `national_ownership` 2011, 1 in `national_industry` 2012, 4 in `national_occupation` 2013) is kept as published |

A metro's state is deliberately not carried: the workbook's `prim_state` (2020 on) is a primary state only, so
a filter or rollup on it drops multi-state metros from every other state. A metro's states are the postal
codes after the last `, ` of `metro_name`, split on `-` (`New York-Newark-Jersey City, NY-NJ`).

## 4. Repeated rows

From May 2017 a workbook repeats a row under each group it belongs to, the copies differing only in `o_group`
or `i_group`: an occupation that is a `broad` group and its only `detailed` occupation, and an industry that
is both `3-digit` and `4-digit` (`327000`). They share a key, so the build merges them by key. An occupation
listed `broad` and `detailed` is `detailed`, and an industry's level does not depend on `i_group`.

| Year | Keys with more than one row | | Year | Keys | | Year | Keys |
|---|---:|---|---|---:|---|---|---:|
| 2017 | 3,086 | | 2020 | 4,322 | | 2023 | 3,490 |
| 2018 | 3,040 | | 2021 | 3,370 | | 2024 | 3,511 |
| 2019 | 4,348 | | 2022 | 3,465 | | 2025 | 3,509 |

The merge is safe only because the copies agree, which `rows_reconcile` asserts (section 7): two different
names or numbers under one key fail the year. A number against an empty or marked cell is not a difference,
and the number is kept: that happens once in 15 years (May 2017, state government `999201`, occupation
`15-2090`: `tot_emp` is `290` on the `broad` row and `**` on the `detailed` one).

## 5. `series` (time.series, current release)

Long, one row per BLS series x year, because the series is what `time.series` adds over the workbooks: its
values equal the 2025 workbook's on every shared cell except last-digit rounding of
`employment_per_1000_jobs` and `location_quotient` (122 and 127 of 235,695 shared state, metro and nonmetro rows,
`1.33` against `1.34`).

- **Build**: `series` joined to `data_1_alldata` on `series_id` (1:1 both ways), dimension names joined from
  `area`, `industry` and `occupation` (no code missing). `period` is `A01` and `year` 2025 on every row.
- **Decoded beside BLS's codes**: `industry_code` (`31--34`, `611002`, `000001`) is kept and also given as
  `naics_code` + `ownership` exactly as the workbook tables write them (`31-33`, `611000` + `state`,
  `000000` + `private`), with `ownership` `all` for an industry as a whole; `occupation_code` gets its hyphen
  back; `area_type` is `national` (`N`), `state` (`S`), `metro` (`M` with `area_code` starting `00`) or
  `nonmetro` (other `M`); `measure` is the datatype as the workbook tables' column name.
- **`value_status`** from the data row's footnote: none `published` 5,832,634; `8` `not_released` 88,052; `5`
  `top_coded` 4,338; `4` `not_applicable` 98,946. `value` is null exactly when the status is not `published`.
- **Scope**: national 2,017,155 rows (444 industry codes, 1,104 occupations, 15 measures); state 635,936 (54
  areas); metro 2,550,391 (393); nonmetro 820,488 (135); the area types carry 17 measures and industry
  `000000` only.
- **Not carried**: `series.footnote_codes` (constant per datatype), `series_title`, `seasonal` (`U` on every
  row), `state_code`, `sector_code`, `begin_*` / `end_*`, `period`.

What the workbook tables hold for May 2025 that `series` does not: 290 broad and minor groups with a single
published child (1,394 national occupation codes against 1,104) and the nonmetro areas `6600001`
(Guam) and `7800001` (Virgin Islands). `time.series` also names things differently (`National` for `U.S.`,
`Sector 22 - Utilities` for `Utilities`, two occupation names: `&` for `and`, a dropped `Supervisors`); each table keeps its source's names.

## 6. Metadata flow and null policy

| Metadata | Where it goes |
|---|---|
| Names (industry, sector, occupation, area) | Each row's own workbook titles, so a year keeps the names of its release. Only `sector_name` and the all-owner `industry_name` of `national_ownership` are joined, from the same workbook |
| Hierarchy | `industry_level`, `occupation_group` (section 3). Parent = `sector_code` / `sector_name` (`national_industry` only) |
| `*`, `**` | Null. They only say why a value is missing, and the null pattern shows that |
| `#` (top-coded) | Null, with `hourly_wages_top_coded` / `annual_wages_top_coded`. Two flags are needed, not one: an annual-only occupation can be top-coded in annual cells only |
| `annual`, `hourly` (only that unit is published) | Dropped: the other unit's six columns are null |
| `pct_total` | `pct_of_industry_employment` on `national_industry` and `national_ownership` (never filled on cross-industry rows, so not on `national_occupation`) |
| `jobs_1000`, `loc_quotient` | `employment_per_1000_jobs`, `location_quotient` on the four area tables (never published for the nation) |
| `i_group`, `own_code`, `prim_state`, `pct_rpt` | Not carried (sections 2, 3; `pct_rpt` is 2021+ only) |
| Lineage | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` of the raw rows, so every lake layer ends with the same three (`duckdata.LINEAGE`). Each is the `max` over the workbook rows merged into one, which is the workbook's one value: all three are constant per `year`. `series` takes them from `data_1_alldata`. `dd_sourced_at` is never the build's own clock. No `dd_built_at`: DuckLake snapshots record the write |

- **Nullable: the measure columns only** (15 in the national tables, plus `pct_of_industry_employment` or the
  two area measures; `value` in `series`). A null always means "BLS published no number for this cell".
  Nothing is filled or imputed: there is no 0 for a suppressed value, no cap for a top-coded value, no 1.0
  location quotient for the nation, and no annual = hourly x 2,080.
- **Everything else is NOT NULL**, and DuckLake enforces it through the migration's DDL: keys, names, levels,
  codes, flags and lineage.
- How to read a null pattern, with counts:
  [methodology_and_comparability.md](methodology_and_comparability.md#markers-and-top-coding).

## 7. What a build guarantees

A workbook table is replaced one year at a time (delete the year, insert it, one transaction), so a year that
fails keeps its previous rows, and a year whose workbook is no longer in `raw.bls.oews` keeps its built rows:
nothing removes them. Before a year is written, `oews_checks` asserts four invariants on it, each naming its
offending rows:

| Check | Invariant | Catches |
|---|---|---|
| `unique_key` | One row per key | A sector with two titles fanning the `sector_name` join out. DuckLake cannot enforce UNIQUE |
| `labels_found` | Only the measures are null | A year after the last verified one (no `methodology_code`); an untitled industry, occupation or area; a sector or an all-owner industry with no row of its own; an `o_group`, NAICS or area code the rules of section 3 do not know |
| `effective_matches_period` | `dd_effective_date` is April 1 of `year + 1` | A workbook stamped under another year's file name, or the release rule changed in `dd_scrape` and not here |
| `rows_reconcile` | The year holds exactly the keys of its workbook's rows for the table, the rows of one key agree on every name, value and flag, and every workbook row is of an `area_type` some table takes | A repeated row whose copies differ (section 4), a frame that is not this year's build (filtered, or another year's), a new `area_type` |

`rows_reconcile` reads the workbook again through the same decoding the build starts from, so it does not
re-implement the translation: it cannot see a value in the wrong column, or a national row sent to the wrong
one of the three national tables. Tests pin every measure to its workbook column and the three-way split to
seeded rows instead.

`series` is replaced whole in one transaction after `oews_series_checks`: `unique_key` (one row per
`series_id`), `labels_found` (only `value` is null), `value_matches_status` (`value` is null exactly when
`value_status` is not `published`), `effective_matches_period`, `single_period` (`data_1_alldata` holds one
`(year, period)`, the annual `A01`) and `rows_reconcile` (the rows are the series of `raw.bls.oews.series` and
the observations of `data_1_alldata`, one to one).

## 8. Using the tables

**What adds up** (May 2025; a total is always a row, never a sum, so filter the level before adding):

| Sum | Against | Result |
|---|---|---|
| `national_industry`, `occupation_code = '00-0000'`, `industry_level = 'sector'` | 155,495,730 | 155,495,740 |
| the same at `naics3` | 155,495,730 | 155,495,830; `naics4` and below fall short (146.8M at `naics4`): not every industry is published at every level |
| `national_occupation`, `occupation_group = 'major'` (22 groups) | 155,495,730 | Exact |
| `national_occupation`, `occupation_group = 'detailed'` | 155,495,730 | 13,890 short: withheld occupations stay inside the totals |
| `state`, `occupation_code = '00-0000'`, `state_fips < '60'` (50 states and DC) | the nation | Within 50 jobs in every year but 2024 (+6,130). The territories are not in the national tables |
| `metro` + `nonmetro`, all occupations | the nation | 150,863,000: short of the nation |
| `national_ownership`, `naics_code = '000000'`: `private` + `government` | 155,495,730 | Exact; never add `government` to `federal`, `state`, `local`, and never sum across `naics_code` (section 2) |

**Joins.**

| From | To | On |
|---|---|---|
| Any workbook table | Another, same year | `(year, occupation_code)`; codes are not comparable across `methodology_code` (SOC) or `area_vintage` (areas) |
| `nonmetro` | `state` | `(year, state_fips)` |
| `state` | `series` | `area_code = state_fips \|\| '00000'`, `area_type = 'state'` |
| `metro` | `series` | `area_code = '00' \|\| metro_code` (all 393 match) |
| `nonmetro` | `series` | `area_code = nonmetro_code` (135 of 137: `6600001` and `7800001`, 425 rows, have no series) |
| `national_industry` | `series` | `naics_code`, `occupation_code`, `ownership = 'all'`, `area_type = 'national'` |
| `national_ownership` | `series` | `naics_code`, `ownership`, `occupation_code` |
| `state` | QCEW | `area_fips = state_fips \|\| '000'`, or `using (year, state_fips)` on the clean `qcew.state_*`: 53 of 54 in every May 2011-2025, names identical; QCEW has no Guam (`66`, 3,692 rows) |
| `metro` | QCEW | `area_fips = 'C' \|\| left(metro_code, 4)`, or `using (year, metro_code)` on the clean `qcew.msa_*`; the metro sets match from May 2024 only (393 of 393). 350 of 380 match in May 2011-2012, 343 of 380 in 2013-2014 and 373 of 394-396 in 2015-2023 (the 21 New England NECTAs never match); in May 2013-2014 at least 22 matched codes cover other counties (41540 Salisbury: OEWS 0.35 of QCEW) |
| `national_industry` | QCEW | Sector codes as they are; other NAICS codes right-stripped of zeros ([identifiers](identifiers_and_crosswalks.md#industries-and-ownership)). Against QCEW of the same year, May 2022-2025 match sector 20 of 20, NAICS3 85 of 85, NAICS4 224 of 241, NAICS5 52 of 52, NAICS6 10 of 10 (NAICS4 227 of 244 in 2017-2021); the misses are the `A` groups (`3250A1`) and `999100`-`999300`. OEWS `99` and `999000` (government) join QCEW's Unclassified `99`/`999` by code: exclude them. May 2011 also misses `722100`, `722200`, `443120` (QCEW 2011 is on NAICS 2012) |

**Reading the rows.**

- Ranking by pay: a top-coded wage is null, and it is the highest. Put a null, flagged
  median first (`order by (hourly_median_wage is null and hourly_wages_top_coded) desc,
  hourly_median_wage desc nulls last`), or the best-paid occupations of 2011-2024 drop out of the ranking
  (the flag alone also marks rows where only p90 is coded). In 2025 BLS publishes most of those percentiles and the flags are rare
  (26 rows of `national_industry`, none of `national_occupation`).
- `employment` 99999 is a BLS placeholder, not a count (31 rows of 2011-2013, section 3): exclude it from
  sums. With it the detailed occupations of 2013 add up to 100,089 more than All Occupations.
- A workbook table cannot tell an occupation paid in one unit only from a wage that was not released: both
  are null wages with false flags. `series.value_status` tells them apart (`not_applicable`, `not_released`).
- The all-occupations row (`00-0000`) of `national_industry` is named `Industry Total` in 2015-2018 and
  `All Occupations` otherwise; filter on the code.
- `metro_division` rows lie inside `metro` rows: never add the two tables.
- A nonmetro code is an OEWS definition, not stable across `area_vintage`, and joins to nothing outside OEWS.
- New England metros are NECTA codes before 2024 and CBSA codes from 2024, none shared: 9 of the 17 titles match by name.

## 9. Rejected and deliberately not done

- **One wide table with `area_type` / `ownership` columns** (the QCEW shape, and V7's `national` / `geo`):
  every query needs three filters to be right.
- **`metro` + `nonmetro` in one table**: no overlap, but different keys to the outside world (CBSA against
  state) and a nonmetro code is not stable across `area_vintage`.
- **Splitting tables by occupation group or industry level**: 5 x 5 tables; the `Literal` columns and "filter
  the level before adding" stay a documented filter.
- **A wide `series` table**: it duplicates the 2025 workbook rows and loses `series_id` and the per-value status.
- **Merging `series` into the workbook tables**: two sources for one year, and the 290 single-child groups and
  nonmetro `6600001`, `7800001` exist only in the workbook.
- **Area definitions inside `methodology_code`**: 11 codes, 3 of them meaningless for national tables.
- **Separate `soc_vintage` / `naics_vintage` columns, and the top-code ceiling as a column**: constant within
  a `methodology_code`; the [methodology_code table](methodology_and_comparability.md#methodology_code)
  carries them. The $90 and $100 ceilings are inferred from lake maxima, not a BLS page.
- **A `prim_state` column on `metro`**: 2020+ only, and it drops multi-state metros from other states.
- **`pct_rpt`**: 2021+ only. **`own_code` as a scope column on `national_industry`**: not clean enough
  (section 2).
- **Per-measure `_status` columns in the workbook tables**: the null pattern plus the two flags already tell
  the cause; a workbook `*` alone does not say which footnote applies. `series` has the status, from the
  footnote.
- **Crosswalking occupations, industries or areas across vintages**: each year is published as BLS classified
  it. `year` is a vintage label, not a panel index; BLS discourages time-series use.
- **Dropping the broad and minor groups that hold one detailed occupation** (to match `time.series`): they
  are published rows, at their own `occupation_group`.
- **1997 to 2010**: not in `raw.bls.oews` (per-level legacy `.xls` files; see the
  [sourcing file](../../../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md), "Pre-2011 per-level workbooks").
- **The MB3 research estimates for 2015 to 2020**: BLS's recomputation of those years under the current
  method is a separate product, not fetched. The official files are what the tables hold.
- **Build-time gates** (a marker whitelist beyond the strict cast, an `i_group` cross-check of
  `industry_level`, a per-year row-count floor): each guards something a cheaper check already catches.
- **A whole-number guard on employment**: 0 non-whole values in 15 years; the strict Int64 cast fails a
  fractional one.
- **Int64 annual wages**: all money stays Float64, so there is one dtype and no migration the day cents appear.
- **Mapping or dimension tables in `data.bls.oews`, and `comment on`**: names are inlined, and DuckDB cannot
  address a table in a nested schema in `comment on`; the column comments are in the V10 file.
