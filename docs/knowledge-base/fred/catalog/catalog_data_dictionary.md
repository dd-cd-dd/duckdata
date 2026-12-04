# FRED catalog raw tables: data dictionary

## Tables (run `20261204T135435Z`; types from [V15](../../../../incubator/V15__raw_fred_catalog.sql); rows, endpoints and joins in the [README](README.md#what-the-catalog-is))

| Table | Key | Columns, in order (then the three lineage columns) |
|---|---|---|
| `duckdata.raw.fred.catalog.releases` | `id` | `id`, `realtime_start`, `realtime_end`, `name`, `press_release`, `link`, `notes` |
| `duckdata.raw.fred.catalog.sources` | `id` | `id`, `realtime_start`, `realtime_end`, `name`, `link`, `notes` |
| `duckdata.raw.fred.catalog.source_releases` | (`source_id`, `id`) | `source_id`, then the seven `releases` columns, identical to `releases` on every row |
| `duckdata.raw.fred.catalog.release_series` | `id`: each series is on exactly one release | `release_id`, `id`, `realtime_start`, `realtime_end`, `title`, `observation_start`, `observation_end`, `frequency`, `frequency_short`, `units`, `units_short`, `seasonal_adjustment`, `seasonal_adjustment_short`, `last_updated`, `popularity`, `group_popularity`, `notes` |
| `duckdata.raw.fred.catalog.category_children` | `id`: every category but the root 0, which has no row | `category_id`, `id`, `name`, `parent_id`, `notes` |
| `duckdata.raw.fred.catalog.category_series` | (`category_id`, `id`) | `category_id`, then the sixteen `release_series` columns from `id` on, with the same values except `last_updated` and `observation_end` of 9 series |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always populated. | UTC date of `dd_as_at_date`, as the catalog states no period. Trap: not the run date: 2026-12-03 on all 127 `sources` rows and 784 of 5,201 `category_children` rows (responses FRED generated the day before), 2026-12-04 on every other row. |
| `dd_as_at_date` | TIMESTAMP WITH TIME ZONE | Always populated; one value per response (page), not per table. | `Last-Modified` of the response that carried the row: when FRED generated it. A listing over 1,000 series can carry several values; the rows of one `category_children` parent share one. Trap: later than `dd_sourced_at` on every `release_series` and `category_series` row and on 1,993 of 5,201 `category_children` rows. |
| `dd_sourced_at` | TIMESTAMP WITH TIME ZONE | Always populated; one value in all six tables. | Start of the `dd-scrape fred catalog fetch` run in whole UTC seconds, the cache directory stamp: 2026-12-04 13:54:35. Trap: a `--resume` keeps the original run's value ([catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py), `catalog_fetch`), so it is not when a row was downloaded. |

## Request-id columns (first column of the four child tables: the id the request asked for, not a FRED field)

| Field | Type | Table | Presence | Semantics |
|---|---|---|---|---|
| `source_id` | BIGINT | `source_releases` | Always populated. | The source whose releases the row lists; joins `sources.id`. Trap: a release can have up to 4 sources, so `release_series` joined through `source_releases` gives 949,545 rows for 853,468 series, and the catalog does not say which co-source made a series. |
| `release_id` | BIGINT | `release_series` | Always populated. | The series' only release; joins `releases.id`. 1 to 81,007 series per release (346 Small Area Income and Poverty Estimates), median 56. |
| `category_id` | BIGINT | `category_children` | Always populated. | The parent category asked for, 0 for the root. Equal to `parent_id` on every row, so redundant. |
| `category_id` | BIGINT | `category_series` | Always populated; never 0. | A category the series is filed under; joins `category_children.id`. Only direct membership: a parent does not list its subcategories' series ([requests.md](../../../sourcing/fred/requests.md#discovery-routes)), so a topic needs the recursive subtree. A series is in up to 8 categories: count series with `count(distinct id)`, not `count(*)`. |

## `realtime_start`, `realtime_end` (every table but `category_children`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `realtime_start` | VARCHAR | Always populated; `YYYY-MM-DD`; one date per table. | Start of FRED's [real-time period](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html), today by default as the crawl sends none: 2026-12-04, but 2026-12-03 in `sources` ([cache artefact](../../../sourcing/fred/requests.md#consistency-over-a-long-crawl)). No per-row information. Trap: not when a series starts; that is `observation_start`. |
| `realtime_end` | VARCHAR | Always populated; `YYYY-MM-DD`. | End of the real-time period (inclusive); equal to `realtime_start` on every row. |

## Release fields: `releases` and `source_releases` (figures from `releases`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique in `releases`. | Release id, with gaps, so not a count. Web page `https://fred.stlouisfed.org/release?rid=<id>`. Joins `release_series.release_id` and `source_releases.id`. |
| `name` | VARCHAR | Always populated. | Release name; unique, also case-insensitively. |
| `press_release` | BOOLEAN | Always populated. | True for 180 of 337. Meaning unverified: the [releases](https://fred.stlouisfed.org/docs/api/fred/releases.html) page uses it only as an `order_by` value and in examples. |
| `link` | VARCHAR | Null where FRED omits this [optional](https://fred.stlouisfed.org/docs/api/fred/releases.html) key: 43 of 337. Never empty. | The release's website (release 50, Employment Situation: `http://www.bls.gov/ces/`, its "Release Website" on [FRED](https://fred.stlouisfed.org/release?rid=50)). |
| `notes` | VARCHAR | Null where FRED omits this optional key: 205 of 337. Never empty. | Free-text description of the release. |

## Source fields: `sources`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique. | Source id, with gaps. Web page `https://fred.stlouisfed.org/source?soid=<id>`. Joins `source_releases.source_id`. A series has no source field: reach its sources through `release_id` and `source_releases`. |
| `name` | VARCHAR | Always populated. | Publisher name, unique. Some are people written "Last, First" (release 472: Anbil, Sriya; Carlson, Mark; ...). |
| `link` | VARCHAR | Null where FRED omits this [optional](https://fred.stlouisfed.org/docs/api/fred/sources.html) key: 17 of 127. Never empty. | The source's website. |
| `notes` | VARCHAR | Null where FRED omits this optional key: 117 of 127. Never empty. | Free text. |

## Series fields: `release_series` and `category_series` (figures from `release_series`; FRED's API pages define none of these fields, which appear only in example responses and as `order_by` or filter values: [release/series](https://fred.stlouisfed.org/docs/api/fred/release_series.html))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | VARCHAR | Always populated; unique in `release_series`. | Series id, 2 to 25 uppercase letters and digits, sometimes starting with a digit. The key for the values ([`series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)`?series_id=<id>`, not crawled). Web page `https://fred.stlouisfed.org/series/<id>`. Both tables hold the same set. |
| `title` | VARCHAR | Always populated; never empty. | Human-readable name. Geography is only text in it, with no code column ("Bachelor's Degree or Higher (5-year estimate) in Cook County, IL"). Not unique: adjusted and unadjusted variants share a title (UNRATE and UNRATENSA); tell them apart by `id`, `units`, `frequency` and `seasonal_adjustment`. The only discontinuation flag is the text `(DISCONTINUED)`, not always at the end: match `like '%(DISCONTINUED)%'`, and see the [README](README.md#quirks-of-the-scraped-data) for why neither its presence nor its absence settles whether a series is live. 57 titles have leading or trailing spaces, 37 a double space. |
| `observation_start` | VARCHAR | Always populated; `YYYY-MM-DD`. | Date of the first observation; compares correctly as text. FRED dates a period by its first day: annual 2004 is 2004-01-01, Q2 2005 is 2005-04-01; weekly and daily dates are native ([Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format)). Earliest 1086-01-01 (POPENA, "Population in England"). |
| `observation_end` | VARCHAR | Always populated; `YYYY-MM-DD`. One day later in `category_series` for the 9 series of `last_updated`. | Date of the last observation, same convention. Trap: 565 series end after the run date, up to 2036-10-01 (GDPPOT, NGDPPOT, NROU). |
| `frequency` | VARCHAR | Always populated; never empty. | Periodicity with a qualifier ("Weekly, Ending Friday", "Annual, Fiscal Year"), 46 values [below](#frequency-and-frequency_short); meanings inferred from the text. |
| `frequency_short` | VARCHAR | Always populated. | Code that drops the qualifier ([below](#frequency-and-frequency_short)); group by this. Traps: "10 Year" is coded both `10 Year` and `10Y` (all 20 on release 491); `SA` is Semiannual here but Seasonally Adjusted in `seasonal_adjustment_short`; the lowercase `frequency` codes of [series/observations](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) (`d`, `w`, `bw`, `wef`, ...) are another list. |
| `units` | VARCHAR | Always populated; never empty. | Unit of the values, free text, 1,076 distinct; index series name their base ("Index 1982-1984=100"). Group by this, not `units_short`. |
| `units_short` | VARCHAR | Always populated. | Display abbreviation. Not a function of `units` or the reverse: 97 `units` have several short forms (case drift and typos: `Index 1935-1939=100`, `Index 1935-1939 =100`, `Index 1935-1939-100`) and 20 short forms cover several `units`. |
| `seasonal_adjustment` | VARCHAR | Always populated; never empty. | Not Seasonally Adjusted (88.8%), Seasonally Adjusted, Seasonally Adjusted Annual Rate, Smoothed Seasonally Adjusted, Not Seasonally Adjusted Annual Rate. Filter on this, not the short code. |
| `seasonal_adjustment_short` | VARCHAR | Always populated. | `NSA`, `SA`, `SAAR`, `SSA`, `NSAAR`. Trap: 20 "Seasonally Adjusted Annual Rate" series are coded `SA` (Z.1 series such as BCNSDODNS), so `SAAR` undercounts and `SA` overcounts. |
| `last_updated` | VARCHAR | Always populated. Later in `category_series` for 9 series updated between the sweeps (listed in the [README](README.md#quirks-of-the-scraped-data)). | When FRED last updated the series (inferred from the name and UNRATE's web page). Only the latest update, and not a liveness flag: 5,895 series tagged `(DISCONTINUED)` were updated in the year before the run. Format `YYYY-MM-DD HH:MM:SS-06` or `-05`: US Central time with daylight saving, inferred (the offset equals America/Chicago's on every row; UNRATE's page shows "7:50 AM CST" for `2026-12-04 07:50:37-06`). Baseline: 29.3% of series were updated in the 30 days before the run, 76.3% in the 365. Cast with `last_updated::timestamptz` before comparing with another timestamp (`dd_sourced_at`, `now()`); text order agrees with time order on every row, and can only break in the hour repeated when Central time falls back. |
| `popularity` | BIGINT | Always populated. | 0 to 100; FRED's category web pages sort by "Popularity" by default ([category 32447](https://fred.stlouisfed.org/categories/32447)). That it measures user interest is unverified. 1 for 87.7% of series, above 50 for 561; BAMLH0A0HYM2 100, DGS10 97, UNRATE 93. Use it to pick among variants of a concept. |
| `group_popularity` | BIGINT | Always populated. | 0 to 100. Inferred: the popularity of the group of series sharing a title (FRED's series page lists them as "Other formats", e.g. UNRATENSA on [UNRATE](https://fred.stlouisfed.org/series/UNRATE)). Constant within a title, never below `popularity`, the group's max `popularity` for 92,273 of the 109,441 shared titles (UNRATE 93/93, UNRATENSA 54/93); above every member's `popularity` for the other 17,168 and for 220 series alone under their title (TGDEF 13/14), so FRED's group is not exactly the same-title set. Use it to rank concepts rather than variants. |
| `notes` | VARCHAR | Null where FRED omits this optional key: 71,464 of 853,468; `category_series` 77,972 of 1,052,631. Never empty. | Free text, often source boilerplate shared across a release (158,524 distinct texts over 782,004 rows); 4 are the literal `#N/A`. |

## Category fields: `category_children`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Always populated; unique, so each category has one parent. | Category id, with gaps. The root 0 has no row and no name. Web page `https://fred.stlouisfed.org/categories/<id>`. Joins `category_series.category_id` and `category_children.parent_id`. |
| `name` | VARCHAR | Always populated. | Category name. Not unique ("MSAs", "Counties", "Metropolitan Divisions" repeat) but unique within a parent: identify a category by `id` or its path from the root. 4 have a trailing space (33137 "Peabody, MA "). |
| `parent_id` | BIGINT | Always populated. | The parent category, 0 for the root ([category/children](https://fred.stlouisfed.org/docs/api/fred/category_children.html)). The root's 8 children: 1 Production & Business Activity; 10 Population, Employment, & Labor Markets; 3008 U.S. Regional Data; 32263 International Data; 32455 Prices; 32991 Money, Banking, & Finance; 32992 National Accounts; 33060 Academic Data. A recursive walk from 0 reaches all 5,201, at most 9 deep. 4,816 categories have no children; 282 hold no series directly. |
| `notes` | VARCHAR | Null where FRED omits this optional key: 5,042 of 5,201. Never empty. | Free text, 70 distinct. |

## `frequency` and `frequency_short`

| `frequency_short` | Series in `release_series` | `frequency` (series) |
|---|---:|---|
| `A` | 500,040 | Annual 477,142; Annual, End of Period 22,604; Annual, End of Year 219; Annual, As of November 18; Annual, As of March 17; Annual, As of January 16; Annual, Fiscal Year 8; Annual, As of December 7; Annual, As of May 5; Annual, As of July 1 2; Annual, As of February 1; Annual, As of January 1 1 |
| `M` | 224,099 | Monthly 222,824; Monthly, End of Period 982; Monthly, End of Month 264; Monthly, Middle of Month 14; Monthly, Saturday Nearest Month's End 10; Monthly, Beginning of Month 3; Monthly, Middle and End of the Month 1; Monthly, As of 15th of the Month 1 |
| `Q` | 111,187 | Quarterly 85,475; Quarterly, End of Period 21,848; Quarterly, 2nd Month's 1st Full Week 2,424; Quarterly, End of Quarter 1,435; Quarterly, Sum 4; Quarterly, Beginning of Period 1 |
| `D` | 11,478 | Daily 10,268; Daily, 7-Day 1,083; Daily, Close 127 |
| `W` | 3,631 | Weekly, Ending Wednesday 1,106; Weekly, As of Wednesday 1,043; Weekly, Ending Saturday 829; Weekly 311; Weekly, Ending Friday 127; Weekly, Ending Monday 101; Weekly, Ending Thursday 61; Weekly, As of Monday 40; Weekly, As of Thursday 13 |
| `SA` | 2,113 | Semiannual 1,818; Semiannual, End of Period 295 |
| `5Y` | 822 | 5 Year 822 |
| `NA` | 62 | Not Applicable 62 |
| `10 Year` | 19 | 10 Year 19 |
| `10Y` | 1 | 10 Year 1 |
| `BW` | 16 | Biweekly, Ending Wednesday 14; Biweekly, Ending Monday 1; Biweekly, Beg. of Period 1 |
