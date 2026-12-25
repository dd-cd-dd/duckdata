# FRED series raw tables: data dictionary

## Tables (types from [V16](../../../../incubator/V16__raw_fred_series.sql); presence figures are from probes of 23 series on 2026-12-04, as in [as_at_dates.md](as_at_dates.md); keys and write rules in the [README](README.md))

| Table | Columns, in order (then the three lineage columns) |
|---|---|
| `duckdata.raw.fred.series.observations` | `series_id`, `realtime_start`, `date`, `value` |
| `duckdata.raw.fred.series.series` | `id`, `realtime_start`, `realtime_end`, `title`, `observation_start`, `observation_end`, `frequency`, `frequency_short`, `units`, `units_short`, `seasonal_adjustment`, `seasonal_adjustment_short`, `last_updated`, `popularity`, `notes` |
| `duckdata.raw.fred.series.release` | `series_id`, `id`, `realtime_start`, `realtime_end`, `name`, `press_release`, `link`, `notes` |
| `duckdata.raw.fred.series.tags` | `series_id`, `name`, `group_id`, `notes`, `created`, `popularity` |

## Lineage columns (last three of every table; model: [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage))

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `dd_effective_date` | DATE | Always | `observations`: the row's `date` as a date. The other three tables: the UTC date of `dd_as_at_date`, as their rows state no period. |
| `dd_as_at_date` | TIMESTAMPTZ | One value per response | `Last-Modified` of the response that carried the row. On `series` and `observations` it is, as a rule, the instant FRED last updated the series (equal to `last_updated` on 4 of 5 and 5 of 6 series compared), and an older stamp on the observations carried by an earlier realtime range of a series asked for in several (EFFR's 6,164 rows up to 2024-02-15: `2024-02-15 14:01:02`; DFF's up to 2022-03-09: `2025-09-24 14:43:11`); on `release` and `tags` about when FRED generated the response, so it can be later than `dd_sourced_at`. Trap: it does not order a series' landings; `dd_sourced_at` does. Trap: never a row's vintage; that is `realtime_start`. |
| `dd_sourced_at` | TIMESTAMPTZ | One value per run | Start of the run that landed the row. In `series`, `release` and `tags` a series' last one marks its current rows ([landings](../../../dev/ARCHITECTURE.md#landings)). In `observations` the last one of a (`series_id`, `date`, `realtime_start`) is the row to read, and the first one of a value the lake's own as-at clock: the only one for a series whose `realtime_start` is null. |

## `series_id` (first column of `observations`, `release` and `tags`: the id asked for, not a FRED field)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `series_id` | VARCHAR | Always | The series; equal to `series.id`, and to `id` in `duckdata.raw.fred.catalog.release_series` and `category_series`. |

## Observation fields: `observations`

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `realtime_start` | VARCHAR | `YYYY-MM-DD`; null on every row of a series ALFRED does not hold (SP500, DJIA) | As-at date: the vintage, a US Central calendar date, from which `value` was FRED's published value for `date`; it held until the day before the next row of the same (`series_id`, `date`). Traps: only "known no later than" where it equals the series' first vintage or a backfill date; can be earlier than `date`; on VIXCLS and BAMLH0A0HYM2 it is the observation's business day, not the day FRED loaded the value. See [as_at_dates.md](as_at_dates.md). |
| `date` | VARCHAR | `YYYY-MM-DD` | Effective date: the period the value describes. The day for a daily series, the first day of a month, quarter or year ([date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format)), the stated day of a week (`Weekly, Ending Saturday`: the Saturday). Dates before 1900 occur (M1125AUSM343NNBR from 1871) but none before 1600-01-01, the endpoint's floor (nine series start earlier: [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)), and `.` rows exist outside `series.observation_start` to `observation_end` (GDP's four quarters of 1946). |
| `value` | VARCHAR | Never null or empty | The value as FRED's string: integer (`7739`), decimal of no fixed scale (`1.125`, then `1.13` in a later vintage), negative (`-1.5`), with binary-float noise at times (`212.33900000000003`). `.` is missing: a holiday, a period never published, or a value later withdrawn (2,237 of 205,434 rows). Read numbers with `try_cast(value as double)`, which is null for `.`. |

## Series fields: `series` (the fields of `duckdata.raw.fred.catalog.release_series` without `group_popularity`: [catalog dictionary](../catalog/catalog_data_dictionary.md); only what differs here is listed)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | VARCHAR | Unique with `realtime_start` in a landing | Series id. 1 to 6 rows per series (CPIAUCSL 6, FEDFUNDS 5; 12 of 23 series have more than one). |
| `realtime_start` | VARCHAR | `YYYY-MM-DD`; null with `realtime_end` on the one row of a series ALFRED does not hold | First day this version of the metadata held. The lowest per `id` is the series' first vintage: the day ALFRED began to track it (21 of 21). |
| `realtime_end` | VARCHAR | `YYYY-MM-DD`; null as above | Last day it held, inclusive; `9999-12-31` on the current version. Versions of one series neither overlap nor leave a gap (50 rows). |
| `title`, `units`, `units_short`, `seasonal_adjustment`, `seasonal_adjustment_short`, `notes`, `observation_start` | VARCHAR | As in the catalog; `notes` null where FRED omits it (SOFR, JTS00WEJOL) | What a version is split on: a new row starts when one of them changes (CPIAUCSL's `units`, IHLCHGUS's `units` and `seasonal_adjustment`). |
| `observation_end`, `last_updated` | VARCHAR | Always | On the current version, today's. On an ended version, the value when it ended (`observation_end` 2001-12-01), not a fact about its data. |
| `popularity` | BIGINT | 0 to 100 | Today's on every row, ended versions included. |

## Release fields: `release` (the fields of `duckdata.raw.fred.catalog.releases`: [catalog dictionary](../catalog/catalog_data_dictionary.md); only what differs here is listed)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `id` | BIGINT | Unique with `series_id` and `realtime_start` in a landing | The release that carried the series over the interval. A series is on one release at a time but can move: FEDFUNDS was on 131 (G.13) until 2002-02-03 and is on 18 (H.15) since. |
| `realtime_start`, `realtime_end` | VARCHAR | `YYYY-MM-DD`; both null on the one row of a series ALFRED does not hold | The interval, both ends inclusive, `9999-12-31` for the current row. A new row also starts when the release's own `name`, `link` or `notes` changes (GDP: 3 rows for release 53). |
| `link`, `notes` | VARCHAR | Null where FRED omits the key (`notes` on 7 of 12 rows) | As in the catalog, as they were over the interval. |

## Tag fields: `tags` ([`fred/series/tags`](https://fred.stlouisfed.org/docs/api/fred/series_tags.html); FRED keeps no history of a series' tags)

| Field | Type | Presence | Semantics |
|---|---|---|---|
| `name` | VARCHAR | Unique with `series_id` in a landing; 5 to 22 per series (4,904 series scraped 2026-12-10) | The tag, which has no id. Lowercase, with spaces and punctuation (`public domain: citation requested`). |
| `group_id` | VARCHAR | Always | The tag's kind, 8 seen; meanings inferred from their members: `freq` frequency, `gen` general topic, `geo` place, `geot` kind of place, `rls` release, `seas` seasonal adjustment, `src` source, `cc` licence class. A series has at most one `cc` tag: `public domain: citation requested`, `copyrighted: citation required` or `copyrighted: pre-approval required` (26 series: SP500, DJIA, CSUSHPINSA, the three Indeed series and 20 mortgage series, `CROAS*`, `CRTINDEX*`, `NASDAQOMRX*`); 24 Z.1 series have none (`BOGZ1F[ALRU]4630636{05,73,83}{A,Q}`, scraped 2026-12-10). |
| `notes` | VARCHAR | Null on 5,548 of 70,440, `''` on 43,926 (scraped 2026-12-10) | Free text, as FRED sent it: it sends both null and the empty string. |
| `created` | VARCHAR | `YYYY-MM-DD HH:MM:SS-06` or `-05` | When the tag was created, same format as `last_updated`. |
| `popularity` | BIGINT | 0 to 100 | The tag's, not the series': one value per `name` on all 362 names seen. |
