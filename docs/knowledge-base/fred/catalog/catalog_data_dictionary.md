# FRED catalog raw tables: data dictionary

## Tables (run `20261204T135435Z`; columns and types from [V15__raw_fred_catalog.sql](../../../../incubator/V15__raw_fred_catalog.sql))

| Table | FRED endpoint | Rows | Key | Columns, in order (each table then ends with the three lineage columns) |
|---|---|---:|---|---|
| `duckdata.raw.fred.catalog.releases` | [`releases`](https://fred.stlouisfed.org/docs/api/fred/releases.html) | 337 | `id` | `id`, `realtime_start`, `realtime_end`, `name`, `press_release`, `link`, `notes` |
| `duckdata.raw.fred.catalog.sources` | [`sources`](https://fred.stlouisfed.org/docs/api/fred/sources.html) | 127 | `id` | `id`, `realtime_start`, `realtime_end`, `name`, `link`, `notes` |
| `duckdata.raw.fred.catalog.source_releases` | [`source/releases?source_id=`](https://fred.stlouisfed.org/docs/api/fred/source_releases.html) | 383 | (`source_id`, `id`): 127 sources, 337 releases | `source_id`, then the seven `releases` columns, identical to `releases` (0 of 383 rows differ in any of them) |
| `duckdata.raw.fred.catalog.release_series` | [`release/series?release_id=`](https://fred.stlouisfed.org/docs/api/fred/release_series.html) | 853,468 | `id` alone: each series is on exactly one release (337 releases) | `release_id`, `id`, `realtime_start`, `realtime_end`, `title`, `observation_start`, `observation_end`, `frequency`, `frequency_short`, `units`, `units_short`, `seasonal_adjustment`, `seasonal_adjustment_short`, `last_updated`, `popularity`, `group_popularity`, `notes` |
| `duckdata.raw.fred.catalog.category_children` | [`category/children?category_id=`](https://fred.stlouisfed.org/docs/api/fred/category_children.html) | 5,201 | `id`: every category but the root 0, which has no row | `category_id`, `id`, `name`, `parent_id`, `notes` |
| `duckdata.raw.fred.catalog.category_series` | [`category/series?category_id=`](https://fred.stlouisfed.org/docs/api/fred/category_series.html) | 1,052,631 | (`category_id`, `id`): the same 853,468 series as `release_series`, in 4,919 categories | `category_id`, then the sixteen `release_series` columns from `id` on, each series once per category with the values of `release_series` except `last_updated` and `observation_end` of 9 series (see those rows) |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always populated. | The catalog states no period, so it is the UTC date of `dd_as_at_date` (0 mismatches in all six tables). Not the run date: `sources` is 2026-12-03 on all 127 rows; `category_children` is 2026-12-03 on 784 rows and 2026-12-04 on 4,417; the other four tables are 2026-12-04 throughout. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; varies by response (one held file) within a table, not one per table as in the model. | The `Last-Modified` of the response (one page of one listing) that carried the row: when FRED generated it. Distinct values and range (UTC): `releases` 1 (2026-12-04 12:32:02), `sources` 1 (2026-12-03 23:09:34), `source_releases` 7 (12:32:03 to 12:33:02), `release_series` 318 (13:55:37 to 14:05:49), `category_children` 275 (2026-12-03 23:09:47 to 2026-12-04 15:36:59), `category_series` 3,840 (13:55:36 to 15:37:10). Cached lists predate the run; series pages are generated on request. Trap: later than `dd_sourced_at` on 853,468 of 853,468 `release_series` rows, 1,052,631 of 1,052,631 `category_series` rows and 1,993 of 5,201 `category_children` rows. It also varies within one listing: 73 of the 79 releases and 143 of the 145 categories with more than 1,000 series carry more than one value (one per page); rows of one `category_children` parent share one value. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; one value in all six tables. | Start of the `dd-scrape fred catalog fetch` run in whole UTC seconds, equal to its cache directory stamp: 2026-12-04 13:54:35. A `--resume` keeps the original run's value ([catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py), `catalog_fetch`), so rows fetched by the later process carry the original run's start, not the start of the process that downloaded them. A new run (not `--resume`) refetches everything and replaces all six tables. |

## Request-id columns (first column of the four child tables: the id the request asked for, not a FRED field)

| Field | Type | Table | Presence | Semantics |
|---|---|---|---|---|
| `source_id` | BIGINT | `source_releases` | Always populated. | The source whose releases the row lists. Joins `sources.id` (0 orphans; 0 sources without a release). Releases per source: 1 for 85 of 127 sources, at most 49 (19 U.S. Census Bureau). Trap: a release can have several sources (1 for 304 releases, 2 for 21, 3 for 11, 4 for 1), so `release_series` joined through `source_releases` gives 949,545 rows for 853,468 series. The catalog does not say which co-source made a series. |
| `release_id` | BIGINT | `release_series` | Always populated. | The series' release, its only one. Joins `releases.id` (0 orphans; 0 releases without series). Series per release: min 1 (29 releases), median 56, max 81,007 (346 Small Area Income and Poverty Estimates). |
| `category_id` | BIGINT | `category_children` | Always populated. | The parent category asked for; 0 is the root. Equal to `parent_id` on 5,201 of 5,201 rows, so redundant. 386 distinct values (0 plus 385 categories with children). |
| `category_id` | BIGINT | `category_series` | Always populated; never 0. | A category the series is filed under. Joins `category_children.id` (0 orphans). 4,919 distinct. Only direct membership: a parent category does not list its subcategories' series (V15 comment; [requests.md](../../../sourcing/fred/requests.md#discovery-routes)), so a topic needs the recursive subtree. Categories per series: 1 for 660,493 series, 2 for 188,528, 3 for 3,136, 4 for 1,124, 5 for 106, 8 for 81: count series with `count(distinct id)`, not `count(*)`. Series per category: min 1, median 88, max 53,187 (category 97). |

## `realtime_start`, `realtime_end` (`releases`, `sources`, `source_releases`, `release_series`, `category_series`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `realtime_start` | VARCHAR | Always populated; `YYYY-MM-DD`. | Start of FRED's real-time period, which "marks when facts were true or when information was known until it changed" and defaults to today ([Real-Time Periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)). The crawl sends no `realtime_*` parameter, so it is one date per table: 2026-12-04 in `releases`, `source_releases`, `release_series` and `category_series`; 2026-12-03 in `sources`, a cache artefact ([requests.md](../../../sourcing/fred/requests.md#consistency-over-a-long-crawl)). Trap: not when a series starts; that is `observation_start`. Carries no per-row information. |
| `realtime_end` | VARCHAR | Always populated; `YYYY-MM-DD`. | End of the real-time period (inclusive, same page). Equal to `realtime_start` on every row of every table (0 of 1,052,631 `category_series` rows differ). |

## Release fields: `duckdata.raw.fred.catalog.releases` and `duckdata.raw.fred.catalog.source_releases` (figures from `releases`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique in `releases` (337). | Release id, 1 to 1132 with gaps, so not a count. Web page `https://fred.stlouisfed.org/release?rid=<id>` (fetched for 50, Employment Situation). Joins `release_series.release_id` and `source_releases.id`. A release is a collection of series "made available (released) on a regular schedule under a given name" ([Browse release](https://fred.stlouisfed.org/help/data/finding-data/browse-release)). |
| `name` | VARCHAR | Always populated. | Release name, 6 to 129 characters, 0 untrimmed. Unique: 337 distinct, also case-insensitively. |
| `press_release` | BOOLEAN | Always populated. | True for 180 of 337 (53.4%). Undocumented: the [releases](https://fred.stlouisfed.org/docs/api/fred/releases.html) page uses it only as an `order_by` value and in examples. Meaning unverified. |
| `link` | VARCHAR | Null where FRED omits the key: 43 of 337 (12.8%); `source_releases` 50 of 383. Never empty. | The release's website: release 50's page shows "Release Website" `http://www.bls.gov/ces/`, its `link`. 115 `http://`, 179 `https://`. FRED: "The release tag's link and notes attributes are optional" ([releases](https://fred.stlouisfed.org/docs/api/fred/releases.html)). |
| `notes` | VARCHAR | Null where FRED omits the key: 205 of 337 (60.8%); `source_releases` 235 of 383. Never empty. | Free-text description of the release, 63 to 3,741 characters. |

## Source fields: `duckdata.raw.fred.catalog.sources`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique (127). | Source id, 1 to 499 with gaps. Web page `https://fred.stlouisfed.org/source?soid=<id>` (fetched for 22, U.S. Bureau of Labor Statistics). Joins `source_releases.source_id`. A series has no source field: reach its sources through `release_id` and `source_releases`. |
| `name` | VARCHAR | Always populated. | Publisher name, 4 to 63 characters, 0 untrimmed, 127 distinct. Some sources are people written "Last, First": release 472's four sources are Anbil, Sriya; Carlson, Mark; Hanes, Christopher; Wheelock, David C. |
| `link` | VARCHAR | Null where FRED omits the key: 17 of 127 (13.4%). Never empty. | The source's website: 54 `http://`, 56 `https://`. FRED: "link and notes attributes are optional" ([sources](https://fred.stlouisfed.org/docs/api/fred/sources.html)). |
| `notes` | VARCHAR | Null where FRED omits the key: 117 of 127 (92.1%). Never empty. | Free text, 13 to 856 characters. |

## Series fields: `duckdata.raw.fred.catalog.release_series` and `duckdata.raw.fred.catalog.category_series` (figures from `release_series`; FRED's API pages define none of these fields: they appear only in example responses and, for some, as `order_by` or filter values, [release/series](https://fred.stlouisfed.org/docs/api/fred/release_series.html))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | VARCHAR | Always populated; unique in `release_series` (853,468). | Series id, 2 to 25 characters, uppercase letters and digits only (0 exceptions), 3,785 start with a digit. The key for the values: [`series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)`?series_id=<id>`, not crawled. Web page `https://fred.stlouisfed.org/series/<id>` (fetched for UNRATE). `release_series.id` = `category_series.id`: the two tables hold the same set (0 missing either way). |
| `title` | VARCHAR | Always populated; never empty. | Human-readable name, 2 to 482 characters, median 81. Geography is written into it as text, with no code column (e.g. "Bachelor's Degree or Higher (5-year estimate) in Cook County, IL", HC01ESTVC1717031). Not unique: 661,978 distinct over 853,468 series, up to 20 series per title. Seasonally adjusted and unadjusted variants share a title (CPIAUCSL and CPIAUCNS; UNRATE and UNRATENSA): tell them apart by `id`, `units`, `frequency` and `seasonal_adjustment`. The only discontinuation flag is the text `(DISCONTINUED)` (undocumented by the API): in 74,919 titles (8.8%), of which 74,598 end with it, 248 end with `(DISCONTINUED)"` (stray quote) and 73 carry it mid-title for a partner country ("Number of Identified Exporters to Sudan (DISCONTINUED) from Mississippi"). Match `like '%(DISCONTINUED)%'`. Untagged does not mean current: 50,436 untagged series end before 2020-01-01, many from closed historical datasets (Penn World Table 7.1: 5,890); whether FRED considers any of them discontinued is unverified. 23 tagged ones end in 2026 or later (NROUST). 57 titles have leading or trailing spaces, 37 a double space. |
| `observation_start` | VARCHAR | Always populated; `YYYY-MM-DD` on all rows. | Date of the first observation. FRED dates a period by its first day: annual 2004 is 2004-01-01, Q2 2005 is 2005-04-01, July 2005 is 2005-07-01; weekly and daily dates are native ([Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format)). Range 1086-01-01 (POPENA, "Population in England") to 2026-11-20. Compares correctly as text. |
| `observation_end` | VARCHAR | Always populated; `YYYY-MM-DD` on all rows. `category_series` differs from `release_series` for the 9 series of the `last_updated` row: one day later in `category_series`. | Date of the last observation, same convention. Range 1815-01-01 to 2036-10-01. 0 rows start after they end; 3,076 have a single date. Trap: 565 end after the run date (554 annual, 7 monthly, 4 quarterly): GDPPOT ("Real Potential Gross Domestic Product"), NGDPPOT and NROU reach 2036-10-01. |
| `frequency` | VARCHAR | Always populated; never empty. | Periodicity with a qualifier, 46 distinct values ("Monthly", "Weekly, Ending Friday", "Annual, Fiscal Year"; full list [below](#frequency-and-frequency_short)). Undocumented; meanings inferred from the text. Largest: Annual 477,142, Monthly 222,824, Quarterly 85,475, Annual, End of Period 22,604, Quarterly, End of Period 21,848, Daily 10,268. |
| `frequency_short` | VARCHAR | Always populated. | Code that drops the qualifier: `A` 500,040, `M` 224,099, `Q` 111,187, `D` 11,478, `W` 3,631, `SA` (Semiannual) 2,113, `5Y` 822, `NA` (Not Applicable) 62, `10 Year` 19, `BW` 16, `10Y` 1. Group by this. Traps: "10 Year" is coded both `10 Year` and `10Y` (RLMSHHORHOLCND; all 20 are release 491); `SA` here means Semiannual, but Seasonally Adjusted in `seasonal_adjustment_short`; the lowercase codes of the observations endpoint's `frequency` parameter (`d`, `w`, `bw`, `m`, `q`, `sa`, `a`, `wef`, ...; [series/observations](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)) are another list. |
| `units` | VARCHAR | Always populated; never empty. | Unit of the values, free text, 3 to 65 characters, 1,076 distinct. Undocumented. Top: Persons 154,151; Percent 145,122; Thousands of Persons 67,817; Millions of U.S. Dollars 45,103; Millions of Dollars 37,906. Index series name their base ("Index 1982-1984=100"). Group by this, not `units_short`. |
| `units_short` | VARCHAR | Always populated. | Abbreviated `units` for display, 1 to 59 characters, 1,154 distinct; 1,174 (`units`, `units_short`) pairs. Not a function of `units` or the reverse: 97 `units` have more than one short form (case drift and typos: "Index 1935-1939=100" is `Index 1935-1939=100` 43, `Index 1935-1939 =100` 1, `Index 1935-1939-100` 1) and 20 short forms cover more than one `units`. |
| `seasonal_adjustment` | VARCHAR | Always populated; never empty. | Seasonal adjustment, 5 values: Not Seasonally Adjusted 757,574 (88.8%), Seasonally Adjusted 74,542, Seasonally Adjusted Annual Rate 20,558, Smoothed Seasonally Adjusted 788, Not Seasonally Adjusted Annual Rate 6. Undocumented in the API. Filter on this, not the short code. |
| `seasonal_adjustment_short` | VARCHAR | Always populated. | Code: `NSA` 757,574, `SA` 74,562, `SAAR` 20,538, `SSA` 788, `NSAAR` 6. Trap: 20 "Seasonally Adjusted Annual Rate" series are coded `SA`, not `SAAR` (Z.1 series such as BCNSDODNS, BOGZ1LA104104005A), so `SAAR` undercounts and `SA` overcounts. |
| `last_updated` | VARCHAR | Always populated; 22 characters on all rows. `category_series` differs from `release_series` for 9 series updated between the sweeps (INFECTDISEMVTRACKD, OBFR, OBFR1, OBFR25, OBFR75, OBFR99, OBFRVOL, USEPUINDXD, WLEMUINDXD): later in `category_series`. | When FRED last updated the series (inferred from the name and UNRATE's web page; undocumented). Not a liveness flag: 5,895 series tagged `(DISCONTINUED)` were updated in the 365 days before the run. Only the latest update: no release calendar was crawled. Format `YYYY-MM-DD HH:MM:SS-06` or `-05` (526,530 and 326,938 rows): US Central time with daylight saving, inferred: the offset equals America/Chicago's at that instant on 853,468 of 853,468, and UNRATE's page shows "Updated: Dec 4, 2026 7:50 AM CST" for `2026-12-04 07:50:37-06`. The API does not name the zone. Cast with `last_updated::timestamptz` (0 failures) before comparing: text order is off where offsets differ. Range 1998-09-01 05:00 to 2026-12-04 14:02:28 UTC, median 2026-04-10. Relative to 2026-12-04 00:00 UTC: 249,885 (29.3%) updated in the last 30 days, 651,004 (76.3%) in the last 365, 96,462 more than 5 years ago. Never later than the row's `dd_as_at_date`. |
| `popularity` | BIGINT | Always populated. | 0 to 100. Undocumented: the API accepts it only as an `order_by` value, and FRED's category web pages sort by "Popularity" by default (fetched for category 32447). That it measures user interest is unverified. Skewed: 0 for 5,929, 1 for 748,786 (87.7%), 2 to 5 for 84,885, 6 to 20 for 10,755, 21 to 50 for 2,552, above 50 for 561. Only BAMLH0A0HYM2 scores 100; then DGS10 97, FEDFUNDS, MORTGAGE30US and T10Y2Y 95, CPIAUCSL 94, UNRATE 93. Use it to pick among variants of a concept. |
| `group_popularity` | BIGINT | Always populated. | 0 to 100. Undocumented; inferred: the popularity of the group of series sharing a title (FRED's web page lists the others as "Other formats", e.g. UNRATENSA on UNRATE's page). Each of the 109,441 titles carried by more than one series has one value; it equals the group's max `popularity` in 92,273 of them. Never below `popularity` (0 rows), equal on 760,093, above on 93,375. Examples: UNRATE 93/93, UNRATENSA 54/93; CPIAUCSL 94/95, CPIAUCNS 81/95, CUUS0000SA0 33/95. 0 on 3,239 rows, all with `popularity` 0. Use it to rank concepts rather than variants. |
| `notes` | VARCHAR | Null where FRED omits the key: 71,464 of 853,468 (8.4%); `category_series` 77,972 of 1,052,631 (7.4%). Never empty. | Free text about the series, often source boilerplate shared across a release: 158,524 distinct texts over 782,004 non-null rows. 4 to 7,408 characters, median 773; 4 are the literal `#N/A`. FRED: "The series tag's notes attribute is optional" ([release/series](https://fred.stlouisfed.org/docs/api/fred/release_series.html)). |

## Category fields: `duckdata.raw.fred.catalog.category_children`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique (5,201), so each category has one parent. | Category id, 1 to 34309 with gaps. The root 0 is never an item, so it has no row and no name. Web page `https://fred.stlouisfed.org/categories/<id>` (fetched for 32447: it lists UNRATE and UNRATENSA). Joins `category_series.category_id` and `category_children.parent_id`. |
| `name` | VARCHAR | Always populated. | Category name, 3 to 85 characters. Not unique: 4,665 distinct over 5,201 ("MSAs" 52, "Counties" 49, "CPI for MSAs and Consolidated MSAs" 30, "Metropolitan Divisions" 20); unique within a parent. Identify a category by `id` or by its path of names from the root. 4 names have a trailing space (e.g. 33137 "Peabody, MA "). |
| `parent_id` | BIGINT | Always populated. | The parent category; 0 is the root, the endpoint's default `category_id` ([category/children](https://fred.stlouisfed.org/docs/api/fred/category_children.html)). Equal to `category_id`. The root's 8 children: 1 Production & Business Activity; 10 Population, Employment, & Labor Markets; 3008 U.S. Regional Data; 32263 International Data; 32455 Prices; 32991 Money, Banking, & Finance; 32992 National Accounts; 33060 Academic Data. A recursive walk from 0 reaches all 5,201: categories per depth 1 to 9 are 8, 73, 632, 544, 3,906, 25, 11, 1, 1. Up to 254 children per parent. 4,816 categories have no children, 282 hold no series directly, 177 have both children and series. |
| `notes` | VARCHAR | Null where FRED omits the key: 5,042 of 5,201 (96.9%). Never empty. | Free text about the category, 27 to 1,981 characters, 70 distinct texts. FRED: "The category tag's notes attribute is optional" ([category/children](https://fred.stlouisfed.org/docs/api/fred/category_children.html)). |

## `frequency` and `frequency_short` (every pair in `duckdata.raw.fred.catalog.release_series`, by code)

| `frequency_short` | `frequency` | Series |
|---|---|---:|
| `A` | Annual | 477,142 |
| `A` | Annual, End of Period | 22,604 |
| `A` | Annual, End of Year | 219 |
| `A` | Annual, As of November | 18 |
| `A` | Annual, As of March | 17 |
| `A` | Annual, As of January | 16 |
| `A` | Annual, Fiscal Year | 8 |
| `A` | Annual, As of December | 7 |
| `A` | Annual, As of May | 5 |
| `A` | Annual, As of July 1 | 2 |
| `A` | Annual, As of February | 1 |
| `A` | Annual, As of January 1 | 1 |
| `M` | Monthly | 222,824 |
| `M` | Monthly, End of Period | 982 |
| `M` | Monthly, End of Month | 264 |
| `M` | Monthly, Middle of Month | 14 |
| `M` | Monthly, Saturday Nearest Month's End | 10 |
| `M` | Monthly, Beginning of Month | 3 |
| `M` | Monthly, Middle and End of the Month | 1 |
| `M` | Monthly, As of 15th of the Month | 1 |
| `Q` | Quarterly | 85,475 |
| `Q` | Quarterly, End of Period | 21,848 |
| `Q` | Quarterly, 2nd Month's 1st Full Week | 2,424 |
| `Q` | Quarterly, End of Quarter | 1,435 |
| `Q` | Quarterly, Sum | 4 |
| `Q` | Quarterly, Beginning of Period | 1 |
| `D` | Daily | 10,268 |
| `D` | Daily, 7-Day | 1,083 |
| `D` | Daily, Close | 127 |
| `W` | Weekly, Ending Wednesday | 1,106 |
| `W` | Weekly, As of Wednesday | 1,043 |
| `W` | Weekly, Ending Saturday | 829 |
| `W` | Weekly | 311 |
| `W` | Weekly, Ending Friday | 127 |
| `W` | Weekly, Ending Monday | 101 |
| `W` | Weekly, Ending Thursday | 61 |
| `W` | Weekly, As of Monday | 40 |
| `W` | Weekly, As of Thursday | 13 |
| `SA` | Semiannual | 1,818 |
| `SA` | Semiannual, End of Period | 295 |
| `5Y` | 5 Year | 822 |
| `NA` | Not Applicable | 62 |
| `10 Year` | 10 Year | 19 |
| `10Y` | 10 Year | 1 |
| `BW` | Biweekly, Ending Wednesday | 14 |
| `BW` | Biweekly, Ending Monday | 1 |
| `BW` | Biweekly, Beg. of Period | 1 |
