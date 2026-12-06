# FRED series clean tables data dictionary (`duckdata.data.fred.series.*`)

Derivation rules, decisions and safe querying: [clean_tables.md](clean_tables.md). Types from [V18](../../../../incubator/V18__data_fred_series.sql) and [V19](../../../../incubator/V19__data_fred_series_meta.sql); counts are of the lake on 2026-12-06 (22 series, FRED pull of 2026-12-04).

## Tables

| Table | Grain and key | Rows | Source and scope |
|---|---|---|---|
| `duckdata.data.fred.series.observations` | One row per published version of a value: (`series_id`, `date`, `dd_as_at_date`). | 440,239: 99,156 `latest`; 22 series; 1871-01-01 to 2026-12-07. 10 columns. | `duckdata.raw.fred.series.observations`, labelled from `duckdata.raw.fred.series.series`. Every series the FRED series scrape holds. |
| `duckdata.data.fred.series.meta` | One row per series of `observations`: `series_id`. | 22. 33 columns. | `observations`, `duckdata.raw.fred.series.series`, `release` and `tags`, and `duckdata.raw.fred.catalog` (`release_series`, `category_series`, `category_children`, `source_releases`, `sources`). |

| All tables | |
|---|---|
| Rebuilt | Each table is replaced whole per build, from one lake snapshot. |
| Row order | Not guaranteed: use `order by`. |
| Lineage columns | `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` end every table: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage), [clean_tables.md](clean_tables.md#lineage-dated-by-the-data-not-the-api). |

## `duckdata.data.fred.series.observations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always. | FRED series id; joins `meta.series_id` and `duckdata.raw.fred.series.*`. |
| `date` | date | Always. | FRED's period label: the day of a daily series; the first day of a month, quarter, half or year; the stated day of a week or biweek (`Weekly, Ending Saturday`: the Saturday); the last day of the fiscal year for an `Annual, Fiscal Year` series (FYFSD 1976-06-30, 2025-09-30). Can be in the future (IORB 2026-12-07). |
| `units` | varchar | Always. | Units of the metadata version in force at the row's vintage (INDPRO 1990-01-01: `Index 1977=100` at its 1990 vintage, `Index 2022=100` today). Can differ among a series' `latest` rows (VIXCLS: `Percent` to 2014-04-16, `Index` after). |
| `seasonal_adjustment_short` | varchar | Always. | `SA`, `NSA`, `SAAR`, ..., as of the row's vintage, like `units` (IHLCHGUS: 3 `latest` rows `NSA`, the rest `SA`). |
| `value` | double | Nullable: null exactly where FRED sent `.` (2,505 rows; 1,556 `latest`). | The value as published in that vintage. Null is a holiday, a period never published or a withdrawn value. |
| `latest` | boolean | Always. | True on the row of the greatest `dd_as_at_date` of its (`series_id`, `date`): today's value. Filter it, or values double count. |
| `as_at_basis` | varchar | Always; `vintage` 381,743, `first_vintage` 53,277, `last_modified` 5,219. | What `dd_as_at_date` is: `vintage`, the ALFRED vintage the value was published in; `first_vintage`, the series' earliest vintage, when ALFRED began to track it (published no later); `last_modified`, FRED's `Last-Modified` of the pull, ALFRED holding no vintage (SP500, DJIA). |
| `dd_effective_date` | date | Always. | `= date`. |
| `dd_as_at_date` | timestamptz | Always. | The value's publication date: its vintage at 00:00 America/Chicago, stored as UTC (06:00, 05:00 under daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` is the vintage; FRED's `Last-Modified` of the response where `as_at_basis` is `last_modified`. Trap: on `first_vintage` and `last_modified` rows it is an upper bound, not a publication date; `vintage` rows include backfills ([as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)). Can be earlier than `date` (1,991 rows). |
| `dd_sourced_at` | timestamptz | Always. | Start of the dd-scrape run that downloaded the value, carried from raw. Can be earlier than `dd_as_at_date` (a resumed run). |

## `duckdata.data.fred.series.meta`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | varchar | Always; unique. | FRED series id. |
| `title` | varchar | Always. | Current title (`(DISCONTINUED)` in it is FRED's). |
| `units`, `units_short` | varchar | Always. | Current units. Older rows of `observations` may be in other units: `versions`. |
| `frequency`, `frequency_short` | varchar | Always. | FRED's stated observation frequency (`Daily, 7-Day`, `D`). Not the release cadence: `release_periodicity`. |
| `seasonal_adjustment`, `seasonal_adjustment_short` | varchar | Always. | Current seasonal adjustment. |
| `last_updated` | timestamptz | Always. | When FRED last updated the series, as of the pull. |
| `popularity` | bigint | Always; 0 to 100. | FRED's popularity of the series, as of the pull. |
| `group_popularity` | bigint | Always. | The catalog's `group_popularity` from `duckdata.raw.fred.catalog.release_series`, as of the crawl; joined on `series_id` alone. |
| `licence` | varchar | Always; 4 values. | The series' one `cc` tag: `public domain: citation requested`, `copyrighted: citation required`, `copyrighted: pre-approval required`; `unstated` where FRED tags the series with no `cc` (24 Z.1 series on 2026-12-06, `BOGZ1F[ALRU]4630636{05,73,83}{A,Q}`). |
| `release_id`, `release_name` | bigint, varchar | Always. | The release carrying the series now. |
| `first_date`, `last_date` | date | Always. | Min and max `date` of the series' `latest` non-null values in the lake. `last_date` can be in the future (IORB 2026-12-07). |
| `latest_values` | bigint | Always. | Count of those values. |
| `observation_start`, `observation_end` | date | Always. | FRED's own, of the current metadata version. Equal to `first_date`/`last_date` on 22 of 22 today; they drift as FRED trims licence-windowed history the lake keeps. |
| `releases` | bigint | Always; 0 where none. | Distinct America/Chicago dates of the series' `vintage` rows: every release but the first vintage (DFF 5,178 of 5,179 vintage dates). |
| `recent_releases` | date[] | Always; 0 to 13 dates, ascending; `[]` where `releases` is 0. | The last 13 release dates. |
| `release_periodicity` | varchar | Always; `none`, `daily`, `weekly`, `biweekly`, `monthly`, `quarterly`, `semiannual`, `annual`, `multiyear`. | Band of the lower median gap between `recent_releases` (bands in V19); `none` under two releases. Publication cadence, not observation frequency; a discontinued series keeps its last ([clean_tables.md](clean_tables.md#release-periodicity)). |
| `versions` | struct[] | Always; non-empty. | Metadata intervals, consecutive versions with equal labels merged; ascending; where ALFRED holds the series they tile realtime to `9999-12-31` (INDPRO 16); SP500 and DJIA have one interval with null `realtime_start` and `realtime_end`. |
| `notes` | struct[] | Always; `[]` where FRED never gave notes (SOFR, JTS00WEJOL). | Notes intervals, merged likewise; intervals without notes left out, so a gap means "no notes then". |
| `release_history` | struct[] | Always; non-empty. | Every release row of the series, ascending. |
| `sources` | struct[] | Always; non-empty. | The catalog sources of the current release. |
| `categories` | struct[] | Always; non-empty. | Every category FRED files the series in, by `id`. |
| `fred_tags` | struct[] | Always; 7 to 13 per series live. | FRED's own tags, sorted by (`group_id`, `name`). |
| `tags` | varchar[] | Always `[]`. | Placeholder for tags of our own. Trap: a tag written here by hand is erased by the next build. |
| `as_at_basis` | varchar | Always. | That of the series' rows at its `dd_as_at_date`: `vintage` (two vintages or more), `first_vintage` (one), `last_modified` (none: SP500, DJIA). |
| `dd_effective_date` | date | Always. | Max `date` over the series' rows: the last period FRED dates. Later than `last_date` where the last date's latest value was withdrawn. |
| `dd_as_at_date` | timestamptz | Always. | Max over the series' rows: its latest publication. |
| `dd_sourced_at` | timestamptz | Always. | Max over the series' rows: the last run that downloaded one of its values; never the later pull of its metadata. |

### `versions` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `realtime_start`, `realtime_end` | date | Both null exactly where `as_at_basis` is `last_modified` | The interval the labels held, both ends inclusive; `9999-12-31` is FRED's "still current". |
| `title`, `units`, `units_short`, `frequency`, `seasonal_adjustment`, `seasonal_adjustment_short` | varchar | Never | The labels over the interval. A change in any starts a new interval. |

### `notes` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `realtime_start`, `realtime_end` | date | Both null exactly where `as_at_basis` is `last_modified` | The interval the text held. |
| `text` | varchar | Never | FRED's notes as sent, untrimmed (DFF's from 2025-01-07 start with a space). |

### `release_history` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `realtime_start`, `realtime_end` | date | Both null exactly where `as_at_basis` is `last_modified` | The interval the release carried the series (FEDFUNDS: 131 to 2002-02-03, 18 since). |
| `id`, `name` | bigint, varchar | Never | The release. |
| `press_release` | boolean | Never | FRED's flag. |
| `link`, `notes` | varchar | Where FRED omits them or sends `''` (`notes` on 16 of 27 live) | As over the interval. |

### `sources` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `id`, `name` | bigint, varchar | Never | A source of the current release. |
| `link`, `notes` | varchar | Where the catalog omits them or sends `''` (`notes` on 22 of 22 live) | As of the crawl. |

### `categories` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `id` | bigint | Never | FRED category id (`duckdata.raw.fred.catalog.category_children.id`). |
| `path` | varchar[] | Never; non-empty, no null name | Category names from the root's child down to it (DFF: `['Money, Banking, & Finance', 'Interest Rates', 'FRB Rates - discount, fed funds, primary credit']`). |

### `fred_tags` fields

| Field | Type | Nullable when | Semantics |
|---|---|---|---|
| `group_id` | varchar | Never | The tag's kind (`freq`, `gen`, `geo`, `geot`, `rls`, `seas`, `src`, `cc`): [series dictionary](series_data_dictionary.md). |
| `name` | varchar | Never | The tag. |
