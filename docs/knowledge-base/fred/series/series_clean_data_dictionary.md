# FRED series clean tables data dictionary (`duckdata.data.fred.series.*`)

Derivation rules, decisions and safe querying: [clean_tables.md](clean_tables.md). Types from [V18](../../../../incubator/V18__data_fred_series.sql) and [V19](../../../../incubator/V19__data_fred_series_metadata.sql); counts are of the lake on 2026-12-09 (4,904 series, FRED pulls of 2026-12-06), the five metadata tables as built from it.

## Tables

| Table | Grain and key | Rows | Source and scope |
|---|---|---|---|
| `duckdata.data.fred.series.observations` | One row per published version of a value: (`series_id`, `date`, `dd_as_at_date`). | 9,697,373: 1,209,417 `latest`; 4,904 series; 1853-01-01 to 2026-12-07. 10 columns. | `duckdata.raw.fred.series.observations`, labelled from `duckdata.raw.fred.series.series`. Every series the FRED series scrape holds. |
| `duckdata.data.fred.series._series` | One row per series of `observations`: `series_id`. | 4,904. 25 columns. | `observations`, the current `duckdata.raw.fred.series.series` row, `duckdata.raw.fred.catalog.release_series`. |
| `duckdata.data.fred.series._releases` | One row per release row of a series: a realtime interval over which one release carried it, as named then: (`series_id`, `realtime_start`). | 5,005: 4,803 series with one, 101 with two; 39 releases. 11 columns. | `duckdata.raw.fred.series.release`. |
| `duckdata.data.fred.series._categories` | One row per category FRED files a series in directly: (`series_id`, `id`). | 4,964: 4,844 series in one, 60 in two; 75 categories. 14 columns. | `duckdata.raw.fred.catalog.category_series`, the path from `category_children`. |
| `duckdata.data.fred.series._sources` | One row per source of the series' current release: (`series_id`, `source_id`). | 4,904: one source each today; 22 sources. 7 columns. | The current `duckdata.raw.fred.series.release` row, `duckdata.raw.fred.catalog.source_releases` and `sources`. |
| `duckdata.data.fred.series._fred_tags` | One row per FRED tag of a series, today: (`series_id`, `name`). | 70,440: 5 to 22 per series; 362 tags in 8 groups. 6 columns. | `duckdata.raw.fred.series.tags`. |

| All tables | |
|---|---|
| Rebuilt | Each table is replaced whole per build, from one lake snapshot. |
| Series | The five metadata tables hold exactly the series of `observations`; `series_id` joins every table. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage), [clean_tables.md](clean_tables.md#lineage-dated-by-the-data-not-the-api). |

## `duckdata.data.fred.series.observations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | FRED series id; joins `series_id` of every `_` table and `duckdata.raw.fred.series.*`. |
| `date` | date | Always. | FRED's period label: the day of a daily series; the first day of a month, quarter, half or year; the stated day of a week or biweek (`Weekly, Ending Saturday`: the Saturday); the last day of the fiscal year for an `Annual, Fiscal Year` series (FYFSD 1976-06-30, 2025-09-30, in the test seed). Can be in the future (IORB 2026-12-07). |
| `units` | varchar | Always. | Units of the metadata version in force at the row's vintage (HHMSDODNS 1945-10-01: `Billions of Dollars` at its 2015 vintage, `Millions of U.S. Dollars` today). Can differ among a series' `latest` rows (VIXCLS: `Percent` to 2014-04-16, `Index` after). |
| `seasonal_adjustment_short` | varchar | Always. | `SA`, `NSA`, `SAAR`, ..., as of the row's vintage, like `units` (IHLCHGUS: 3 `latest` rows `NSA`, the rest `SA`). |
| `value` | double | Nullable: null exactly where FRED sent `.` (57,940 rows; 55,317 `latest`). | The value as published in that vintage. Null is a holiday, a period never published or a withdrawn value. |
| `latest` | boolean | Always. | True on the row of the greatest `dd_as_at_date` of its (`series_id`, `date`): today's value. Filter it, or values double count. |
| `as_at_basis` | varchar | Always; `vintage` 8,727,115, `first_vintage` 961,329, `last_modified` 8,929. | What `dd_as_at_date` is: `vintage`, the ALFRED vintage the value was published in; `first_vintage`, the series' earliest vintage, when ALFRED began to track it (published no later); `last_modified`, FRED's `Last-Modified` of the pull, ALFRED holding no vintage (SP500, DJIA, 57 series). |
| `dd_effective_date` | date | Always. | `= date`. |
| `dd_as_at_date` | timestamptz | Always. | The value's publication date: its vintage at 00:00 America/Chicago, stored as UTC (06:00, 05:00 under daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` is the vintage; FRED's `Last-Modified` of the response where `as_at_basis` is `last_modified`. Trap: on `first_vintage` and `last_modified` rows it is an upper bound, not a publication date; `vintage` rows include backfills ([as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)). Can be earlier than `date` (2,007 rows). |
| `dd_sourced_at` | timestamptz | Always. | Start of the dd-scrape run that downloaded the value, carried from raw. Can be earlier than `dd_as_at_date` (a resumed run). |

## `duckdata.data.fred.series._series`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always; unique. | FRED series id; joins `observations` and every `_` table. |
| `title` | varchar | Always. | Current title. `(DISCONTINUED)` in it is FRED's own word (1,127 series, each also tagged `discontinued`). |
| `units`, `units_short` | varchar | Always. | Current units. Older rows of `observations` may be in other units: read theirs. |
| `frequency`, `frequency_short` | varchar | Always; `frequency_short` `A`, `Q`, `M`, `W`, `D` live. | FRED's stated spacing of observation dates (`Quarterly, End of Period`, `Q`). Not how often values land: `publication_periodicity`. |
| `seasonal_adjustment`, `seasonal_adjustment_short` | varchar | Always. | Current seasonal adjustment. |
| `observation_start`, `observation_end` | date | Always. | FRED's own, of the current metadata version, as of the pull. Equal to `first_date`/`last_date` on 4,899 of 4,904; they drift as FRED trims licence-windowed history the lake keeps. |
| `first_date`, `last_date` | date | Always. | Min and max `date` of the series' `latest` non-null values in the lake. `last_date` can be in the future (IORB 2026-12-07). |
| `latest_values` | bigint | Always. | Count of those values. |
| `publications` | bigint | Always; 0 on 293 series. | Distinct America/Chicago dates of the series' `vintage` rows: every vintage day but ALFRED's first (DFF 5,178 of 5,179). Not the rows of `_releases`. |
| `last_publication` | date | Nullable: null exactly where `publications` is 0 (293). | The latest of those days. Use `dd_as_at_date` to spot a series without one going stale. |
| `publication_periodicity` | varchar | Always; `none`, `daily`, `weekly`, `biweekly`, `monthly`, `quarterly`, `semiannual`, `annual`, `multiyear`. | Band of the lower median gap between the last 13 publications; `none` under two (369). Publication cadence, not observation frequency; a discontinued series keeps its last ([clean_tables.md](clean_tables.md#publication-cadence)). |
| `last_updated` | timestamptz | Always. | When FRED last updated the series, as of the pull. Unsafe in backtests. |
| `popularity` | bigint | Always; 0 to 100. | FRED's popularity of the series, as of the pull. |
| `group_popularity` | bigint | Always. | The catalog's `group_popularity` (across a concept's SA and NSA variants) from `duckdata.raw.fred.catalog.release_series`, as of the crawl. |
| `notes` | varchar | Nullable: null where FRED gives no notes (12); `''` reads as null. | FRED's current notes, as sent, untrimmed (DFF's start with a space). Earlier texts: `duckdata.raw.fred.series.series`. |
| `dd_tags` | varchar[] | Always `[]`. | Placeholder for tags of our own. Trap: a tag written here by hand is erased by the next build. |
| `as_at_basis` | varchar | Always; `vintage` 4,611, `first_vintage` 236, `last_modified` 57. | `vintage` where the series has a publication, `first_vintage` where its only vintage is ALFRED's first, `last_modified` where ALFRED holds none. |
| `dd_effective_date` | date | Always. | Max `date` over the series' `observations` rows: the last period FRED dates. Later than `last_date` where the last date's latest value was withdrawn (5 series). |
| `dd_as_at_date` | timestamptz | Always. | Max over the series' rows: its latest publication. |
| `dd_sourced_at` | timestamptz | Always. | Max over the series' rows: the last run that downloaded one of its values; never the later pull of its metadata. |

## `duckdata.data.fred.series._releases`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | The series the release carried. |
| `realtime_start` | date | Nullable: null exactly on the one row of a series ALFRED does not hold (57). | First day the release carried the series, as named on the row (FEDFUNDS: release 131 from 1996-12-03, 18 from 2002-02-04). |
| `realtime_end` | date | Nullable: null with `realtime_start`. | Last day, inclusive; `9999-12-31`, FRED's "still current", on today's dated row. |
| `current` | boolean | Always; true on exactly one row per series. | Today's release. Filter it, not `realtime_end = '9999-12-31'`, which misses the 57 undated series. |
| `release_id` | bigint | Always. | FRED's release id; joins `duckdata.raw.fred.catalog.releases.id`, which lists only today's releases. |
| `release_name` | varchar | Always. | The release's name over the interval; a rename starts a new row for the same `release_id`. |
| `release_link` | varchar | Nullable: null where FRED omits it (5); `''` reads as null. | The release's page over the interval. |
| `release_notes` | varchar | Nullable: null where FRED omits them (220); `''` reads as null. | The release's notes over the interval; a change starts a new row. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: the row dates no period; `realtime_start` says when it held. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the series' release response. Never a vintage. |
| `dd_sourced_at` | timestamptz | Always. | The series pull that wrote the rows; each pull replaces them. |

## `duckdata.data.fred.series._categories`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | The series; repeats once per category it is filed in. |
| `id` | bigint | Always. | The category the series is filed in directly (the leaf of the path): `duckdata.raw.fred.catalog.category_children.id`. Names repeat across the tree; ids do not. |
| `major` | varchar | Always; 8 values live. | Top of FRED's tree, a child of the root (`National Accounts` 3,702 series, `Money, Banking, & Finance` 567, ...). |
| `minor` | varchar | Nullable: null where FRED files the series directly under `major` (0 live). | Second level. |
| `detail_1` | varchar | Nullable: null where the path ends above it (3,769). | Third level (DFF: `FRB Rates - discount, fed funds, primary credit`). |
| `detail_2` | varchar | Nullable: null where the path ends above it (4,759). | Fourth level. |
| `detail_3` ... `detail_7` | varchar | Nullable: null where the path ends above it (all 4,964 live). | Fifth to ninth level, the deepest FRED's tree goes; mostly places under `U.S. Regional Data`. The leaf is the last non-null level. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: a filing dates no period. |
| `dd_as_at_date` | timestamptz | Always. | `Last-Modified` of the catalog page that listed the filing. FRED keeps no filing history. |
| `dd_sourced_at` | timestamptz | Always. | The catalog crawl that listed the filing. |

## `duckdata.data.fred.series._sources`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | The series; repeats once per co-source of its release (none live). |
| `source_id` | bigint | Always. | The source: `duckdata.raw.fred.catalog.sources.id`. Group and join on it, not on the name. |
| `source_name` | varchar | Always. | The publisher (`Board of Governors of the Federal Reserve System (US)` 4,140 series, `U.S. Bureau of Labor Statistics` 515, ...); a person is written `Last, First`. |
| `source_link` | varchar | Nullable: null where FRED omits it (0 live); `''` reads as null. | The publisher's website. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`. |
| `dd_as_at_date` | timestamptz | Always. | The later `Last-Modified` of the two fact rows joined: the series' current release row and the catalog's `source_releases` page (the release row is the later on 2,094 of 4,904). |
| `dd_sourced_at` | timestamptz | Always. | The later run start of the same two: the series pull or the catalog crawl. |

## `duckdata.data.fred.series._fred_tags`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | The series; several tags each. |
| `group_id` | varchar | Always; `cc`, `freq`, `gen`, `geo`, `geot`, `rls`, `seas`, `src`. | The tag's kind: [series dictionary](series_data_dictionary.md). `cc` is the licence class: at most one per series, absent on 24 (no stated licence). |
| `name` | varchar | Always; unique per series. | The tag, lowercase, as FRED sends it (`public domain: citation requested`, `discontinued`, `usa`). Match whole names. |
| `dd_effective_date` | date | Always. | UTC date of `dd_as_at_date`: tags name no period. |
| `dd_as_at_date` | timestamptz | Always; one value per series. | `Last-Modified` of the series' tags response. FRED keeps no tag history. |
| `dd_sourced_at` | timestamptz | Always; one value per series. | The series pull that fetched the tags; each pull replaces them. |
