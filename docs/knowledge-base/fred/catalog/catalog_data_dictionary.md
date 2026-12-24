# FRED catalog raw tables: data dictionary

## Tables (figures of the crawl of 2026-12-04; types from [V15](../../../../incubator/V15__raw_fred_catalog.sql): every column NOT NULL but `link` and `notes`, null where FRED omits the key, never empty; rows, keys, joins and traps in the [README](README.md))

| Table | Columns, in order (then the three lineage columns) |
|---|---|
| `duckdata.raw.fred.catalog.releases` | `id`, `realtime_start`, `realtime_end`, `name`, `press_release`, `link`, `notes` |
| `duckdata.raw.fred.catalog.sources` | `id`, `realtime_start`, `realtime_end`, `name`, `link`, `notes` |
| `duckdata.raw.fred.catalog.source_releases` | `source_id`, then the seven `releases` columns, identical to `releases` on every row |
| `duckdata.raw.fred.catalog.release_series` | `release_id`, `id`, `realtime_start`, `realtime_end`, `title`, `observation_start`, `observation_end`, `frequency`, `frequency_short`, `units`, `units_short`, `seasonal_adjustment`, `seasonal_adjustment_short`, `last_updated`, `popularity`, `group_popularity`, `notes` |
| `duckdata.raw.fred.catalog.category_children` | `category_id`, `id`, `name`, `parent_id`, `notes` |
| `duckdata.raw.fred.catalog.category_series` | `category_id`, then the sixteen `release_series` columns from `id` on ([not an atomic snapshot](README.md#traps)) |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always | UTC date of `dd_as_at_date`, as the catalog states no period. Trap: not the run date: 2026-12-03 on all `sources` rows and 784 of 5,201 `category_children` rows. |
| `dd_as_at_date` | TIMESTAMPTZ | One value per response (page) | `Last-Modified` of the response that carried the row: when FRED generated it, hours before the run for a cached list. Trap: later than `dd_sourced_at` on every `release_series` and `category_series` row and on 1,993 `category_children` rows. |
| `dd_sourced_at` | TIMESTAMPTZ | One value per crawl, the same in all six tables | Crawl start in whole UTC seconds, the cache directory stamp: 2026-12-04 13:54:35. Raw keeps every crawl: the greatest value in a table marks its current rows ([landings](../../../dev/ARCHITECTURE.md#landings)). Trap: a [`--resume`](README.md#running-the-crawl) keeps it, so it is not when a row was downloaded. |

## Request-id columns (first column of the four child tables: the id asked for, not a FRED field)

| Field | Type | Table | Semantics |
|---|---|---|---|
| `source_id` | BIGINT | `source_releases` | The source whose releases the row lists; joins `sources.id`. A series has no source field: reach its sources through `release_id` and this table. |
| `release_id` | BIGINT | `release_series` | The series' only release; joins `releases.id`. |
| `category_id` | BIGINT | `category_children` | The parent asked for, 0 for the root; equal to `parent_id` on every row. |
| `category_id` | BIGINT | `category_series` | A category the series is filed under directly, never 0; joins `category_children.id`. |

## `realtime_start`, `realtime_end` (every table but `category_children`)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `realtime_start` | VARCHAR | `YYYY-MM-DD`; one date per table | Start of FRED's [real-time period](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html), today by default: 2026-12-04, but 2026-12-03 in `sources`. Trap: not when a series starts; that is `observation_start`. |
| `realtime_end` | VARCHAR | `YYYY-MM-DD` | Equal to `realtime_start` on every row. |

## Release fields: `releases` and `source_releases`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Unique in `releases` | Release id; web page `https://fred.stlouisfed.org/release?rid=<id>`. |
| `name` | VARCHAR | Unique | Release name. |
| `press_release` | BOOLEAN | Always | Meaning unverified: the [releases](https://fred.stlouisfed.org/docs/api/fred/releases.html) page uses it only as an `order_by` value and in examples. |
| `link` | VARCHAR | Null on 43 of 337 | The release's website. |
| `notes` | VARCHAR | Null on 205 of 337 | Free-text description. |

## Source fields: `sources`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Unique | Source id; web page `https://fred.stlouisfed.org/source?soid=<id>`. |
| `name` | VARCHAR | Unique | Publisher; some are people written "Last, First". |
| `link` | VARCHAR | Null on 17 of 127 | The source's website. |
| `notes` | VARCHAR | Null on 117 of 127 | Free text. |

## Series fields: `release_series` and `category_series` (FRED's API pages show these only in examples and as `order_by` or filter values: [release/series](https://fred.stlouisfed.org/docs/api/fred/release_series.html))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | VARCHAR | Unique in `release_series` | Series id, uppercase letters and digits (`UNRATE`): the key for the values ([`series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)`?series_id=<id>`); web page `https://fred.stlouisfed.org/series/<id>`. |
| `title` | VARCHAR | Never empty | Name; geography is only text in it. Not unique: adjusted and unadjusted variants share a title (UNRATE and UNRATENSA), so tell them apart by `id`, `units`, `frequency` and `seasonal_adjustment`. Holds the only, [unreliable](README.md#traps), discontinuation flag `(DISCONTINUED)`. 57 have leading or trailing spaces. |
| `observation_start` | VARCHAR | `YYYY-MM-DD` | First observation. FRED dates a period by its first day (Q2 2005 is 2005-04-01); weekly and daily dates are native ([Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format)). |
| `observation_end` | VARCHAR | `YYYY-MM-DD` | Last observation, same convention; can be after the run date. |
| `frequency` | VARCHAR | Never empty | Periodicity with a qualifier ("Weekly, Ending Friday"), 46 values [below](#frequency-and-frequency_short); meanings inferred from the text. Filter on this. |
| `frequency_short` | VARCHAR | Always | Code without the qualifier. Traps: "10 Year" is coded both `10 Year` and `10Y`; `SA` is Semiannual here but Seasonally Adjusted in `seasonal_adjustment_short`. |
| `units` | VARCHAR | Never empty | Unit of the values, free text; index series name their base ("Index 1982-1984=100"). Group by this. |
| `units_short` | VARCHAR | Always | Display abbreviation, not a function of `units` or the reverse (case drift and typos). |
| `seasonal_adjustment` | VARCHAR | Never empty | Not Seasonally Adjusted, Seasonally Adjusted, Seasonally Adjusted Annual Rate, Smoothed Seasonally Adjusted, Not Seasonally Adjusted Annual Rate. Filter on this. |
| `seasonal_adjustment_short` | VARCHAR | Always | `NSA`, `SA`, `SAAR`, `SSA`, `NSAAR`. Trap: 20 "Seasonally Adjusted Annual Rate" series are coded `SA`. |
| `last_updated` | VARCHAR | `YYYY-MM-DD HH:MM:SS-06` or `-05` | When FRED last updated the series (inferred from the name and UNRATE's web page); not a liveness flag. The offset is US Central time, inferred: it equals America/Chicago's on every row, the [UNRATE page](https://fred.stlouisfed.org/series/UNRATE) shows "7:50 AM CST" for `2026-12-04 07:50:37-06`, and the API docs name no zone. |
| `popularity` | BIGINT | 0 to 100 | FRED's category pages sort by "Popularity" ([category 32447](https://fred.stlouisfed.org/categories/32447)); that it measures user interest is unverified. Use it to pick among variants of a concept. |
| `group_popularity` | BIGINT | 0 to 100 | Inferred: the popularity of the group FRED's series page lists as "Other formats" (UNRATENSA on [UNRATE](https://fred.stlouisfed.org/series/UNRATE)); constant within a title and never below `popularity`, but the group is not exactly the same-title set. Use it to rank concepts rather than variants. |
| `notes` | VARCHAR | Null on 71,464 of 853,468 (`category_series` 77,972 of 1,052,631) | Free text, often boilerplate shared across a release. |

## Category fields: `category_children`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Unique, so each category has one parent | Category id; web page `https://fred.stlouisfed.org/categories/<id>`. |
| `name` | VARCHAR | Always | Not unique ("MSAs" 52 times) but unique within a parent: identify a category by `id` or its path from the root. 4 have a trailing space. |
| `parent_id` | BIGINT | Always | 0 for the root ([category/children](https://fred.stlouisfed.org/docs/api/fred/category_children.html)), whose 8 children are 1 Production & Business Activity; 10 Population, Employment, & Labor Markets; 3008 U.S. Regional Data; 32263 International Data; 32455 Prices; 32991 Money, Banking, & Finance; 32992 National Accounts; 33060 Academic Data. At most 9 deep. |
| `notes` | VARCHAR | Null on 5,042 of 5,201 | Free text. |

## `frequency` and `frequency_short`

| `frequency_short` | `frequency` |
|---|---|
| `A` | Annual; Annual, End of Period; Annual, End of Year; Annual, Fiscal Year; Annual, As of November; Annual, As of March; Annual, As of January; Annual, As of December; Annual, As of May; Annual, As of July 1; Annual, As of January 1; Annual, As of February |
| `M` | Monthly; Monthly, End of Period; Monthly, End of Month; Monthly, Middle of Month; Monthly, Saturday Nearest Month's End; Monthly, Beginning of Month; Monthly, Middle and End of the Month; Monthly, As of 15th of the Month |
| `Q` | Quarterly; Quarterly, End of Period; Quarterly, 2nd Month's 1st Full Week; Quarterly, End of Quarter; Quarterly, Sum; Quarterly, Beginning of Period |
| `D` | Daily; Daily, 7-Day; Daily, Close |
| `W` | Weekly; Weekly, Ending Wednesday; Weekly, As of Wednesday; Weekly, Ending Saturday; Weekly, Ending Friday; Weekly, Ending Monday; Weekly, Ending Thursday; Weekly, As of Monday; Weekly, As of Thursday |
| `SA` | Semiannual; Semiannual, End of Period |
| `5Y` | 5 Year |
| `NA` | Not Applicable |
| `10 Year`, `10Y` | 10 Year |
| `BW` | Biweekly, Ending Wednesday; Biweekly, Ending Monday; Biweekly, Beg. of Period |
