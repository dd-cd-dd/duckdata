# OEWS raw data dictionary (`lake.raw.bls.oews.*`)

Every table below is in the schema `lake.raw.bls.oews`; `oews.series` is short for `lake.raw.bls.oews.series`.

## `oews.series` (one row per series; 6,023,970 rows for release 2025A01)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always. Unique key; joins to `oews.data_*.series_id`. | 25 chars, no padding after load: `OE` + `seasonal`(1) + `areatype_code`(1) + `area_code`(7) + `industry_code`(6) + `occupation_code`(6) + `datatype_code`(2), e.g. `OEUM001018000000000000001`. [oe.txt](https://download.bls.gov/pub/time.series/oe/oe.txt) says 30 chars; the file is right-padded to 30 and stripped on load. Decompose it via the columns below rather than slicing. |
| `seasonal` | VARCHAR | Always; only `U` occurs. | `U` not seasonally adjusted (see `oews.seasonal`). OEWS is annual cross-sectional, so no adjustment exists. Analysts can ignore it. |
| `areatype_code` | VARCHAR | Always. | `N` national, `S` state, `M` metropolitan or nonmetropolitan area (see `oews.areatype`). Sets which dimensions vary: `N` has all 444 industries and datatypes `01`-`15`; `S` and `M` have only industry `000000` and datatypes `01`-`17`. |
| `industry_code` | VARCHAR | Always; not `000000` only on `N` series. | 6-char OEWS industry code, joins `oews.industry`. `000000` cross-industry; NAICS-based codes zero-padded (`113300`); sector ranges like `11--12`; ownership aggregates `000001` private, `999xxx` government. Industry detail is published nationally only ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). |
| `occupation_code` | VARCHAR | Always. | SOC code without hyphen (`151252` = SOC 15-1252), `000000` all occupations; some are OEWS aggregates (e.g. `131198`). Joins `oews.occupation`; re-insert the hyphen before joining SOC/O*NET lists. |
| `datatype_code` | VARCHAR | Always; `16`, `17` only on `S`/`M`. | Which measure `value` holds, joins `oews.datatype`: `01` employment, `02` employment RSE %, `03`/`04` hourly/annual mean, `05` mean-wage RSE %, `06`-`10` hourly p10/p25/median/p75/p90, `11`-`15` annual p10..p90, `16` employment per 1,000 jobs, `17` location quotient. |
| `state_code` | VARCHAR | Always. | 2-digit state FIPS; `00` on the national series. For `M` areas it is only a primary state (metro `area_code` starts `00`, so it never equals the area prefix); 43 of 393 metros span several states, so do not roll metros up by it. Not part of `series_id`. |
| `area_code` | VARCHAR | Always. | 7-char area, joins `oews.area`: `0000000` national; `SS00000` state (`SS` = FIPS); `00` + 5-digit CBSA for metros (`0010180` Abilene, TX); state FIPS + 5 digits for OEWS-defined nonmetropolitan areas (`3900002`). Metro vs nonmetro is only decidable by the `00` prefix. [Area definitions](https://www.bls.gov/oes/current/msa_def.htm). |
| `sector_code` | VARCHAR | Always; `00--01` on every `S`/`M` series and on cross-industry `N` series. | Sector of `industry_code`, joins `oews.sector` (21 codes, e.g. `61--62`, `99-100` government). Not part of `series_id`; useful for grouping national industry rows. |
| `series_title` | VARCHAR | Always. | Human-readable `<datatype> for <occupation> in <industry> in <area>`, e.g. `Employment for All Occupations in All Industries in Abilene, TX`. Redundant with the code columns; display only. |
| `footnote_codes` | VARCHAR | Null when the series has no series-level footnote (about 45% of series). | Series-level footnote, joins `oews.footnote.footnote_code`; one code at most. `1` on employment series (detailed do not sum to totals), `2` on annual-wage series (`04`, `11`-`15`: hourly x 2,080), `3` on RSE series (`02`, `05`). Explanatory only; observation-level flags live in `oews.data_*.footnote_codes`. |
| `begin_year` | SMALLINT | Always; equals `end_year`. | First year with data. Every series is `2025` because the directory holds only the current release. |
| `begin_period` | VARCHAR | Always; only `A01`. | First period. `A01` = annual estimate, May reference period. |
| `end_year` | SMALLINT | Always. | Last year with data; same as `begin_year`. |
| `end_period` | VARCHAR | Always; only `A01`. | Last period; same as `begin_period`. |
| `dd_effective_date` | DATE | Always (NOT NULL); constant per load. | Lineage: when BLS meant the row to be available. A series catalogue row carries no period, so it is the UTC calendar date of the file's `dd_as_at_date` (`2026-05-15` for May 2025) and moves with every re-upload. |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL); constant per load. | Lineage: the file's HTTP `Last-Modified` (UTC), e.g. `2026-05-15 14:00:00+00` for May 2025. A timestamp despite its name; an upper bound on when a row last changed, not a per-row revision date. Used to skip unchanged files. |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL); constant per load. | Lineage: UTC start (whole seconds) of the `dd-scrape bls fetch` run that downloaded the file. A later run that finds the file unchanged leaves it as it is. |

## `oews.data_1_alldata` (observations; also `oews.data_0_current` when fetched by name, same layout and identical content)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always. One row per series (6,023,970). | Joins `oews.series.series_id`; `(series_id, year, period)` is unique. |
| `year` | SMALLINT | Always; only the current release year (`2025`). | Reference year of the estimate. BLS overwrites the files at each release, so this table never holds history. |
| `period` | VARCHAR | Always; only `A01`. | Annual estimate referenced to May of `year`, pooled from six semiannual panels over three years ([tech notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)). |
| `value` | DOUBLE | Null in 191,336 rows (source token `-`), always paired with a data `footnote_codes` of `4`, `5` or `8`. | The estimate, unit set by `datatype_code`: employment in jobs (rounded to 10, excludes self-employed); wages in USD (hourly 2 dp, annual integer); RSE in percent (1 dp); LQ a ratio; per-1,000 a rate. Wages are straight-time gross pay ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Suppressed cells for which neither employment nor wages are releasable are absent rather than null. |
| `footnote_codes` | VARCHAR | Null on 5,832,634 rows (no flag); non-null iff `value` is null. | Observation flag, joins `oews.footnote`: `4` wage not published in this unit (annual-only or hourly-only occupation; 98,946 rows), `5` top-coded, wage >= $115.00/hr or $239,200/yr (4,338), `8` estimate not released (88,052). Codes `6`, `7` do not exist. Analysts care: it explains every null `value`. |
| `dd_effective_date` | DATE | Always (NOT NULL); per row, from (`year`, `period`). | Lineage: the first day of the month BLS schedules the estimate's first release in: `A01` (May) of `year` -> April 1 of `year + 1`, so `2026-04-01` for (`2025`, `A01`). Nominal: May 2025 really came out on 2026-05-15, and a correction never moves it. |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL); constant per load. | Lineage: the file's `Last-Modified` (UTC), `2026-05-15 14:00:00+00` for May 2025. |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL); constant per load. | Lineage: UTC start of the run that downloaded the file. |

## `oews.area` (583 rows: 1 `N` + 54 `S` + 528 `M`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `state_code` | VARCHAR | Always. | 2-digit FIPS; `00` national. For metros only the primary state (a metro is listed once). 54 state-level areas = 50 states, DC, Guam `66`, Puerto Rico `72`, Virgin Islands `78`. |
| `area_code` | VARCHAR | Always. Key. | 7-char area code; same scheme as `oews.series.area_code` (`0000000`, `SS00000`, `00`+CBSA, FIPS+5 nonmetro). May 2025 has 393 metros and 135 nonmetro areas on OMB Bulletin 23-01 delineations ([history](https://www.bls.gov/opub/hom/oews/history.htm)). |
| `areatype_code` | VARCHAR | Always. | `N`, `S` or `M`, joins `oews.areatype`. |
| `area_name` | VARCHAR | Always. | Title, e.g. `Anniston-Oxford, AL`; metro titles end in `, ` + hyphen-joined state postal codes (the true state set of a multi-state metro). Nonmetro names contain `nonmetropolitan area` (`3900002` ends in `(noncontiguous)`). |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.areatype` (3 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `areatype_code` | VARCHAR | Always. Key. | `M`, `N`, `S`. |
| `areatype_name` | VARCHAR | Always. | `Metropolitan or nonmetropolitan area`, `National`, `State`. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.datatype` (17 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `datatype_code` | VARCHAR | Always. Key. | `01`-`17`, two digits with leading zero. |
| `datatype_name` | VARCHAR | Always. | BLS label, e.g. `Employment percent relative standard error`, `Hourly median wage`, `Location Quotient`. RSE = standard error / estimate (model error only); LQ = area share of the occupation over the US share; per-1,000 = occupation jobs per 1,000 area jobs ([about the data](https://www.bls.gov/oes/current/oes_abo.htm), [methods](https://www.bls.gov/oes/methods_25.pdf)). |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.footnote` (6 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `footnote_code` | VARCHAR | Always. Key. | `1`, `2`, `3` (series-level) and `4`, `5`, `8` (observation-level); joins both `footnote_codes` columns. |
| `footnote_text` | VARCHAR | Always. | Verbatim BLS text ([oe.footnote](https://download.bls.gov/pub/time.series/oe/oe.footnote)). Code `5` embeds the current top-code threshold (`$115.00 per hour or $239,200 per year`); published unflagged wages can exceed it from May 2025, so it is not a cap. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.industry` (444 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `industry_code` | VARCHAR | Always. Key. | 6-char OEWS industry code (2022 NAICS based). `000000` all industries, `000001` private, `999001` government, `999101`/`999201`/`999301` federal/state/local, sector ranges `11--12`..`99-100`, NAICS 3- to 6-digit codes padded with zeros, ownership splits of e.g. `611`/`622` whose last digit is `2` state, `3` local, `5` private. |
| `industry_name` | VARCHAR | Always. | Title, e.g. `Cross-industry, Private Ownership only`, `Logging`. |
| `display_level` | TINYINT | Always. | Hierarchy depth: `0` cross-industry (1), `1` ownership (2), `2` sectors and government by ownership (23), `3` 3-digit (85), `4` 4-digit (247), `5` 5/6-digit (86). Levels overlap; do not sum across them. |
| `selectable` | BOOLEAN | Always; every row `true` in 2025A01. | BLS flag for whether the code is selectable in its query tools. No analytical use. |
| `sort_sequence` | SMALLINT | Always. | BLS display order (0-based); gives the tree order parent-before-child. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.occupation` (1,104 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `occupation_code` | VARCHAR | Always. Key. | Hyphenless 6-digit SOC 2018 or OEWS aggregate code; `000000` all occupations, `XX0000` major groups ([SOC 2018](https://www.bls.gov/soc/2018/home.htm)). |
| `occupation_name` | VARCHAR | Always. | Title, e.g. `Management Occupations`, `Top Executives`. |
| `occupation_description` | VARCHAR | Empty string `''` (not null) on 274 aggregate rows; populated on detailed occupations. | SOC definition text; may contain commas and curly quotes (the only RFC-4180 quoted file). Useful for search and labelling. |
| `display_level` | TINYINT | Always. | `0` total and 22 major groups (23), `1` minor groups (88), `2` broad groups with several detailed occupations (163), `3` detailed (830). BLS display levels, not the xlsx `O_GROUP`; detailed rows do not sum to their group because unreleased occupations are in the totals. |
| `selectable` | BOOLEAN | Always; every row `true` in 2025A01. | BLS query-tool flag. No analytical use. |
| `sort_sequence` | SMALLINT | Always. | BLS display order (0-based), parent before child. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.sector` (21 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `sector_code` | VARCHAR | Always. Key. | Range-style code: `00--01` cross-industry, `11--12` .. `81--82` NAICS sectors, `31--34` manufacturing, `44--46` retail, `48--50` transportation, `99-100` government. |
| `sector_name` | VARCHAR | Always. | Title, e.g. `Sector 99 - Federal, State, and Local Government, excl. State & Local Schools & Hospitals & USPS` (OEWS places public schools and hospitals in their NAICS sectors). |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.release` (1 row)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `release_date` | VARCHAR | Always; one row. | Release identifier `YYYYA01`, e.g. `2025A01`; not a calendar date. Identifies the vintage held in the raw tables. |
| `description` | VARCHAR | Always. | Reference period label, e.g. `May 2025`. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period). |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC). |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |

## `oews.seasonal` (2 rows)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `seasonal_code` | VARCHAR | Always. Key. | `S` seasonally adjusted, `U` not seasonally adjusted. Only `U` is used by OEWS series. |
| `seasonal_text` | VARCHAR | Always. | `Seasonally Adjusted`, `Not Seasonally Adjusted`. |
| `dd_effective_date` | DATE | Always (NOT NULL). | Lineage: the UTC date of `dd_as_at_date` (the file has no period): `2018-10-12`. |
| `dd_as_at_date` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: source `Last-Modified` (UTC); `2018-10-12 17:21:55+00` for this file, which BLS does not re-post each release. |
| `dd_sourced_at` | TIMESTAMPTZ | Always (NOT NULL). | Lineage: start of the run that downloaded the file (UTC). |
