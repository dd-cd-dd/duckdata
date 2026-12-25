# FRED series clean tables: how they are derived

Why `duckdata.data.fred.series` is seven tables, the rules that turn the raw series and catalog tables into them, how to query and join them without double counting, what was left out and the figures a correct build reproduces. Every column is in the [clean data dictionary](series_clean_data_dictionary.md); where the raw vintages come from, and where they are not publication dates, in [as_at_dates.md](as_at_dates.md). The builds are `dd_clean/fred/` ([`_series.py`](../../../../packages/dd_clean/src/dd_clean/fred/_series.py) for `observations`; [`_meta_series.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_series.py), [`_meta_releases.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_releases.py), [`_meta_catalog.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_catalog.py), [`_meta_categories.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_categories.py), [`_meta_sources.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_sources.py) and [`_meta_fred_tags.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_fred_tags.py) for the six metadata tables), the DDL and comments [V18](../../../../incubator/V18__data_fred_series.sql), [V19](../../../../incubator/V19__data_fred_series_metadata.sql) and [V26](../../../../incubator/V26__data_fred_series_catalog.sql); the patterns they share with every clean table, used and rejected, with their measurements, are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md). Each table is built from one lake snapshot and replaced whole. Figures are of the lake on 2026-12-10 (snapshot 3342): 4,904 series, the default `dd_scrape.fred.included` (its test series and every series directly about mortgages; 3,606 are Z.1 `BOGZ1` series), from the FRED scrapes of 2026-12-10 (catalog started 00:24:10Z, series 02:06:29Z), with annual (`A`, 2,383), quarterly (`Q`, 2,171), weekly (`W`, 173), monthly (`M`, 135) and daily (`D`, 42) frequencies; figures of `_catalog`, `_categories` and `_sources` are of the 2026-12-18 catalog crawl. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

| Table | Analyst question | Key | Raw that feeds it | Rows |
|---|---|---|---|---:|
| `duckdata.data.fred.series.observations` | A series' values, today or as known on any day | (`series_id`, `date`, `dd_as_at_date`) | `duckdata.raw.fred.series.observations`, labelled from `duckdata.raw.fred.series.series` | 9,697,465 |
| `duckdata.data.fred.series.series` | What a series is, what it covers, how often new values land | `series_id` | `observations` above, the current `duckdata.raw.fred.series.series` row, `duckdata.raw.fred.catalog.release_series` (`group_popularity`) | 4,904 |
| `duckdata.data.fred.series._releases` | Which release carried a series, today and before | (`series_id`, `realtime_start`) | `duckdata.raw.fred.series.release` | 5,005 |
| `duckdata.data.fred.series._catalog` | Every series FRED lists, and which ones the lake holds | `series_id` | `duckdata.raw.fred.catalog.release_series`, `releases` | 853,620 |
| `duckdata.data.fred.series._categories` | Where FRED files a series in its category tree | (`series_id`, `id`) | `duckdata.raw.fred.catalog.category_series`, `category_children` | 1,052,783 |
| `duckdata.data.fred.series._sources` | Who publishes a series | (`series_id`, `source_id`) | `duckdata.raw.fred.catalog.release_series`, `source_releases`, `sources` | 949,697 |
| `duckdata.data.fred.series._fred_tags` | FRED's own tags of a series: place, source, topic, licence | (`series_id`, `name`) | `duckdata.raw.fred.series.tags` | 70,440 |

Every table starts with `series_id`, the join to every other. `_catalog`, `_categories` and `_sources` hold every catalog series, `scraped` true exactly on those of `observations` at the snapshot they were built from: filter `where scraped` for the series with values. `series`, `_releases` and `_fred_tags` hold exactly the series of `observations` (each restricts its raw rows to them), so a series without observations is in none of them.

## Lineage: dated by the data, not the API

The raw tables date a row by the API: their `dd_as_at_date` is the `Last-Modified` of the response that carried it. `observations` dates a value by the data. The whole change is in `dd_as_at_date`, which becomes the value's publication date: its ALFRED vintage (`realtime_start`, a US Central calendar date) at 00:00 America/Chicago, stored as UTC (06:00, or 05:00 under daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` gives the vintage back. `dd_effective_date` does not change: it is FRED's `date`, the period label, exactly as raw holds it, with no period start or end imposed on a daily, weekly or biweekly date. `dd_sourced_at` is carried from raw: the dd-scrape run that downloaded the value, never the build's clock. The model is in [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage).

`as_at_basis` says what `dd_as_at_date` is on each row:

| `as_at_basis` | `dd_as_at_date` | Read it as | Rows (series), 2026-12-10 | Raw case |
|---|---|---|---:|---|
| `vintage` | The ALFRED vintage the value was published in | Its publication date (but see backfills below) | 8,727,211 (4,611) | [How a row reads](as_at_dates.md#how-a-row-reads) |
| `first_vintage` | The series' earliest ALFRED vintage, the day ALFRED began to track it | An upper bound: published no later than this | 961,329 (4,847) | [Observation older than ALFRED's tracking](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |
| `last_modified` | FRED's `Last-Modified` of the response that first brought the value, as raw holds it (SP500, DJIA and 55 more) | An upper bound: published no later than that scrape saw it | 8,925 (57) | [Series ALFRED does not hold](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |

The metadata tables follow two rules ([ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#clean-tables)):

- **`series` aggregates `observations`**: each lineage column is the max over the series' rows there, so `dd_as_at_date` is its latest publication, `dd_effective_date` the last period FRED dates (equal to `last_date` on 4,899 of 4,904 series; later where the last date's latest value was withdrawn) and `dd_sourced_at` the last run that downloaded one of its values. Its `as_at_basis` is `vintage` where the series has a publication (4,611), else `first_vintage` (236), else `last_modified` (57). Metadata, tags and the catalog are labels, and scraping them moves none of the three.
- **The five siblings carry the raw fact row each of their rows states**: the release row (`_releases`), the `release_series` row (`_catalog`), the `category_series` filing (`_categories`), the tag row (`_fred_tags`); `_sources` joins two catalog rows (`release_series`, `source_releases`) and takes the later of each lineage column over the two. A joined name (`releases`, `category_children`, `sources`) contributes none. Their `dd_as_at_date` is a metadata or catalog response's `Last-Modified`, never a vintage, and their `dd_effective_date` its UTC date, the rule for a row with no period. Copying `series`' lineage onto them was rejected: `series.dd_as_at_date` is before 2025 on 1,292 series, which would date facts first seen in the scrapes of 2026-12 years early.

## Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| `observations` grain | **Every published version of every value**: key (`series_id`, `date`, `dd_as_at_date`). 9,697,465 rows for 1,209,505 values | "As-at = publication date" means something only per version: a latest-only table would date each value by its latest revision, and drop every as-of query |
| Today's values | **`latest`, the one filter**: true on the greatest `dd_as_at_date` of each (`series_id`, `date`) | Without it every reader writes `arg_max(value, dd_as_at_date) ... group by`, and a query that forgets double counts revisions. Never tied: the key holds |
| `dd_as_at_date` | **The vintage at 00:00 America/Chicago, stored as UTC** | ALFRED vintages are US Central dates ([as_at_dates.md](as_at_dates.md#alfred-is-where-vintages-live)), so the Chicago date of the column is the vintage. Rejected: midnight UTC (the previous Chicago day), `last_updated` (the series', not the value's), `dd_sourced_at` (our clock) and the observation date ([patterns](../../../dev/clean-table-patterns.md)) |
| No vintage (SP500, DJIA, 57 series in all) | **FRED's `Last-Modified` of the response that first brought the value**, as raw holds it | The only date FRED states for those values; `as_at_basis = 'last_modified'` marks it |
| `as_at_basis` | **A `Literal` of three values** (above), chosen over an `in_alfred` boolean | It subsumes `in_alfred` (`as_at_basis <> 'last_modified'`) and also marks `first_vintage`, a bound rather than a publication date |
| `dd_effective_date` | **`= date`**, FRED's own period label | FRED's label, the project's day-1 convention for month, quarter, half and year, and weekly labels contradict their own dates (42 of the 61 "Ending Thursday" series were dated Fridays until a later re-dating, from a probe, not in the lake: unverified here), so no start or end derives from them ([patterns](../../../dev/clean-table-patterns.md)). "Series-appropriate" is asserted by `effective_matches_period`, not recomputed. Exception: an `Annual, Fiscal Year` series is dated at its fiscal year's last day (FYFSD 1976-06-30, 2025-09-30, in the test seed), not its start |
| Labels | **`units` and `seasonal_adjustment_short` as of the row's vintage**: the metadata version in force then, by an as-of join on its start; a series' earliest version also covers older vintages (DFEDTARU has 1,327 distinct vintages, 1,933 rows, before its first version) | Today's label on an old vintage mislabels it: HHMSDODNS 1945-10-01 is 18.71 in "Billions of Dollars" at vintage 2015-09-18 and 18706 in "Millions of U.S. Dollars" today |
| `value` | **`double`, null exactly where FRED sent `.`**; those rows are kept | A withdrawal is a revision like any other (GDP 1946-01-01 has read `199.7`, `.`, `210.4` and `.`: [as_at_dates.md](as_at_dates.md#how-a-row-reads)): 57,940 rows, 55,317 of them `latest` |
| Raw duplicates | **Raw rows of one key collapse to the last sourced; an unchanged value of a series ALFRED does not hold keeps its first row** ([below](#which-raw-row-lands-where)) | Raw gains a row each time a value lands; a tie survives for `unique_key` to refuse. Where the `Last-Modified` is part of the key, landing the same value again would read as a new version |
| No `frequency_short` in `observations` | **It is in `series`** | A series has one; a column per value would repeat it 9,697,465 times |
| Write | **Each table replaced whole in one transaction**, every read (the checks' included) pinned to one lake snapshot | A scrape landing mid-build cannot make the checks' raw disagree with the build's; a failure keeps the previous rows |
| Metadata shape | **Six flat tables, each one grain, keyed `series_id` first**; the one list column is `series.dd_tags` | One wide row per series with its histories as `LIST<STRUCT>` columns would make every question about a release, a category or a tag an `unnest`, hide the grain of each list, and repeat today's release and licence beside their histories. Flat, a filter on a category level or a tag is a `where`, each table has a key `unique_key` holds, and each fact has one home ([patterns](../../../dev/clean-table-patterns.md#shape)) |
| No fact in two tables | **Today's release is the `current` row of `_releases`; the licence is the `cc` row of `_fred_tags`**, not columns of `series` | With flat tables each is one join, and a duplicate column can disagree with its home. No `cc` row means FRED states no licence (24 series) |
| `_releases.current` | **A boolean, true on exactly one row per series** | `realtime_end = '9999-12-31'` finds only 4,847 of 4,904 series: the 57 ALFRED does not hold have one row with a null interval, which is still today's |
| Cadence names | **`publications`, `last_publication`, `publication_periodicity`** | "Release" is FRED's release entity, the subject of `_releases`: `publications` equals the series' row count in `_releases` on only 74 of 4,904 series |
| `last_publication` | **The last publication day, null exactly where `publications = 0`** (293 series) | The recency scalar; a plain date, where `dd_as_at_date::date` is off by a day in a session that is not UTC |
| `series` rows | **One per `series_id` of `observations`**: the series downloaded and cleaned; the whole catalog is `_catalog` | The question is "everything we know about the series we hold"; `lineage_reconcile` requires the ids to be exactly raw's |
| `scraped` | **A non-null boolean on the tables that also hold unscraped series** (`_catalog`, `_categories`, `_sources`), true exactly where `observations` holds the series | One filter, as `latest` and `current`: a table holds unscraped series exactly when it has the column. The catalog has no values, release history or tags, so `series`, `_releases` and `_fred_tags` hold the scraped series only |
| `series` labels | **From the series scrape; from the catalog only `group_popularity`** (and `_catalog`, `_categories`, `_sources`) | The same item from the catalog is staler: the crawl's `observation_end` differs from the series scrape's for 9 of 4,904 series |
| `group_popularity` | **Joined on `series_id` alone** | A series attribute FRED repeats in every listing: `category_series` and `release_series` agree on 1,052,631 of 1,052,631 rows, so the release it was listed under cannot make it another release's |
| Coverage | **`first_date`, `last_date`, `latest_values` from the series' `latest` non-null values**, and FRED's `observation_start` and `observation_end` beside them | Equal on 4,899 of 4,904 (1 `first_date`, 4 `last_date` differ); they drift apart as FRED trims licence-windowed history that raw keeps |
| Publication cadence | **`publications`, `last_publication` and `publication_periodicity`** ([below](#publication-cadence)) | "Periodicity of recent publications" from the data, not FRED's `frequency` text |
| Category path | **Nine level columns, `major`, `minor`, `detail_1` to `detail_7`**, null below the leaf | Sized to FRED's whole tree (5,201 categories, the deepest path 9 names), so no crawl can break the schema; 52% of the catalog's series (446,501 of 853,468) are filed at depth 5 or more, so four columns would refuse any state or metro series. `detail_6` and `detail_7` are set on 2 of 1,052,783 rows |
| `_categories.id` | **The category's id under the bare name `id`** | The one bare id; every other entity id is `<entity>_id` |
| Category names | **As FRED sends them**, untrimmed | They join back to `category_children.name` unchanged; 4 of 5,201 names end in a space, on the paths of 623 filings, none scraped |
| `''` | **Read as null in a nullable free-text column** (`series.notes`, `_catalog.notes`, `release_link`, `release_notes`, `source_link`), refused in every other text column | FRED does send `''` for "none" (43,926 raw tag `notes`); 0 such values today in the five columns |
| `_sources` grain | **The sources of the series' release in the catalog's `release_series`**, each lineage column the later of that row's and the `source_releases` row's | FRED files a source per release, not per series, so a release's co-sources are all the series'; for a scraped series the catalog's release is its `current` `_releases` row (`release_agrees`) |
| `_fred_tags` | **Every group FRED sends, (`group_id`, `name`) as sent**; key (`series_id`, `name`) | FRED's tag set whole; `group_id` is a function of `name`. `one_licence` lives here, the licence's one home |
| Tags of our own | **`series.dd_tags`, always `[]`** | A placeholder; it needs a source the build joins (see [deliberately not done](#deliberately-not-done)) |
| Inlining | **Off for the schema, set in V19 before the creates** | `dd_flock` cannot publish an inlined `LIST` column (`dd_tags`) ([lake-patterns.md](../../../dev/lake-patterns.md#constraints-and-schema)) |

## Which raw row lands where

Every value version raw holds is one `observations` row, however often it landed:

- **Of the raw rows of one (`series_id`, `date`, `realtime_start`) with a vintage, the last sourced** is read.
- **Of a series ALFRED does not hold, a value that lands again unchanged keeps its first row.** Its `dd_as_at_date` is a `Last-Modified` and part of the key, so a second row would be a false revision.
- **A series ALFRED takes up, or drops, is read on the basis its current `series` landing states**: with vintages, or without. Its raw rows on the other basis stay in raw and are not read.

On 2026-12-21, 9,754,226 raw rows give 9,754,226 clean rows: raw holds each version once.

The metadata tables read the current landing of each raw table ([landings](../../../dev/ARCHITECTURE.md#landings)). Raw `series` rows are labels: the version in force at a vintage lands in `observations` as `units` and `seasonal_adjustment_short`, the current one in `series`. Each raw `release` row of a held series is one `_releases` row, each `tags` row one `_fred_tags` row, each catalog `release_series` row one `_catalog` row, each `category_series` filing one `_categories` row; each `release_series` row joined to each `source_releases` row of its release is one `_sources` row. The earlier versions of a series' labels and notes land in no clean table ([deliberately not done](#deliberately-not-done)).

## Rules column by column

Where a column is not FRED's value as raw holds it. Semantics are in the [dictionary](series_clean_data_dictionary.md); the comments in V19 say why each column exists.

| Output | Rule |
|---|---|
| `observations.dd_as_at_date` | `coalesce(vintage at 00:00 America/Chicago as UTC, raw dd_as_at_date)`: raw's `Last-Modified` only where `realtime_start` is null |
| `observations.as_at_basis` | `last_modified` where the vintage is null; `first_vintage` where it equals the series' `min(vintage)`; `vintage` otherwise |
| `units`, `seasonal_adjustment_short` | Backward `join_asof` on the vintage, by `series_id`, against the series' metadata versions; the earliest version's start (and a null vintage) is taken as `0001-01-01`, so it covers everything before it |
| `value` | Null where raw is `.`, else raw's text through polars' `Float64` cast |
| `latest` | `dd_as_at_date = max(dd_as_at_date)` over (`series_id`, `date`) |
| `observations.dd_effective_date`, `dd_sourced_at` | Carried from raw |
| `series` labels | The current metadata version (`realtime_end` `9999-12-31`, or null where ALFRED holds none); `observation_start`, `observation_end` parsed to dates, `last_updated` to UTC; `notes` with `''` as null |
| `first_date`, `last_date`, `latest_values` | Min, max and count of `date` over the series' `latest` rows with a non-null `value` |
| `publications`, `last_publication`, `publication_periodicity` | [Publication cadence](#publication-cadence) |
| `series.as_at_basis` and lineage | Max of each lineage column over the series' `observations` rows; `as_at_basis` `vintage` where `publications > 0`, else `first_vintage` where any row is, else `last_modified` |
| `_releases` | One row per raw release row: `realtime_start`, `realtime_end` parsed to dates; `current` where `realtime_end` is `9999-12-31` or null; `release_id`, `release_name` raw's `id`, `name`; `release_link`, `release_notes` with `''` as null; lineage carried |
| `_catalog` | One row per `release_series` row: `observation_start`, `observation_end` parsed to dates, `last_updated` to UTC, `notes` with `''` as null; `release_name` from `releases`; the catalog's `realtime_start` and `realtime_end` (the crawl day) dropped; lineage carried |
| `scraped` | `series_id` is among the distinct `series_id` of `observations`; never null |
| `_categories` | One row per filing: `id` is its `category_id`; `major` to `detail_7` the names on the path from the root's child down to it, walked top-down through `category_children` one bounded join per level; lineage carried from the filing |
| `_sources` | The `release_series` row joined to `source_releases` on its `release_id`, then left-joined to `sources` for `source_name` and `source_link` (`''` as null); lineage the later of the two joined rows' |
| `_fred_tags` | `series_id`, `group_id`, `name` carried; the tag's own `notes`, `created` and `popularity` not read; lineage carried |

## Publication cadence

A publication is a distinct America/Chicago date of a series' `as_at_basis = 'vintage'` rows. `publications` counts them; `last_publication` is the latest; `publication_periodicity` bands the lower median of the gaps in days between the last 13 (`daily` up to 3 days, `weekly` 10, `biweekly` 20, `monthly` 45, `quarterly` 135, `semiannual` 250, `annual` 450, `multiyear` past that, `none` under two publications). "Recent" means the series' own last 13 publications: a definition, not a cap, as every publication stays in `observations`, and relative to its own last one, so a discontinued series is measured over its final ones. The days themselves are a query on `observations` ([query 9](#querying-the-tables)).

- **Publication cadence, not observation frequency.** The Indeed series (IHLCHGUS, IHLIDXUS, IHLIDXUSCA) are `frequency_short` `D` but `weekly`; 1,033 annual series read `quarterly` (996 of them Z.1, revised with each quarterly release) and 65 monthly series `weekly` (18 of them H.8 bank loan series). Read `frequency_short` for the spacing of dates, `publication_periodicity` for how often new values land.
- **`daily` covers business-day publications** (gaps of 1 and 3, median 1) as well as 7-day ones.
- **The first vintage date is not a publication**, since it is when ALFRED began to track the series: DFF has 5,182 vintage dates and `publications` = 5,181. A series with two vintages has `publications` 1 and `none`; one with a single vintage, or none (SP500, DJIA), has 0, a null `last_publication` and `none` (293 series have 0, 369 read `none`).
- **A discontinued series keeps its last cadence.** IHLCHGUS last published on 2022-12-01 and still reads `weekly`: pair the column with `last_publication`.
- **Backfills count as publications**: a date FRED added old values on is a vintage like any other.
- Live, 2026-12-10: `quarterly` 3,110, `annual` 1,023, `none` 369, `weekly` 246, `semiannual` 60, `monthly` 38, `daily` 34, `biweekly` 21, `multiyear` 3.

## Null policy

- **`observations`**: only `value` is nullable: 57,940 rows, exactly raw's `.` rows. A null is a holiday, a period never published, or a value FRED withdrew (CSUSHPINSA 1975-01 to 1986-12: 144 `latest` rows, all null since vintage 2018-01-30). Nothing is filled or imputed.
- **The metadata tables**: a column is nullable only where FRED states nothing, and each module exports the set (`SERIES_NULLABLE` and so on) that `nulls_where_documented` holds the frame to. Live nulls:

| Table | Nullable column | Null when | Null rows |
|---|---|---|---:|
| `series` | `last_publication` | `publications = 0` | 293 |
| `series` | `notes` | FRED gives the series no notes | 12 |
| `_releases` | `realtime_start`, `realtime_end` | Both, on the one row of a series ALFRED does not hold (its observations all `last_modified`) | 57 |
| `_releases` | `release_link` | FRED omits it | 5 |
| `_releases` | `release_notes` | FRED omits them | 220 |
| `_catalog` | `notes` | FRED gives the series no notes | 71,464 |
| `_categories` | `minor` | FRED files the series directly under a root child | 3,325 |
| `_categories` | `detail_1` ... `detail_7` | The path ends above the level | 140,798; 500,059; 592,506; 1,049,021; 1,052,219; 1,052,781; 1,052,781 |
| `_sources` | `source_link` | FRED omits it | 1,503 |
| `_fred_tags` | none | | |

- **`''` is never stored**: in the nullable free-text columns it reads as null; anywhere else `nulls_where_documented` refuses it and the table's build fails.
- **`9999-12-31` is FRED's own "still current"**, kept as given in `_releases.realtime_end`.
- **Text is stored untrimmed**: DFF's notes since 2025-01-07 start with a space.

## What a build guarantees

`just build fred` collects each table once, refuses a schema that drifted from its DDL, runs its checks on the frame and refuses an empty build before the write. A failed check raises an `AssertionError` that names it, with its first offending rows, and the previous rows stay. Any single bad series refuses the whole table. The five tables beside `series` share one set of check names: `series_found`, `unique_key`, `nulls_where_documented`, `effective_matches_period` and `rows_reconcile` (the build restated in DuckDB SQL over the same snapshot, full join, every column compared); `series` restates itself in four reconciles of its own.

| Check | Table | What it guards |
|---|---|---|
| `values_numeric` (raw) | `observations` | Every raw value but `.` is a number to the build's own polars cast, so no malformed value becomes a null read as a withdrawal ([patterns](../../../dev/clean-table-patterns.md#checks)) |
| `vintages_or_none` (raw) | `observations` | In the current landing of `raw.fred.series.series`, a series' rows all have a `realtime_start` or none do: `as_at_basis` and the as-of label join take a series whole |
| `versions_contiguous` (raw) | `observations` | Each metadata version starts the day after the previous one ends, the last ends `9999-12-31`: a gap would keep the previous units |
| `unique_key` | all seven | One row per key |
| `labels_found` | `observations` | Only `value` is null (a vintage without a metadata version, or a series without metadata, would leave a label null) and `as_at_basis` is one of its three values |
| `effective_matches_period` | `observations` | Refuses twice: a series with more than one `frequency_short` over its metadata versions (the `frequency` text may change: Z.1's "Quarterly" became "Quarterly, End of Period" on 2026-01-09), then any row where `dd_effective_date <> date` or `date` is not the series' period label: day 1 of a month `_PERIOD_MONTHS` lists for its code, any day for `D`, `W`, `BW`, and the last day of a month for a series any version of which is `Annual, Fiscal Year`. An unlisted code (or none) fails |
| `as_at_not_after_snapshot` | `observations` | `dd_as_at_date` is no later than the commit time of the raw snapshot read: the lake cannot hold a value before it is published, so a later one is a misread vintage or zone. Not checked against `dd_sourced_at`, which a resumed run keeps from its start |
| `rows_reconcile` | `observations` | The build's keys are those of raw's value versions, each once, restated in DuckDB SQL |
| `values_reconcile` | `observations` | Each `latest` value is raw's last published value of its date, ranked in DuckDB SQL as the build ranks (vintage in Chicago, or raw `dd_as_at_date` where none, then `dd_sourced_at`): a second formulation, so a rule the build gets wrong is not checked against itself |
| `catalog_found` | `series` | Each series has exactly one catalog `release_series` row, the source of `group_popularity`: scrape the catalog first |
| `nulls_where_documented` | `series` | Nulls only in `last_publication` and `notes`; `last_publication` null exactly where `publications = 0`; no `''`; `as_at_basis` and `publication_periodicity` in their `Literal`s |
| `effective_matches_period` | `series` | `dd_effective_date` is no earlier than `last_date` |
| `lineage_reconcile` | `series` | Each series' lineage and `as_at_basis` restated from raw observations in SQL, and the series exactly raw's: an `observations` built before the latest scrape fails |
| `coverage_reconcile`, `publications_reconcile` | `series` | Coverage and cadence restated in SQL over `observations`; the cadence with `quantile_disc`, a second formulation of the build's rank-based median and the guard of its UTC-date shortcut |
| `labels_reconcile` | `series` | The labels are the current raw metadata version and the catalog `release_series` row |
| `series_found` | `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags` | Each series of `observations` has a row; the message names the scrape to run (`just scrape --from-scratch fred series <id>` for `_releases` and `_fred_tags`, `just scrape --from-scratch fred catalog` for the other three) |
| `scraped_exact` | `_catalog`, `_categories`, `_sources` | `scraped` is true exactly on the series of `observations` |
| `catalog_complete` | `_categories`, `_sources` | The series are exactly `release_series`': every catalog series is filed and has a source, and no row names an unlisted series |
| `release_agrees` | `_catalog`, `_sources` | Each scraped series' catalog release is its current `duckdata.raw.fred.series.release` row's: where the two disagree, `just scrape --from-scratch fred catalog` |
| `nulls_where_documented` | `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags` | Nulls only in the table's nullable set (above); no `''`. `_releases` also: both realtime ends null together, exactly on the series ALFRED does not hold, and `realtime_start <= realtime_end`. `_sources`: a null `source_name` is a source the catalog's `sources` lacks |
| `intervals_contiguous` | `_releases` | Over a series' dated rows in order, each starts the day after the previous one ends and the last ends `9999-12-31` |
| `one_current` | `_releases` | Exactly one current release row per series |
| `path_found` | `_categories` | `major` is never null and the levels are null only as a suffix: a category deeper than nine levels (a migration adding a column), a parent missing from `category_children` or a cycle fails by name |
| `groups_known` | `_fred_tags` | `group_id` is one of `cc`, `freq`, `gen`, `geo`, `geot`, `rls`, `seas`, `src`: a kind FRED adds fails by name |
| `one_licence` | `_fred_tags` | At most one `cc` tag per series, so a join to the licence never fans out (none is no stated licence: 24 Z.1 series) |
| `one_landing` | `_fred_tags` | A series' rows share one lineage: no stale tag of an earlier landing mixed in |
| `effective_matches_period` | `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags` | `dd_effective_date` is the UTC date of `dd_as_at_date` |
| `rows_reconcile` | `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags` | The table restated in SQL from raw at the same snapshot (for `_categories` a recursive walk of the tree): a rule the build gets wrong is not checked against itself |

## Querying the tables

Results quoted were read from the lake on 2026-12-10.

1. Today's values: `where latest`. FEDFUNDS for 2026-11-01 is 3.88.

```sql
select date, value
from duckdata.data.fred.series.observations
where series_id = 'FEDFUNDS' and latest
order by date;
```

2. A series as known on day D: per date, the latest version published on or before D. JTSJOL for 2015-04-01 read 5376 on 2015-06-15 and reads 5598 now, as [as_at_dates.md query 2](as_at_dates.md#queries) gives from raw (173 dates known that day). Rows of basis `first_vintage` and `last_modified` are dated by an upper bound, so an as-of query before that date misses them ([reading the rows](#reading-the-rows)).

```sql
select
    date,
    arg_max(value, dd_as_at_date) filter (where (dd_as_at_date at time zone 'America/Chicago')::date <= date '2015-06-15') as known_2015_06_15,
    arg_max(value, dd_as_at_date) filter (where latest) as known_now
from duckdata.data.fred.series.observations
where series_id = 'JTSJOL' and date between '2015-01-01' and '2015-04-01'
group by all
order by date;
```

3. Each series' current labels with its last value (4,904 rows). `latest` rows keep the labels of their own vintage, so today's labels come from `series`.

```sql
select s.series_id, s.title, s.units, s.frequency_short, s.publication_periodicity, o.date, o.value
from duckdata.data.fred.series.series as s
inner join duckdata.data.fred.series.observations as o
    on o.series_id = s.series_id and o.date = s.last_date and o.latest
order by s.series_id;
```

4. True first releases. `as_at_basis = 'vintage'` is not "first release": backfilled history stays `vintage` (145 PAYEMS dates from 1939 first appear at vintage 1961-11-03, as probed on 2026-12-04). [as_at_dates.md query 4](as_at_dates.md#queries) adapted: a date counts when it is later than every date first seen in an earlier vintage. FEDFUNDS: 360 dates, 1996-12-01 to 2026-11-01.

```sql
with first_seen as (
    select date, min(dd_as_at_date) as vintage
    from duckdata.data.fred.series.observations
    where series_id = 'FEDFUNDS' and as_at_basis <> 'last_modified'
    group by all
),

vintages as (
    select
        vintage,
        max(latest_date) over (order by vintage rows between unbounded preceding and 1 preceding) as latest_date_before
    from (select vintage, max(date) as latest_date from first_seen group by all)
)

select date, vintage as first_published
from first_seen inner join vintages using (vintage)
where date > latest_date_before
order by date;
```

5. Today's release and the licence. The release is the `current` row of `_releases` (one per series, so an inner join keeps every series); the licence is the `cc` row of `_fred_tags`, at most one, absent on 24 series, so join it `left` and on the group or rows multiply. FEDFUNDS: H.15 Selected Interest Rates (18), public domain; SP500: Standard & Poors (189), copyrighted: pre-approval required; BOGZ1FA463063605A: Z.1 (52), unstated.

```sql
select s.series_id, s.title, r.release_id, r.release_name, coalesce(t.name, 'unstated') as licence
from duckdata.data.fred.series.series as s
inner join duckdata.data.fred.series._releases as r on r.series_id = s.series_id and r.current
left join duckdata.data.fred.series._fred_tags as t on t.series_id = s.series_id and t.group_id = 'cc'
where s.series_id in ('FEDFUNDS', 'SP500', 'BOGZ1FA463063605A')
order by s.series_id;
```

6. Which release carried a series on day D: the row whose interval holds D (an older vintage takes the earliest row; a series ALFRED does not hold has its one undated row, which the `coalesce` keeps). FEDFUNDS on 2001-06-01: G.13 Selected Interest Rates (131), which carried it until 2002-02-03; H.15 (18) since 2002-02-04.

```sql
select series_id, release_id, release_name
from duckdata.data.fred.series._releases
where series_id = 'FEDFUNDS'
    and date '2001-06-01' between coalesce(realtime_start, date '0001-01-01') and coalesce(realtime_end, date '9999-12-31');
```

7. Series under a topic: filter a level, never `id` (only the leaf). A series filed twice (60 are) would repeat in a join, so select the series with `in`. 43 series lie under Money, Banking, & Finance / Interest Rates.

```sql
select s.series_id, s.title, s.publication_periodicity
from duckdata.data.fred.series.series as s
where s.series_id in (
    select series_id from duckdata.data.fred.series._categories
    where major = 'Money, Banking, & Finance' and minor = 'Interest Rates'
)
order by s.series_id;
```

8. Series by a FRED tag, filtered before the join: the 1,127 series tagged `discontinued` (all with `(DISCONTINUED)` in the title today). Match whole tag names.

```sql
select s.series_id, s.title, s.last_date
from duckdata.data.fred.series.series as s
where s.series_id in (
    select series_id from duckdata.data.fred.series._fred_tags
    where name = 'discontinued'
)
order by s.last_date desc, s.series_id;
```

9. The publication days behind `publication_periodicity`, and the 12 gaps between the last 13. FEDFUNDS' last 13 run from 2025-12-01 to 2026-12-01, gaps 28 to 33 days, lower median 30: `monthly`.

```sql
with days as (
    select distinct (dd_as_at_date at time zone 'America/Chicago')::date as day
    from duckdata.data.fred.series.observations
    where series_id = 'FEDFUNDS' and as_at_basis = 'vintage'
)

select day, day - lag(day) over (order by day) as gap_days
from days
order by day desc
limit 12;
```

10. A series' notes over time, which no clean table keeps: read raw. DFF has 4 versions, 2005-06-28 to `9999-12-31`. Raw `series` keeps every landing of a series, so read its current one: the rows of its last `dd_sourced_at`.

```sql
select realtime_start, realtime_end, notes
from duckdata.raw.fred.series.series
where id = 'DFF' and dd_sourced_at = (
    select max(dd_sourced_at) from duckdata.raw.fred.series.series where id = 'DFF')
order by realtime_start;
```

### Reading the rows

- **57 series are all `last_modified`** (8,925 rows), each stamped with the `Last-Modified` of a response: SP500, DJIA and 55 mortgage series ALFRED does not hold (40 `RCMFL`, 10 `CROAS`, 5 `CRTIN`). Those are upper bounds, so an as-of query for a day before the first scrape returns none of their rows.
- **As-at before the period:** 2,010 rows have a Chicago `dd_as_at_date` earlier than `date` (IORB 1,961, a rate announced ahead; VIXCLS 33, back-dated vintages: [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date); 16 rows of mortgage series). `date` can be in the future (IORB 2026-12-10, scraped the evening before). Never assume `dd_as_at_date >= date`.
- **`latest` rows mix labels.** On 2,828 of 4,904 series the `latest` rows carry more than one `units` or `seasonal_adjustment_short`: VIXCLS's 9,636 are 6,203 `Percent` (1990-01-02 to 2014-04-16) and 3,433 `Index`; IHLCHGUS has 3 `NSA` `Percent Change from Year Ago` among 1,026 `SA` `Percent Change from Feb 01, 2020`. Never group today's values by `units`.
- **A date FRED drops keeps `latest = true`**: raw keeps no `realtime_end`. Every dropped date seen so far was withdrawn by a `.` row (CSUSHPINSA above); a date dropped without one would keep a stale value.
- **`dd_sourced_at` can be earlier than `dd_as_at_date`**: a run, and a `--resume` of it, keeps its start for values downloaded later. 0 such rows in `observations` today; not asserted. In the metadata siblings it is common, as a run's responses carry `Last-Modified` stamps up to hours after its start (the series run started 02:06:29Z, its last response is stamped 2026-12-10 05:34Z): 4,982 `_releases` and 70,440 `_fred_tags` rows, and every row of `_catalog`, `_categories` and `_sources`.
- **`series.last_date` can be in the future** (IORB 2026-12-10), and `dd_effective_date` later than `last_date` where the last date's latest value was withdrawn (5 series).
- **`observation_start` and `observation_end` are FRED's** and drift from `first_date` and `last_date` as FRED trims licence-windowed history (5 series differ today).
- **A rename or new notes is a new `_releases` row** for the same `release_id`: count releases with `count(distinct release_id)`, and take today's with `current`, never with `realtime_end = '9999-12-31'` (it misses the 57 undated series).
- **`_catalog`, `_categories`, `_sources` and `_fred_tags` are today's only**: FRED keeps no history of a filing, a source or a tag, so an as-of query finds nothing earlier than the scrape. Only `_releases` has realtime intervals.
- **Semiannual and fiscal-year rules are untested live**: the lake holds `A`, `Q`, `M`, `W` and `D` series and no `Annual, Fiscal Year` one, so those rules are covered by the test seeds alone.
- **No row order** is promised: `order by` when order matters.

## Running and rebuilding

- Order: `just migrate`, `just scrape --from-scratch fred catalog` (once, and again after adding a series), `just scrape --from-scratch fred series`, then `just build fred` (`series.observations`, then `series.series`, `series._releases`, `series._catalog`, `series._categories`, `series._sources`, `series._fred_tags`, whatever order they are named in; `just build fred series._releases` for one).
- To bring the values up to date: `just scrape --if-changed fred series && just build fred`. It crawls the series whose `last_updated` FRED lists differently, and does not see a title, note, popularity or tag that changed without it ([change detection](../../../dev/ARCHITECTURE.md#change-detection)).
- A build reads and replaces files of the lake, so they must be on this machine: `just pull raw fred && just pull clean fred series`.
- Each build writes each table whole as a new DuckLake snapshot, also when nothing changed: about 57 MB a build for `observations` (4 files, 56,606,138 bytes on 2026-12-10), and about 20 MB for the six metadata tables (12.7 MB of it `_catalog`).
- A table that fails is logged and keeps its previous rows; the others still run. If `observations` fails, the metadata tables still run from the previous `observations`, and `series` fails `lineage_reconcile` once raw has moved.
- **Known failures and remedies:**
  - `as_at_not_after_snapshot` could fail for a few hours if FRED stamped an evening Central-time release with the next day's vintage: it passes after 06:00 UTC (05:00 under daylight saving time). 0 rows today.
  - `catalog_found` (`series`) and `series_found` (`_catalog`, `_categories`, `_sources`) fail for a series the catalog crawl does not list, and `release_agrees` (`_catalog`, `_sources`) for one it lists on another release: `just scrape --from-scratch fred catalog`, then `just build fred`.
  - `path_found` fails if FRED's tree grows past nine levels: that needs a migration adding a level column.

## Deliberately not done

- **A latest-only grain**: it drops every as-of query.
- **A period-end or recomputed `dd_effective_date`**: it invents dates FRED never states.
- **A `status` column**: it would equal the null pattern of `value`.
- **An `in_alfred` boolean**: `as_at_basis` subsumes it.
- **Banding the `observations` build by `series_id`**: one collect is 5.0 GB peak RSS at 4,904 series; band only if more series demand it.
- **FRED's `realtime_end` on observations**: raw does not store it and it derives from the next row's start ([as_at_dates.md](as_at_dates.md#how-a-row-reads)); storing it would need a raw change.
- **The history of a series' labels and notes**: no table holds it. Units and the SA code per vintage are on `observations` and today's notes in `series.notes`; the rest stays in `duckdata.raw.fred.series.series` (string dates; [query 10](#querying-the-tables)). Not in `duckdata.data`: title history (3,850 series changed title, 1,975 beyond case and `(DISCONTINUED)`), frequency wording (2,743) and notes rewrites (3,576, 3,111 of them Z.1). A `_versions` table would be `raw.fred.series.series` retyped: its interval merge collapses 2 of 20,959 raw rows.
- **The last 13 publication days as a list**: recency is `last_publication`; the days are [query 9](#querying-the-tables).
- **A licence column on `series`**: the `cc` row of `_fred_tags`, no row meaning unstated ([query 5](#querying-the-tables)).
- **Today's release on the series row**: the `current` row of `_releases`.
- **A category path as a list**: the level columns hold it.
- **A release's `press_release` flag**: constant per release (0 of 39 releases vary) and its meaning unverified; it stays in `duckdata.raw.fred.series.release` and `duckdata.raw.fred.catalog.releases`.
- **`_sources.release_id` and source notes**: the release depends on the series alone and is `_catalog`'s and `_releases`' fact; source notes are null on 4,904 of 4,904 scraped rows (`duckdata.raw.fred.catalog.sources.notes` by `source_id`).
- **Tag `notes`, `created` and `popularity`**: they describe the tag or change daily; they stay in `duckdata.raw.fred.series.tags`.
- **Catalog release notes and links beyond each series' own release rows**: in `duckdata.raw.fred.catalog.releases`.
- **Filling `dd_tags`**: always `[]`. The table is rebuilt whole, so **a tag written into `series` by hand is erased by the next build**; tags of our own need a tag source the build joins.

## Reference figures a correct build reproduces

Of the lake on 2026-12-10 (snapshot 3342, 4,904 series, scraped 2026-12-10); `_catalog`, `_categories` and `_sources` of the 2026-12-18 crawl. Figures to re-check after a change, not checks: the next scrape moves them, so re-date them when re-measured.

| # | Figure | Query | Value |
|---:|---|---|---|
| 1 | Rows / `latest` / null `value` / null and `latest` | `select count(*), count(*) filter (where latest), count(*) filter (where value is null), count(*) filter (where latest and value is null) from duckdata.data.fred.series.observations` | 9,697,465 / 1,209,505 / 57,940 / 55,317 |
| 2 | `as_at_basis` | `group by as_at_basis` | `vintage` 8,727,211; `first_vintage` 961,329; `last_modified` 8,925 |
| 3 | `rows_reconcile`, `values_reconcile` differences | the checks, at snapshot 3342 | 0; 0 |
| 4 | `dd_effective_date <> date` | `count(*) filter (...)` | 0 |
| 5 | `M`, `Q` and `A` rows with `day(date) <> 1` | join `series` on `series_id` | 0 of 1,530,085; 0 of 1,106,165; 0 of 248,956 |
| 6 | `dd_as_at_date > dd_sourced_at` in `observations` (holds, not checked) | `count(*) filter (...)` | 0 |
| 7 | Chicago `dd_as_at_date` before `date` | `(dd_as_at_date at time zone 'America/Chicago')::date < date` | 2,010 (IORB 1,961, VIXCLS 33) |
| 8 | HHMSDODNS 1945-10-01 | first and `latest` rows | 18.71 "Billions of Dollars" at 2015-09-18 05:00 UTC; 18706 "Millions of U.S. Dollars" at 2026-01-09 06:00 UTC |
| 9 | JTSJOL as of 2015-06-15 | query 2 | 2015-04-01 5376 (5598 now), as [as_at_dates.md query 2](as_at_dates.md#queries) |
| 10 | Span and lineage of `observations` | `min(date)`, `max(date)`, `min(dd_as_at_date)`, `max(dd_sourced_at)` | 1853-01-01 to 2026-12-10; 1996-12-03 06:00Z; 2026-12-10 02:06:29Z |
| 11 | Metadata rows | `count(*)` of each; `where scraped` | `series` 4,904; `_releases` 5,005; `_catalog` 853,620, 4,904 scraped; `_categories` 1,052,783, 4,964 scraped; `_sources` 949,697, 4,904 scraped; `_fred_tags` 70,440 |
| 12 | `series` | `sum(publications)`; `as_at_basis` | 249,861; `vintage` 4,611, `first_vintage` 236, `last_modified` 57 |
| 13 | `publication_periodicity` | `group by publication_periodicity` | quarterly 3,110, annual 1,023, none 369, weekly 246, semiannual 60, monthly 38, daily 34, biweekly 21, multiyear 3 |
| 14 | Coverage against lineage and FRED | `dd_effective_date <> last_date`; `first_date <> observation_start or last_date <> observation_end` | 5; 5 |
| 15 | `_releases` | series with 1 and 2 rows; `current` rows; null `realtime_start`; distinct `release_id` | 4,803 and 101; 4,904; 57; 39 |
| 16 | `_categories` `where scraped` | series in 1 and 2 categories; distinct `id`; distinct `major`; null `detail_1`, `detail_2`, `detail_3` | 4,844 and 60; 75; 8; 3,769, 4,759, 4,964 |
| 17 | `_sources` `where scraped` | distinct `source_id`; distinct `dd_as_at_date`; series with more than one source | 22; 47; 0 |
| 18 | `_fred_tags` | distinct `group_id`; tags per series; licence (query 5's `coalesce` grouped) | 8; 5 to 22; public domain: citation requested 4,735, copyrighted: citation required 119, copyrighted: pre-approval required 26, unstated 24 |
| 19 | DFF publications | `publications` against distinct vintage dates | 5,181 of 5,182 |

Cost, 2026-12-10, read-only (no write): `series.observations` built in 5.2 s and checked by 8.6 s at 5.0 GB peak RSS (4,985,684 KB); the six metadata tables build and check in one process at up to about 6 GB peak RSS, set by `_catalog` (built and checked alone in 13.1 s at 5.39 GB, 2026-12-19).
