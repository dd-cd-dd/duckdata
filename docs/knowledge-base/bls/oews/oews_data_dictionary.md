# OEWS raw data dictionary (`duckdata.raw.bls.oews.*`)

Two independent sources: the yearly all-data workbooks (May 2011 to May 2025) and the `time.series` files
(current release only). Their codes differ: see [identifiers and crosswalks](identifiers_and_crosswalks.md).

## `oesm11all` .. `oesm25all` (one table per May workbook; the table name carries the year)

Every column is a nullable VARCHAR (blank cells null; markers `*`, `**`, `#`, `~` kept as text, see
[markers](methodology_and_comparability.md#markers-and-top-coding)). A row is an area x industry x ownership x
occupation. From 2017 the key (`area`, `naics`, `own_code`, `occ_code`) repeats on 3,040 to 4,348 keys a year
(2 rows, or 4 on 9-28 keys) under different `i_group` / `o_group` values, with identical measures except one
2017 key; 2011-2016 have no repeats.

| Field | Years | Values and semantics |
|---|---|---|
| `area` | all | `99` U.S.; 2-digit FIPS state/territory; 5-digit metro or division; 7-digit nonmetro |
| `area_title` | all | Area name as that year writes it |
| `area_type` | all | `1` U.S., `2` state/DC, `3` territory, `4` metro, `5` division (to 2017), `6` nonmetro |
| `prim_state` | 2020+ | Primary state postal code, `US` for the nation; not a metro's full state set |
| `naics` | all | `000000` all; 19 sectors (`11`, `31-33`, `44-45`, `48-49`, ...) and `99` government; else 6 chars |
| | | On that year's NAICS; from 2017 OEWS combinations with a letter (`3250A1`) |
| `naics_title` | all | Industry title; null on `491100` in 2011 (112 rows), `722511` in 2012 (238) |
| `i_group` | 2017+ | `cross-industry`, `cross-industry, ownership`, `sector`, `3-digit`..`6-digit` |
| | 2019+ | Also `3-digit, ownership`, `4-digit, ownership` |
| `own_code` | all | `1` federal, `2` state, `3` local, `5` private, sums (`123`, `235`, `1235`, `57`..); drifts, see [identifiers](identifiers_and_crosswalks.md#industries-and-ownership) |
| `occ_code` | all | SOC with hyphen (`15-1252`), `00-0000` all, on that year's SOC; some OEWS aggregates |
| `occ_title` | all | Occupation title as that year writes it |
| `o_group` | all | `total`, `major`, `minor`, `broad`, `detailed` (`detail` 2012-2015) |
| | 2011 | Only `total`/`major` set, null on 315,325 rows |
| `tot_emp` | all | Wage-and-salary jobs, rounded to 10, excluding self-employed; or `**` |
| `emp_prse` | all | Percent relative standard error of `tot_emp`; or `**` |
| `jobs_1000` | all | Jobs per 1,000 in the area; or `**`; null on national rows |
| `loc_quotient` | all | Occupation's share of area jobs / its share of U.S. jobs; `**` (2019: null); null on national rows |
| `pct_total` | all | Percent of the industry's employment; or `**`; national industry rows only |
| `pct_rpt` | 2021+ | Percent of industry establishments reporting it; or `**`, `~`; national rows only |
| `h_mean`, `a_mean` | all | Mean hourly / annual wage, USD; or `*`, `#` |
| `mean_prse` | all | Percent RSE of the mean wage; or `*`. Percentiles have no RSE |
| `h_pct10` .. `h_pct90` | all | Hourly p10, p25, `h_median`, p75, p90, USD; or `*`, `#` |
| `a_pct10` .. `a_pct90` | all | Annual p10, p25, `a_median`, p75, p90, USD; or `*`, `#` |
| `annual` | all | Only annual wages released: `1` through 2017, `TRUE` from 2018; else null |
| `hourly` | all | Only hourly wages released: as `annual`; never set in 2011 |

Columns besides lineage: 29 (2011-2016), 30 (2017-2019), 31 (2020), 32 (2021-2025).

## `time.series` tables (release `2025A01` only; BLS overwrites them each release)

All VARCHAR except `year`, `begin_year`, `end_year`, `sort_sequence` SMALLINT, `value` DOUBLE, `display_level`
TINYINT, `selectable` BOOLEAN.

| Table | Field | Values and semantics |
|---|---|---|
| `series` | `series_id` | 25 chars, layout in [identifiers](identifiers_and_crosswalks.md#series_id) |
| | `seasonal` | Always `U` |
| | `areatype_code` | `N`: 444 industries, datatypes `01`-`15`; `S`, `M`: `000000` only, `01`-`17` |
| | `area_code` | `0000000` U.S.; `SS00000` state; `00` + CBSA metro; FIPS + 5 digits nonmetro |
| | `industry_code`, `occupation_code`, `datatype_code`, `sector_code` | Join their code tables |
| | `state_code` | FIPS, `00` U.S.; metros: primary state only |
| | `series_title` | Display label, redundant with the codes |
| | `footnote_codes` | `1` datatype `01`; `2` `04`, `11`-`15`; `3` `02`, `05`; else null |
| | `begin_year`, `end_year`, `begin_period`, `end_period` | Always `2025`, `A01` |
| `data_1_alldata` | `series_id`, `year`, `period` | One row per series (6,023,970); `2025`, `A01` only |
| | `value` | In the unit of `datatype_code`; null on 191,336 rows, exactly those with a footnote |
| | `footnote_codes` | `4` hourly-only or annual-only (98,946), `5` top-coded (4,338), `8` not released (88,052) |
| `area` | `area_code`, `area_name` | 583: `N` 1; `S` 54 (50 states, DC, `66`, `72`, `78`) |
| | | `M` 393 metro + 135 nonmetro |
| | `state_code`, `areatype_code` | As in `series` |
| `areatype` | `areatype_code`, `areatype_name` | `N` national, `S` state, `M` metro or nonmetro |
| `datatype` | `datatype_code`, `datatype_name` | `01` employment, `02` its RSE, `03`/`04` hour/year mean |
| | | `05` mean wage RSE, `06`-`10` hourly and `11`-`15` annual p10..p90, `16` per 1,000 jobs, `17` LQ |
| `footnote` | `footnote_code`, `footnote_text` | `1`-`3` series-level, `4`, `5`, `8` observation-level |
| | | `5` states the top-code threshold (`$115.00`/hr, `$239,200`/yr in 2025) |
| `industry` | `industry_code`, `industry_name` | 444: `000000`, `000001` private, `999001` government |
| | | `999101`, `999201`, `999301` federal/state/local; sectors `NN--MM` and `99-100`, zero-padded NAICS |
| | | `611`/`622` ownership splits end `2` state, `3` local, `5` private |
| | `display_level` | `0`..`5` holding 1, 2, 23, 85, 247, 86 codes; levels overlap, never sum across |
| `occupation` | `occupation_code`, `occupation_name` | 1,104: SOC 2018 without hyphen or OEWS aggregate |
| | `occupation_description` | SOC definition; `''` (not null) on the 274 non-detailed rows |
| | `display_level` | `0` total + 22 major (23), `1` minor (88), `2` broad (163), `3` detailed (830) |
| both | `selectable`, `sort_sequence` | Always `true`; display order, parent before child |
| `sector` | `sector_code`, `sector_name` | 21: `00--01` all, `NN--MM` sectors, `99-100` government |
| `release` | `release_date`, `description` | One row: `2025A01` (an identifier, not a date), `May 2025` |
| `seasonal` | `seasonal_code`, `seasonal_text` | `S`, `U` |

## Lineage columns (every raw table, never null; [model](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Semantics |
|---|---|---|
| `dd_effective_date` | DATE | Workbooks, `data_1_alldata`: April 1 after the May reference (`oesm24all`: `2025-04-01`); other tables: UTC date of `dd_as_at_date` |
| `dd_as_at_date` | TIMESTAMPTZ | Source `Last-Modified`; workbooks are re-posted each release, so an upper bound. A table keeps every upload fetched: read the current one, the last `dd_sourced_at` holding the latest `dd_as_at_date` ([query](../../../sourcing/bls/README.md#which-upload-is-current)) |
| `dd_sourced_at` | TIMESTAMPTZ | Start of the fetch run that downloaded the file |

## References

| Source | Used for |
|---|---|
| [OEWS tables and all-data workbooks](https://www.bls.gov/oes/tables.htm) | `oesm<YY>all` workbook downloads |
| [oe.txt](https://download.bls.gov/pub/time.series/oe/oe.txt) | `time.series` layout |
| [oe.footnote](https://download.bls.gov/pub/time.series/oe/oe.footnote) | Footnote texts |
| [OEWS FAQ](https://www.bls.gov/oes/oes_ques.htm) | Employment and wage definitions |
| [SOC 2018](https://www.bls.gov/soc/2018/home.htm) | Occupation codes |
