# OEWS clean-table refactor: source-fidelity-first

Every number below was measured on the lake on 2026-11-11 (`lake.raw.bls.oews.oesm11all..oesm25all`, `series`,
`data_1_alldata`, dimension files) unless a URL is given. Nothing was written.

Principle: a clean table holds exactly one estimate domain of the source, with exactly the measures BLS publishes
for that domain, and a code changes only where the source measurably changes.

## 0. What the raw files contain (the measured breaks)

**Three estimate domains in every workbook, each with its own measure set** (holds in all 15 years):

| Domain | Workbook rows | `jobs_1000`, `loc_quotient` | `pct_total` (`pct_rpt` from 2021) | Rows, 2025 |
|---|---|---|---|---:|
| Nation, cross-industry, by ownership | `area_type = 1`, `naics` in `000000 000001 999001 999101 999201 999301` | blank on every row | blank (two quirks, section e) | 7,055 |
| Nation, by industry | `area_type = 1`, any other `naics` | blank on every row | a number or `**` on every row (0 blanks, 15 years) | 170,352 |
| Area, cross-industry | `area_type` 2-6 (`naics` is `000000` on every row, 15 years) | a number or `**` (2019: `loc_quotient` blank instead of `**`, 17,210 rows) | blank on every row | 236,120 |

The six cross-industry codes are exactly `i_group like 'cross-industry%'` in 2017-2025 (0 mismatches per year).
This is also how BLS ships the per-level files (national / by ownership / industry / state / MSA / nonmetro).

**Structural changes by year** (`+a/-d` = codes added / dropped against the prior year's workbook):

| Year | Columns | Markers / cells | Occupation codes | National `naics` | Areas (metro+division, nonmetro) | Highest published percentile (hourly / annual) |
|---|---|---|---|---|---|---|
| 2011 | base 29; no `i_group` | `o_group` blank on 796 of 819 codes; `annual`/`hourly` = `1` | 819 (total, major, detailed only) | 461 | 380+34, 172 | 89.99 / 187,190 |
| 2012 | | `o_group` `detail`; `own_code` `5` on cross-industry (elsewhere `1235`) | 1,394: +593/-18 (minor, broad added; detailed +43/-18) | +2/-3 | same | 89.99 / 187,190 |
| 2013-14 | | 2014 `own_code` `35`, `57` appear | +2/0, +1/-3 | 0 | same | 89.99 / 187,190 |
| 2015 | | total row titled `Industry Total` on industry rows (2015-18) | 0 | +10/0 | +40/-22, +3/-8; 181 titles changed: 394+38, 167 | 89.99 / 187,180 |
| 2016 | | `o_group` `detailed`; `own_code` null on `999000` (1,154 rows) | 0 | 0 | 0 | **99.99 / 207,980** |
| 2017 | **+`i_group`** | **twin rows start** (3,086 keys repeated) | +5/-23 | **+14/-64** (420) | +1 | 99.99 / 207,980 |
| 2018 | | `annual`/`hourly` = `TRUE` | 0/-3 | 0 | **divisions gone (-38); nonmetro +30/-63 = 134** | 99.99 / 207,970 |
| 2019 | | `i_group` gains `3-digit, ownership`, `4-digit, ownership` | **+89/-146** (1,316) | 0 | +1 | 99.99 / 207,980 |
| 2020 | **+`prim_state`** | | 0 | 0 | 0 | 99.99 / 207,980 |
| 2021 | **+`pct_rpt`** (marker `~`) | `**` employment cells 27,263 -> 15,059; max `h_mean` 151.84 -> 197.71 | **+104/-24** (1,396) | 0 | nonmetro +2 (Guam, VI) | 99.99 / 207,980 |
| 2022 | | | 0/-1 | **+31/-37** (414) | 0 | **114.97 / 239,140** |
| 2023 | | | +1/0 | 0 | 0 | 114.99 / 239,180 |
| 2024 | | | 0 | 0 | **+33/-36, +12/-11; 125 titles changed: 393, 137** | 114.97 / 239,140 |
| 2025 | | `#` cells on upper percentiles only: 13,741 rows (2024) -> **18** | 0/-2 | 0 | 0 | **467.53 / 972,450** |

`time.series` (current release): 6,023,970 series = 6,023,970 observations, all `2025`/`A01`/seasonal `U`;
`series_id = 'OE' || seasonal || areatype || area || industry || occupation || datatype` on every row; 370,172
cells (N 134,477 x 15 datatypes, S 37,408 x 17, M 198,287 x 17); 191,336 null values, each with exactly one
observation footnote (`4` 98,946, `5` 4,338, `8` 88,052); every non-null value has none. Series footnotes are a
function of datatype (`1` = 01; `2` = the six annual wages; `3` = 02 and 05). Every code resolves in its dimension file.

## a. `methodology_code`

A code denotes **how a number was estimated and what a published / top-coded wage means**. It is a pure function of
`year`; the 2025 `time.series` rows carry the same code as the 2025 workbook (same estimates: section 7 of
`clean_tables.md`, all 15 shared measures equal). Five codes; a year the mapping does not list fails the build.

| Code | Years | Estimation | Wage collection, open top interval (`#` means "at least") | Backed by |
|---|---|---|---|---|
| `DB-90` | 2011-2015 | Design-based: weighted six-panel sample benchmarked to QCEW; older panels' wages aged by the Employment Cost Index | 12 intervals; $90.00/h = $187,200/y | Lake: no percentile above 89.99 / 187,190; method: [history](https://www.bls.gov/opub/hom/oews/history.htm) |
| `DB-100` | 2016-2020 | Same | 12 intervals; $100.00/h = $208,000/y | Lake: max 99.99 / 207,980 from 2016 |
| `MB3-100` | 2021 | MB3 model-based (every population establishment observed or imputed from 5-10 nearest-neighbour donors); wages aged by OEWS-derived factors | Exact rates for government and some others, 12 intervals otherwise; $100.00/h | Lake: `pct_rpt` appears, `**` employment cells halve, max still 99.99; [May 2021 technical notes](https://www.bls.gov/oes/2021/may/oes_tec.htm), [MB3](https://www.bls.gov/oes/oes-mb3-methods.htm) |
| `MB3-115` | 2022-2024 | MB3 | "Most respondents report exact wage rates"; intervals for the rest; $115.00/h = $239,200/y | Lake: max 114.99 / 239,180; [May 2022 technical notes](https://www.bls.gov/oes/2022/may/oes_tec.htm), [concepts, table 1](https://www.bls.gov/opub/hom/oews/concepts.htm) |
| `MB3-115P` | 2025 | MB3 | As `MB3-115`, but percentiles above the top interval are published as values | Lake: max 467.53 / 972,450; percentile-only `#` rows 13,741 -> 18; whole-row `#` 362; `oe.footnote` 5 still reads $115.00 / $239,200; [FAQ](https://www.bls.gov/oes/oes_ques.htm) |

Unverified against a BLS page (lake-measured only): the exact $90 and $100 bounds and their first panel. The
verification round should read the `#` note of the 2015, 2016 and 2021 workbooks' field-description sheets.

Classification vintages are **not** in the code (folding them in gives 11 codes over 15 years: 2011, 2012-14,
2015, 2016, 2017, 2018, 2019-20, 2021, 2022-23, 2024, 2025). They are columns of `oews.vintage` (section b.5):

| Column | Value -> years |
|---|---|
| `occupation_classification` | `SOC2000/2010` 2011; `SOC2010` 2012-2016; `SOC2010-A17` 2017-2018 (21 detailed replaced by 10 aggregations); `SOC2010/2018` 2019-2020; `SOC2018` 2021- |
| `industry_classification` | `NAICS2007` 2011; `NAICS2012` 2012-2016; `NAICS2017` 2017-2021; `NAICS2022` 2022- |
| `area_definition` | `CENSUS2000` 2011-2014; `CENSUS2010-DIV` 2015-2017; `CENSUS2010` 2018-2023 (no divisions, nonmetro consolidated); `CENSUS2020` 2024- |

## b. Tables

All in `lake.data.bls.oews`, declared in `incubator/V10__data_bls_oews_domains.sql`, schemas mirrored exactly by
`OEWS_TABLES` (`type OewsTable = Literal["oews.nation", "oews.industry", "oews.area", "oews.series", "oews.vintage"]`).
`W` = the 13 wage columns as today (`hourly_{mean,p10,p25,median,p75,p90}_wage`, `annual_..._wage`,
`mean_wage_rse_pct`, all `double` nullable) + `hourly_wages_top_coded`, `annual_wages_top_coded` (`boolean not null`).
`L` = `dd_effective_date date`, `dd_as_at_date timestamptz`, `dd_sourced_at timestamptz`, all `not null`.
Nullable = measures only; null = "BLS published no number".

| # | Table | Grain / key | Fed by | Rows 2011 | Rows/yr 2012-2025 |
|---|---|---|---|---:|---:|
| 1 | `nation` | `(year, ownership, occupation_code)` | `oesm<YY>all`, domain 1 | 3,910 | 6,537-7,037 (2025: 7,016) |
| 2 | `industry` | `(year, industry_code, occupation_code)` | `oesm<YY>all`, domain 2 | 86,069 | 158,348-177,614 (2025: 166,850) |
| 3 | `area` | `(year, area_code, occupation_code)` | `oesm<YY>all`, domain 3 | 248,591 | 221,444-256,598 (2025: 236,120) |
| 4 | `series` | `(series_id)` | `series`, `data_1_alldata`, `area`, `industry`, `sector`, `occupation` | - | 6,023,970 (current release only) |
| 5 | `vintage` | `(year)` | constants checked against `oesm<YY>all` | 1 | 1 (15 total) |

Row counts are distinct keys (twins merged as today). 1 + 2 = today's `national` (2025: 7,016 + 166,850 = 173,866);
3 = today's `geo` minus its national rows (237,514 - 1,394).

**1. `oews.nation`** - the nation, cross-industry, one ownership universe per row.

| Column | Type | Null | From |
|---|---|---|---|
| `year` | smallint | no | file |
| `ownership` | varchar | no | `Literal["all","private","government","federal","state","local"]` from `naics` `000000/000001/999001/999101/999201/999301` (not from `own_code`: `5` for all-owners in 2012) |
| `industry_code` | varchar | no | the `naics`, = the `time.series` code; join to `series` |
| `occupation_code`, `occupation_name` | varchar | no | `occ_code` without hyphen, `occ_title` |
| `occupation_level` | tinyint | no | `o_group` (2011: blank = 3) |
| `employment` | bigint | yes | `tot_emp` |
| `employment_rse_pct` | double | yes | `emp_prse` |
| `W` | | | |
| `methodology_code` | varchar | no | `year` |
| `L` | | no | |

**2. `oews.industry`** - the nation by industry (sector, 3-, 4-, 5-, 6-digit, the 611/622 ownership splits).
Columns of today's `national` (`year, industry_code, industry_name, industry_level, sector_code, sector_name,
occupation_code, occupation_name, occupation_level, employment, employment_rse_pct`), then:

| Column | Type | Null | From |
|---|---|---|---|
| `industry_employment_share_pct` | double | yes | `pct_total` (`**` -> null); 0 blanks in 15 years |
| `establishments_reporting_pct` | double | yes | `pct_rpt`, 2021 on (whole percent, 1-100); null before 2021 and on `**`, `~` |
| `establishments_reporting_under_half_pct` | boolean | no | `pct_rpt = '~'` (50,694 rows in 2025); false before 2021 |
| `W`, `methodology_code`, `L` | | | as table 1 |

`industry_level` is 2-5 here (0-1 and the three governments are `nation`). Codes stay the `time.series` codes
(already proven equal to `oe.industry` on all 444 for 2025).

**3. `oews.area`** - states, metros, divisions (to 2017), nonmetro areas; cross-industry.

| Column | Type | Null | From |
|---|---|---|---|
| `year` | smallint | no | |
| `area_type` | varchar | no | `Literal["state","metro","metro_division","nonmetro"]` from `area_type` 2,3 / 4 / 5 / 6 |
| `area_code`, `area_name` | varchar | no | today's `geo_area`, `geo_name` (renamed to the `time.series` names) |
| `occupation_code`, `occupation_name`, `occupation_level` | | no | |
| `employment`, `employment_rse_pct` | bigint, double | yes | |
| `employment_per_1000_jobs`, `location_quotient` | double | yes | `jobs_1000`, `loc_quotient`; now null only when BLS withheld the cell |
| `W`, `methodology_code`, `L` | | | |

**5. `oews.vintage`** - one row per built year; what a `year` means.
`year smallint`, `methodology_code`, `occupation_classification`, `industry_classification`, `area_definition`
(varchar, Literals of section a), `top_code_hourly_wage double`, `top_code_annual_wage double` (90/187,200;
100/208,000; 115/239,200), `L` (the workbook's). All `not null`. Source in python:
`_VINTAGES: Final[Mapping[int, Vintage]]` (`Vintage` a NamedTuple). Written in the year's transaction after checks
that tie the constants to the workbook: no numeric percentile >= the top code (years <= 2024); `pct_rpt` column
present iff code starts `MB3`; `area_type = 5` rows present iff `area_definition` is `CENSUS2000` or
`CENSUS2010-DIV`; `o_group` has `minor` iff not `SOC2000/2010`.

Checks on 1-3, per year: today's four (`unique_key`, `labels_found`, `effective_matches_period`, `rows_reconcile`)
plus `domains_partition`: the three domain filters cover every workbook row exactly once.
Build order per year: `vintage`, `nation`, `industry`, `area`; one `(table, year)` per transaction as now.

## c. The current tables

| Table | Fate | Why |
|---|---|---|
| `oews.national` | **Dropped in V10; split** into `nation` (the 6 cross-industry codes) and `industry` | It mixes two domains: `pct_total`/`pct_rpt` exist only on industry rows, ownership is a key only on cross-industry rows. A new name, so no old query silently changes grain |
| `oews.geo` | **Dropped in V10; renamed** `area`, national rows removed | Its 819-1,396 national rows a year duplicate `national` and can never have `employment_per_1000_jobs` or `location_quotient` (0 numeric in 15 years): a structural null. Columns take the BLS names `area_*` |

Every published workbook cell keeps exactly one home; nothing else is lost except the 1,227 quirk cells of section e.
The old all-industry national view is `nation where ownership = 'all'`.

## d. `oews.series` (time.series, long)

One row per series = one observation, as BLS serves it; replaces the whole table in one transaction (raw holds one
release; `year` comes from the data). Not pivoted: a wide table would be a second copy of 2025 with fewer rows
(134,477 + 235,695 cells against 409,986 keys) and last-digit differences on 122 / 127 `jobs_1000` / `loc_quotient` cells.

| Column | Type | Null | From |
|---|---|---|---|
| `series_id` | varchar | no | key; 25 chars |
| `year` | smallint | no | `data_1_alldata.year` (2025); `period` is `A01` on every row, checked, not stored |
| `area_type` | varchar | no | `Literal["national","state","metro","nonmetro"]`: `N`, `S`, `M` with / without `00` prefix |
| `area_code`, `area_name` | varchar | no | `series`, `area` |
| `industry_code`, `industry_name`, `industry_level` | varchar, varchar, tinyint | no | `series`, `industry.display_level` |
| `sector_code`, `sector_name` | varchar | no | `series`, `sector` |
| `occupation_code`, `occupation_name`, `occupation_level` | varchar, varchar, tinyint | no | `series`, `occupation.display_level` |
| `datatype_code` | varchar | no | `01`-`17` |
| `measure` | varchar | no | the wide column name for the datatype (`employment`, `hourly_median_wage`, ...): joins to tables 1-3 by name |
| `value` | double | yes | 5,832,634 non-null |
| `status` | varchar | no | `Literal["published","unit_not_published","top_coded","not_released"]` = observation footnote none / `4` / `5` / `8`; check: `value is null` iff `status <> 'published'` |
| `methodology_code` | varchar | no | from `year` (`MB3-115P`) |
| `L` | | no | `data_1_alldata`'s |

Checks: `unique_key`; `labels_found`; `series_reconcile` (rows = `data_1_alldata` rows = `series` rows; id recomposes
from its parts); `status_matches_value`; `effective_matches_period`. Join to the wide tables:
`(year, area_code, occupation_code)` or `(year, industry_code, occupation_code)`. Not carried: `seasonal`, `begin_*`,
`end_*`, `period` (constant, asserted), `series_title` (derivable), series-level footnotes (function of datatype),
`state_code` (primary state of a metro: lossy), `occupation_description`, `selectable`, `sort_sequence`, `release`
(= `year`), `areatype` names.

## e. Risks and rejections

| Risk | Detail |
|---|---|
| $90 / $100 bounds | Inferred from the highest published percentile; confirm in the workbooks' field notes before the README states them |
| `MB3-115P` | BLS does not document which cells stay `#` in 2025 (362 whole rows, 18 percentile-only); the code says only "values above $115 may be published" |
| Quirk cells dropped | `pct_total` is filled on cross-industry rows twice: 48 rows in 2011, 1,179 (`999001`) in 2019. `nation` has no column for them (1,227 cells stay in raw) |
| `~` | Read as "under 0.5% of establishments" from the workbook note; verify. `pct_rpt` is null for 2011-2020 by absence of the column |
| `vintage` is curated | Its constants are checked against the workbook only where a file signal exists; NAICS vintage has none beyond code churn |
| 6M-row stage | `series` stages 6.0M x 21 columns in one transaction; today's largest stage is 260k rows. Build from `data_1_alldata` joined to `series` on `series_id`, then four small dimension joins |
| Breaking rename | `national`, `geo`, `geo_*` disappear; docs and tests move with V10 |
| Unknown year | A 2026 workbook fails until `_VINTAGES` gains a row: deliberate |

| Rejected | Why |
|---|---|
| Classification vintages inside `methodology_code` | 11 codes for 15 years; a code per year explains nothing |
| One code per estimator only (`DB`, `MB3`) | Hides the three top-code regimes, which change what a flagged null means |
| Per-row `soc_/naics_/area_` vintage columns | Constant per year; `vintage` joins on `year` |
| Raw `naics` + `own_code` as the industry key | `own_code` is unreliable (2012 `5` for `1235`, 2014 `35`, 2016 null on 1,154 rows) |
| A table per `i_group` (sector, 3-digit, ...), as BLS's per-level files | `industry_level` already separates them; `i_group` does not exist before 2017 |
| Separate `metro_division` or state / metro / nonmetro tables | Same columns and measures; `area_type` filters |
| Wide `series` table, or merging 2025 from `time.series` into tables 1-3 | Section d; the owner asked for a separate table |
| Per-year dimension tables (`occupations`, `industries`, `areas`) | Names are inline per row as the workbook has them; a dimension adds a join and no information |
| Keeping national rows in `area` with null LQ | Structural null and a duplicate of `nation` |
| `prim_state` | Only from 2020; primary state only |
| Accumulating past `time.series` releases | Raw holds one release; history is the workbook tables |
