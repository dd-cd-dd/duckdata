# FRED series clean tables: how they are derived

Why `duckdata.data.fred.series` is six tables, the rules that turn the raw series and catalog tables into them, how to query and join them without double counting, what was left out and the figures a correct build reproduces. Every column is in the [clean data dictionary](series_clean_data_dictionary.md); where the raw vintages come from, and where they are not publication dates, in [as_at_dates.md](as_at_dates.md). The builds are `dd_clean/fred/` ([`_series.py`](../../../../packages/dd_clean/src/dd_clean/fred/_series.py) for `observations`; [`_meta_series.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_series.py), [`_meta_releases.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_releases.py), [`_meta_categories.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_categories.py), [`_meta_sources.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_sources.py) and [`_meta_fred_tags.py`](../../../../packages/dd_clean/src/dd_clean/fred/_meta_fred_tags.py) for the five metadata tables), the DDL and comments [V18](../../../../incubator/V18__data_fred_series.sql) and [V19](../../../../incubator/V19__data_fred_series_metadata.sql); the patterns they share with every clean table, used and rejected, with their measurements, are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md). Each table is built from one lake snapshot and replaced whole. Figures are of the lake on 2026-12-09 (snapshot 3100), the five metadata tables built read-only from it: 4,904 series, the default `dd_scrape.fred.included` (its test series and every series directly about mortgages; 3,606 are Z.1 `BOGZ1` series), from FRED's pulls of 2026-12-06 (the catalog crawl started 21:23:24Z, the series pull 23:05:50Z), with annual (`A`, 2,383), quarterly (`Q`, 2,171), weekly (`W`, 173), monthly (`M`, 135) and daily (`D`, 42) frequencies. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

| Table | Analyst question | Key | Raw that feeds it | Rows, 2026-12-09 |
|---|---|---|---|---:|
| `duckdata.data.fred.series.observations` | A series' values, today or as known on any day | (`series_id`, `date`, `dd_as_at_date`) | `duckdata.raw.fred.series.observations`, labelled from `duckdata.raw.fred.series.series` | 9,697,373 |
| `duckdata.data.fred.series._series` | What a series is, what it covers, how often new values land | `series_id` | `observations` above, the current `duckdata.raw.fred.series.series` row, `duckdata.raw.fred.catalog.release_series` (`group_popularity`) | 4,904 |
| `duckdata.data.fred.series._releases` | Which release carried a series, today and before | (`series_id`, `realtime_start`) | `duckdata.raw.fred.series.release` | 5,005 |
| `duckdata.data.fred.series._categories` | Where FRED files a series in its category tree | (`series_id`, `id`) | `duckdata.raw.fred.catalog.category_series`, `category_children` | 4,964 |
| `duckdata.data.fred.series._sources` | Who publishes a series | (`series_id`, `source_id`) | The current `duckdata.raw.fred.series.release` row, `duckdata.raw.fred.catalog.source_releases`, `sources` | 4,904 |
| `duckdata.data.fred.series._fred_tags` | FRED's own tags of a series: place, source, topic, licence | (`series_id`, `name`) | `duckdata.raw.fred.series.tags` | 70,440 |

Every table starts with `series_id`, the join to every other; the five metadata tables hold exactly the series of `observations` at the snapshot they were built from (each restricts its raw rows to them), so a half-fetched series is in none of them.

## Lineage: dated by the data, not the API

The raw tables date a row by the API: their `dd_as_at_date` is the `Last-Modified` of the response that carried it. `observations` dates a value by the data. The whole change is in `dd_as_at_date`, which becomes the value's publication date: its ALFRED vintage (`realtime_start`, a US Central calendar date) at 00:00 America/Chicago, stored as UTC (06:00, or 05:00 under daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` gives the vintage back. `dd_effective_date` does not change: it is FRED's `date`, the period label, exactly as raw already held it, with no period start or end imposed on a daily, weekly or biweekly date. `dd_sourced_at` is carried from raw: the dd-scrape run that downloaded the value, never the build's clock. The model is in [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage).

`as_at_basis` says what `dd_as_at_date` is on each row:

| `as_at_basis` | `dd_as_at_date` | Read it as | Rows (series), 2026-12-09 | Raw case |
|---|---|---|---:|---|
| `vintage` | The ALFRED vintage the value was published in | Its publication date (but see backfills below) | 8,727,115 (4,611) | [How a row reads](as_at_dates.md#how-a-row-reads) |
| `first_vintage` | The series' earliest ALFRED vintage, the day ALFRED began to track it | An upper bound: published no later than this | 961,329 (4,847) | [Observation older than ALFRED's tracking](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |
| `last_modified` | FRED's `Last-Modified` of the pull, as raw held it (SP500, DJIA and 55 more) | An upper bound: published no later than the pull saw it | 8,929 (57) | [Series ALFRED does not hold](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |

The metadata tables follow two rules ([ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#clean-tables)):

- **`_series` aggregates `observations`**: each lineage column is the max over the series' rows there, so `dd_as_at_date` is its latest publication, `dd_effective_date` the last period FRED dates (equal to `last_date` on 4,899 of 4,904 series; later where the last date's latest value was withdrawn) and `dd_sourced_at` the last run that downloaded one of its values. Its `as_at_basis` is `vintage` where the series has a publication (4,611), else `first_vintage` (236), else `last_modified` (57). Metadata, tag and catalog pulls are labels and move none of the three.
- **The four siblings carry the raw fact row each of their rows states**: the release row (`_releases`), the `category_series` filing (`_categories`), the tag row (`_fred_tags`); `_sources` joins two fact rows (series to release, release to source) and takes the later of each lineage column over the two. A joined name (`category_children`, `sources`) contributes none. Their `dd_as_at_date` is a metadata or catalog response's `Last-Modified`, never a vintage, and their `dd_effective_date` its UTC date, the rule for a row with no period. Copying `_series`' lineage onto them was rejected: `_series.dd_as_at_date` is before 2025 on 1,292 series, which would date facts first seen in the 2026-12 pulls years early.

## Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| `observations` grain | **Every published version of every value**: key (`series_id`, `date`, `dd_as_at_date`). 9,697,373 rows for 1,209,417 values | "As-at = publication date" means something only per version: a latest-only table would date each value by its latest revision, and drop every as-of query |
| Today's values | **`latest`, the one filter**: true on the greatest `dd_as_at_date` of each (`series_id`, `date`) | Without it every reader writes `arg_max(value, dd_as_at_date) ... group by`, and a query that forgets double counts revisions. Never tied: the key holds |
| `dd_as_at_date` | **The vintage at 00:00 America/Chicago, stored as UTC** | ALFRED vintages are US Central dates ([as_at_dates.md](as_at_dates.md#alfred-is-where-vintages-live)), so the Chicago date of the column is the vintage. Rejected: midnight UTC (the previous Chicago day), `last_updated` (the series', not the value's), `dd_sourced_at` (our clock) and the observation date ([patterns](../../../dev/clean-table-patterns.md)) |
| No vintage (SP500, DJIA, 57 series in all) | **FRED's `Last-Modified` of the pull**, as raw held it | The only date FRED states for those values; `as_at_basis = 'last_modified'` marks it |
| `as_at_basis` | **A `Literal` of three values** (above), chosen over an `in_alfred` boolean | It subsumes `in_alfred` (`as_at_basis <> 'last_modified'`) and also marks `first_vintage`, a bound rather than a publication date |
| `dd_effective_date` | **`= date`**, FRED's own period label | FRED's label, the project's day-1 convention for month, quarter, half and year, and weekly labels contradict their own dates (42 of the 61 "Ending Thursday" series were dated Fridays until a later re-dating, from a probe, not in the lake: unverified here), so no start or end derives from them ([patterns](../../../dev/clean-table-patterns.md)). "Series-appropriate" is asserted by `effective_matches_period`, not recomputed. Exception: an `Annual, Fiscal Year` series is dated at its fiscal year's last day (FYFSD 1976-06-30, 2025-09-30, in the test seed), not its start |
| Labels | **`units` and `seasonal_adjustment_short` as of the row's vintage**: the metadata version in force then, by an as-of join on its start; a series' earliest version also covers older vintages (DFEDTARU has 1,327 distinct vintages, 1,933 rows, before its first version) | Today's label on an old vintage mislabels it: HHMSDODNS 1945-10-01 is 18.71 in "Billions of Dollars" at vintage 2015-09-18 and 18706 in "Millions of U.S. Dollars" today |
| `value` | **`double`, null exactly where FRED sent `.`**; those rows are kept | A withdrawal is a revision like any other (GDP 1946-01-01 has read `199.7`, `.`, `210.4` and `.`: [as_at_dates.md](as_at_dates.md#how-a-row-reads)): 57,940 rows, 55,317 of them `latest` |
| Raw duplicates | **Raw rows of one key collapse to the last sourced** | A value FRED changed without a new vintage is a second raw row; a tie survives for `unique_key` to refuse |
| No `frequency_short` in `observations` | **It is in `_series`** | A series has one; a column per value would repeat it 9,697,373 times |
| Write | **Each table replaced whole in one transaction**, every read (the checks' included) pinned to one lake snapshot | A fetch landing mid-build cannot make the checks' raw disagree with the build's; a failure keeps the previous rows |
| Metadata shape | **Five flat tables, each one grain, keyed `series_id` first**; the one list column is `_series.dd_tags` | One wide row per series with its histories as `LIST<STRUCT>` columns (the former `meta`) made every question about a release, a category or a tag an `unnest`, hid the grain of each list, and repeated today's release and licence beside their histories. Flat, a filter on a category level or a tag is a `where`, each table has a key `unique_key` holds, and each fact has one home ([patterns](../../../dev/clean-table-patterns.md#shape)) |
| No fact in two tables | **Today's release is the `current` row of `_releases`; the licence is the `cc` row of `_fred_tags`**, not columns of `_series` | With flat tables each is one join, and a duplicate column can disagree with its home. No `cc` row means FRED states no licence (24 series) |
| `_releases.current` | **A boolean, true on exactly one row per series** | `realtime_end = '9999-12-31'` finds only 4,847 of 4,904 series: the 57 ALFRED does not hold have one row with a null interval, which is still today's |
| Cadence names | **`publications`, `last_publication`, `publication_periodicity`** | "Release" is FRED's release entity, the subject of `_releases`: `publications` equals the series' row count in `_releases` on only 74 of 4,904 series |
| `last_publication` | **The last publication day, null exactly where `publications = 0`** (293 series) | The recency scalar; a plain date, where `dd_as_at_date::date` is off by a day in a session that is not UTC |
| `_series` rows | **One per `series_id` of `observations`**: the series downloaded and cleaned, not the catalog's 853,468 | The question is "everything we know about the series we hold"; `lineage_reconcile` requires the ids to be exactly raw's |
| `_series` labels | **From the per-series pull; from the catalog only `group_popularity`** (and `_categories`, `_sources`) | The same item from the catalog is staler: the crawl's `observation_end` differs from the series pull's for 4 of 4,904 series |
| `group_popularity` | **Joined on `series_id` alone** | A series attribute FRED repeats in every listing: `category_series` and `release_series` agree on 1,052,631 of 1,052,631 rows, so the release it was listed under cannot make it another release's |
| Coverage | **`first_date`, `last_date`, `latest_values` from the series' `latest` non-null values**, and FRED's `observation_start` and `observation_end` beside them | Equal on 4,899 of 4,904 (1 `first_date`, 4 `last_date` differ); they drift apart as FRED trims licence-windowed history the insert-only raw keeps |
| Publication cadence | **`publications`, `last_publication` and `publication_periodicity`** ([below](#publication-cadence)) | "Periodicity of recent publications" from the data, not FRED's `frequency` text |
| Category path | **Nine level columns, `major`, `minor`, `detail_1` to `detail_7`**, null below the leaf | Sized to FRED's whole tree (5,201 categories, the deepest path 9 names), so no pull can break the schema; 52% of the catalog's series (446,501 of 853,468) are filed at depth 5 or more, so four columns would refuse any state or metro series. Today `detail_3` to `detail_7` are null on all 4,964 rows |
| `_categories.id` | **The category's id under the bare name `id`** | The one bare id; every other entity id is `<entity>_id` |
| Category names | **As FRED sends them**, untrimmed | They join back to `category_children.name` unchanged; 4 of 5,201 names end in a space, none on a held path |
| `''` | **Read as null in a nullable free-text column** (`_series.notes`, `release_link`, `release_notes`, `source_link`), refused in every other text column | FRED does send `''` for "none" (43,926 raw tag `notes`); 0 such values today in the four columns |
| `_sources` grain | **The sources of the series' current release**, each lineage column the later of the release row's and the `source_releases` row's | FRED files a source per release, not per series, so a release's co-sources are all the series'; the release row is the later half on 2,094 of 4,904 rows |
| `_fred_tags` | **Every group FRED sends, (`group_id`, `name`) as sent**; key (`series_id`, `name`) | FRED's tag set whole; `group_id` is a function of `name`. `one_licence` lives here, the licence's one home |
| Tags of our own | **`_series.dd_tags`, always `[]`** | A placeholder; it needs a source the build joins (see [deliberately not done](#deliberately-not-done)) |
| Inlining | **Off for the schema, set in V19 before the creates** | `dd_flock` cannot publish an inlined `LIST` column (`dd_tags`) ([lake-patterns.md](../../../dev/lake-patterns.md#constraints-and-schema)) |

## Which raw row lands where

Every raw observation is one `observations` row: 9,697,373 raw rows give 9,697,373 clean rows on 2026-12-09. The duplicate collapse (keep the greatest `dd_sourced_at` per key) never fires live: raw holds 0 duplicate (`series_id`, `date`, `realtime_start`); only the PAYEMS test seed exercises it. Raw `series` rows are labels: the version in force at a vintage lands in `observations` as `units` and `seasonal_adjustment_short`, the current one in `_series`. Each raw `release` row of a held series is one `_releases` row, each `tags` row one `_fred_tags` row, each catalog `category_series` filing one `_categories` row; the current release row joined to each of its `source_releases` rows is one `_sources` row. The earlier versions of a series' labels and notes land in no clean table ([deliberately not done](#deliberately-not-done)).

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
| `_series` labels | The current metadata version (`realtime_end` `9999-12-31`, or null where ALFRED holds none); `observation_start`, `observation_end` parsed to dates, `last_updated` to UTC; `notes` with `''` as null |
| `first_date`, `last_date`, `latest_values` | Min, max and count of `date` over the series' `latest` rows with a non-null `value` |
| `publications`, `last_publication`, `publication_periodicity` | [Publication cadence](#publication-cadence) |
| `_series.as_at_basis` and lineage | Max of each lineage column over the series' `observations` rows; `as_at_basis` `vintage` where `publications > 0`, else `first_vintage` where any row is, else `last_modified` |
| `_releases` | One row per raw release row: `realtime_start`, `realtime_end` parsed to dates; `current` where `realtime_end` is `9999-12-31` or null; `release_id`, `release_name` raw's `id`, `name`; `release_link`, `release_notes` with `''` as null; lineage carried |
| `_categories` | One row per filing: `id` is its `category_id`; `major` to `detail_7` the names on the path from the root's child down to it, walked top-down through `category_children` one bounded join per level; lineage carried from the filing |
| `_sources` | The current release row joined to `source_releases` on the release id, then left-joined to `sources` for `source_name` and `source_link` (`''` as null); lineage the later of the release row's and the `source_releases` row's |
| `_fred_tags` | `series_id`, `group_id`, `name` carried; the tag's own `notes`, `created` and `popularity` not read; lineage carried |

## Publication cadence

A publication is a distinct America/Chicago date of a series' `as_at_basis = 'vintage'` rows. `publications` counts them; `last_publication` is the latest; `publication_periodicity` bands the lower median of the gaps in days between the last 13 (`daily` up to 3 days, `weekly` 10, `biweekly` 20, `monthly` 45, `quarterly` 135, `semiannual` 250, `annual` 450, `multiyear` past that, `none` under two publications). "Recent" means the series' own last 13 publications: a definition, not a cap, as every publication stays in `observations`, and relative to its own last one, so a discontinued series is measured over its final ones. The days themselves are a query on `observations` ([query 9](#querying-the-tables)).

- **Publication cadence, not observation frequency.** The Indeed series (IHLCHGUS, IHLIDXUS, IHLIDXUSCA) are `frequency_short` `D` but `weekly`; 1,033 annual series read `quarterly` (996 of them Z.1, revised with each quarterly release) and 65 monthly series `weekly` (18 of them H.8 bank loan series). Read `frequency_short` for the spacing of dates, `publication_periodicity` for how often new values land.
- **`daily` covers business-day publications** (gaps of 1 and 3, median 1) as well as 7-day ones.
- **The first vintage date is not a publication**, since it is when ALFRED began to track the series: DFF has 5,179 vintage dates and `publications` = 5,178. A series with two vintages has `publications` 1 and `none`; one with a single vintage, or none (SP500, DJIA), has 0, a null `last_publication` and `none` (293 series have 0, 369 read `none`).
- **A discontinued series keeps its last cadence.** IHLCHGUS last published on 2022-12-01 and still reads `weekly`: pair the column with `last_publication`.
- **Backfills count as publications**: a date FRED added old values on is a vintage like any other.
- Live, 2026-12-09: `quarterly` 3,110, `annual` 1,023, `none` 369, `weekly` 246, `semiannual` 60, `monthly` 38, `daily` 34, `biweekly` 21, `multiyear` 3.

## Null policy

- **`observations`**: only `value` is nullable: 57,940 rows, exactly raw's `.` rows. A null is a holiday, a period never published, or a value FRED withdrew (CSUSHPINSA 1975-01 to 1986-12: 144 `latest` rows, all null since vintage 2018-01-30). Nothing is filled or imputed.
- **The metadata tables**: a column is nullable only where FRED states nothing, and each module exports the set (`SERIES_NULLABLE` and so on) that `nulls_where_documented` holds the frame to. Live nulls:

| Table | Nullable column | Null when | Null rows, 2026-12-09 |
|---|---|---|---:|
| `_series` | `last_publication` | `publications = 0` | 293 |
| `_series` | `notes` | FRED gives the series no notes | 12 |
| `_releases` | `realtime_start`, `realtime_end` | Both, on the one row of a series ALFRED does not hold (its observations all `last_modified`) | 57 |
| `_releases` | `release_link` | FRED omits it | 5 |
| `_releases` | `release_notes` | FRED omits them | 220 |
| `_categories` | `minor` | FRED files the series directly under a root child | 0 |
| `_categories` | `detail_1` ... `detail_7` | The path ends above the level | 3,769; 4,759; then 4,964 each |
| `_sources` | `source_link` | FRED omits it | 0 |
| `_fred_tags` | none | | |

- **`''` is never stored**: in the four nullable free-text columns it reads as null; anywhere else `nulls_where_documented` refuses it and the table's build fails.
- **`9999-12-31` is FRED's own "still current"**, kept as given in `_releases.realtime_end`.
- **Text is stored untrimmed**: DFF's notes since 2025-01-07 start with a space.

## What a build guarantees

`dd-clean fred build` collects each table once, refuses a schema that drifted from its DDL, runs its checks on the frame and refuses an empty build before the write. A failed check raises an `AssertionError` that names it, with its first offending rows, and the previous rows stay. Any single bad series refuses the whole table. The four tables beside `_series` share one set of check names: `series_found`, `unique_key`, `nulls_where_documented`, `effective_matches_period` and `rows_reconcile` (the build restated in DuckDB SQL over the same snapshot, full join, every column compared); `_series` restates itself in four reconciles of its own.

| Check | Table | What it guards |
|---|---|---|
| `values_numeric` (raw) | `observations` | Every raw value but `.` is a number to the build's own polars cast, so no malformed value becomes a null read as a withdrawal ([patterns](../../../dev/clean-table-patterns.md#checks)) |
| `vintages_or_none` (raw) | `observations` | In both `raw.fred.series.observations` and `series`, a series' rows all have a `realtime_start` or none do: `as_at_basis` and the as-of label join take a series whole |
| `versions_contiguous` (raw) | `observations` | Each metadata version starts the day after the previous one ends, the last ends `9999-12-31`: a gap would keep the previous units |
| `unique_key` | all six | One row per key |
| `labels_found` | `observations` | Only `value` is null (a vintage without a metadata version, or a series without metadata, would leave a label null) and `as_at_basis` is one of its three values |
| `effective_matches_period` | `observations` | Refuses twice: a series with more than one `frequency_short` over its metadata versions (the `frequency` text may change: Z.1's "Quarterly" became "Quarterly, End of Period" on 2026-01-09), then any row where `dd_effective_date <> date` or `date` is not the series' period label: day 1 of a month `_PERIOD_MONTHS` lists for its code, any day for `D`, `W`, `BW`, and the last day of a month for a series any version of which is `Annual, Fiscal Year`. An unlisted code (or none) fails |
| `as_at_not_after_snapshot` | `observations` | `dd_as_at_date` is no later than the commit time of the raw snapshot read: the lake cannot hold a value before it is published, so a later one is a misread vintage or zone. Not checked against `dd_sourced_at`, which a resumed run keeps from its start |
| `rows_reconcile` | `observations` | The build's keys are raw's, each once, restated in DuckDB SQL |
| `values_reconcile` | `observations` | Each `latest` value is raw's last published value of its date, ranked in DuckDB SQL as the build ranks (vintage in Chicago, or raw `dd_as_at_date` where none, then `dd_sourced_at`): a second formulation, so a rule the build gets wrong is not checked against itself |
| `catalog_found` | `_series` | Each series has exactly one catalog `release_series` row, the source of `group_popularity`: fetch the catalog first |
| `nulls_where_documented` | `_series` | Nulls only in `last_publication` and `notes`; `last_publication` null exactly where `publications = 0`; no `''`; `as_at_basis` and `publication_periodicity` in their `Literal`s |
| `effective_matches_period` | `_series` | `dd_effective_date` is no earlier than `last_date` |
| `lineage_reconcile` | `_series` | Each series' lineage and `as_at_basis` restated from raw observations in SQL, and the series exactly raw's: an `observations` built before the latest fetch fails |
| `coverage_reconcile`, `publications_reconcile` | `_series` | Coverage and cadence restated in SQL over `observations`; the cadence with `quantile_disc`, a second formulation of the build's rank-based median and the guard of its UTC-date shortcut |
| `labels_reconcile` | `_series` | The labels are the current raw metadata version and the catalog `release_series` row |
| `series_found` | `_releases`, `_categories`, `_sources`, `_fred_tags` | Each series of `observations` has a row; the message names the fetch to run (`dd-scrape fred series fetch` for `_releases` and `_fred_tags`, `dd-scrape fred catalog fetch` for `_categories` and `_sources`) |
| `nulls_where_documented` | `_releases`, `_categories`, `_sources`, `_fred_tags` | Nulls only in the table's nullable set (above); no `''`. `_releases` also: both realtime ends null together, exactly on the series ALFRED does not hold, and `realtime_start <= realtime_end`. `_sources`: a null `source_name` is a source the catalog's `sources` lacks |
| `intervals_contiguous` | `_releases` | Over a series' dated rows in order, each starts the day after the previous one ends and the last ends `9999-12-31` |
| `one_current` | `_releases`, `_sources` | Exactly one current release row per series: with two, `_sources` would pass the sources of both releases off as co-sources |
| `path_found` | `_categories` | `major` is never null and the levels are null only as a suffix: a category deeper than nine levels (a migration adding a column), a parent missing from `category_children` or a cycle fails by name |
| `groups_known` | `_fred_tags` | `group_id` is one of `cc`, `freq`, `gen`, `geo`, `geot`, `rls`, `seas`, `src`: a kind FRED adds fails by name |
| `one_licence` | `_fred_tags` | At most one `cc` tag per series, so a join to the licence never fans out (none is no stated licence: 24 Z.1 series) |
| `one_pull` | `_fred_tags` | A series' rows share one lineage: no stale tag of an earlier pull mixed in |
| `effective_matches_period` | `_releases`, `_categories`, `_sources`, `_fred_tags` | `dd_effective_date` is the UTC date of `dd_as_at_date` |
| `rows_reconcile` | `_releases`, `_categories`, `_sources`, `_fred_tags` | The table restated in SQL from raw at the same snapshot (for `_categories` a recursive walk of the tree): a rule the build gets wrong is not checked against itself |

## Querying the tables

Results quoted were read from the lake on 2026-12-09, the metadata tables as built from it.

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

3. Each series' current labels with its last value (4,904 rows). `latest` rows keep the labels of their own vintage, so today's labels come from `_series`.

```sql
select s.series_id, s.title, s.units, s.frequency_short, s.publication_periodicity, o.date, o.value
from duckdata.data.fred.series._series as s
inner join duckdata.data.fred.series.observations as o
    on o.series_id = s.series_id and o.date = s.last_date and o.latest
order by s.series_id;
```

4. True first releases. `as_at_basis = 'vintage'` is not "first release": backfilled history stays `vintage` (145 PAYEMS dates from 1939 first appear at vintage 1961-11-03, from the 2026-12-04 pull). [as_at_dates.md query 4](as_at_dates.md#queries) adapted: a date counts when it is later than every date first seen in an earlier vintage. FEDFUNDS: 360 dates, 1996-12-01 to 2026-11-01.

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
from duckdata.data.fred.series._series as s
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
from duckdata.data.fred.series._series as s
where s.series_id in (
    select series_id from duckdata.data.fred.series._categories
    where major = 'Money, Banking, & Finance' and minor = 'Interest Rates'
)
order by s.series_id;
```

8. Series by a FRED tag, filtered before the join: the 1,127 series tagged `discontinued` (all with `(DISCONTINUED)` in the title today). Match whole tag names.

```sql
select s.series_id, s.title, s.last_date
from duckdata.data.fred.series._series as s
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

10. A series' notes over time, which no clean table keeps: read raw. DFF has 4 versions, 2005-06-28 to `9999-12-31`.

```sql
select realtime_start, realtime_end, notes
from duckdata.raw.fred.series.series
where id = 'DFF'
order by realtime_start;
```

### Reading the rows

- **57 series are all `last_modified`** (8,929 rows), each stamped with a pull's `Last-Modified`: SP500, DJIA and 55 mortgage series ALFRED does not hold (40 `RCMFL`, 10 `CROAS`, 5 `CRTIN`). Those are upper bounds, so an as-of query for a day before the pull returns none of their rows.
- **As-at before the period:** 2,007 rows have a Chicago `dd_as_at_date` earlier than `date` (IORB 1,958, a rate announced ahead; VIXCLS 33, back-dated vintages: [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date); 16 rows of mortgage series). `date` can be in the future (IORB 2026-12-07). Never assume `dd_as_at_date >= date`.
- **`latest` rows mix labels.** On 2,828 of 4,904 series the `latest` rows carry more than one `units` or `seasonal_adjustment_short`: VIXCLS's 9,633 are 6,203 `Percent` (1990-01-02 to 2014-04-16) and 3,430 `Index`; IHLCHGUS has 3 `NSA` `Percent Change from Year Ago` among 1,026 `SA` `Percent Change from Feb 01, 2020`. Never group today's values by `units`.
- **A date FRED drops keeps `latest = true`**: raw keeps no `realtime_end`. Every dropped date seen so far was withdrawn by a `.` row (CSUSHPINSA above); a date dropped without one would keep a stale value.
- **`dd_sourced_at` can be earlier than `dd_as_at_date`**: a run, and a `--resume` of it, keeps its start for values fetched later. 0 such rows in `observations` today; not asserted. In the metadata siblings it is common, as a pull's responses carry `Last-Modified` stamps up to hours after its start (the series pull started 23:05:50Z, its last response is stamped 2026-12-07 02:34Z): 2,101 `_releases`, 4,866 `_categories`, 2,078 `_sources` and 29,839 `_fred_tags` rows.
- **`_series.last_date` can be in the future** (IORB 2026-12-07), and `dd_effective_date` later than `last_date` where the last date's latest value was withdrawn (5 series).
- **`observation_start` and `observation_end` are FRED's** and drift from `first_date` and `last_date` as FRED trims licence-windowed history (5 series differ today).
- **A rename or new notes is a new `_releases` row** for the same `release_id`: count releases with `count(distinct release_id)`, and take today's with `current`, never with `realtime_end = '9999-12-31'` (it misses the 57 undated series).
- **`_categories`, `_sources` and `_fred_tags` are today's only**: FRED keeps no history of a filing, a source or a tag, so an as-of query finds nothing earlier than the pull. Only `_releases` has realtime intervals.
- **Semiannual and fiscal-year rules are untested live**: the lake holds `A`, `Q`, `M`, `W` and `D` series and no `Annual, Fiscal Year` one, so those rules are covered by the test seeds alone.
- **No row order** is promised: `order by` when order matters.

## Running and rebuilding

- Order: `just migrate` (V15-V19), `uv run --env-file .env dd-scrape fred catalog fetch` (once, and again after adding a series), `uv run --env-file .env dd-scrape fred series fetch`, then `uv run --env-file .env dd-clean fred build` (`series.observations`, then `series._series`, `series._releases`, `series._categories`, `series._sources`, `series._fred_tags`, whatever order they are named in; `dd-clean fred build series._releases` for one). `just refresh fred-catalog fred-series` does all but the migration, the first time; later `just refresh fred-series` fetches and builds all six tables.
- `refresh` does not migrate. On a `step=build` failure the fetch has landed: rerun the build alone (`refresh` prints the command).
- Each rebuild writes each table whole as a new DuckLake snapshot even when nothing changed: identical data, about 57 MB of churn per run for `observations` (4 files, 56,778,098 bytes on 2026-12-09), and about 0.7 MB for the five metadata tables (their frames written as parquet by DuckDB, not yet measured in the lake).
- A table that fails is logged and keeps its previous rows; the others still run. If `observations` fails, the metadata tables still run from the previous `observations`, and `_series` fails `lineage_reconcile` once raw has moved.
- **Known failures and remedies:**
  - `vintages_or_none` fails for good if a series moves into or out of ALFRED, because raw is insert-only: delete that series' stale raw rows by hand, or drop the series.
  - `as_at_not_after_snapshot` could fail for a few hours if FRED stamped an evening Central-time release with the next day's vintage: it passes after 06:00 UTC (05:00 under daylight saving time). 0 rows today.
  - `catalog_found` (`_series`) and `series_found` (`_categories`, `_sources`) fail for a series the catalog crawl does not list: crawl again after adding series.
  - `path_found` fails if FRED's tree grows past nine levels: that needs a migration adding a level column.

## Deliberately not done

- **A latest-only grain**: it drops every as-of query.
- **A period-end or recomputed `dd_effective_date`**: it invents dates FRED never states.
- **A `status` column**: it would equal the null pattern of `value`.
- **An `in_alfred` boolean**: `as_at_basis` subsumes it.
- **Banding the `observations` build by `series_id`**: one collect is 5.8 GB peak RSS at 4,904 series; band only if a larger fetch demands it.
- **FRED's `realtime_end` on observations**: raw does not store it and it derives from the next row's start ([as_at_dates.md](as_at_dates.md#how-a-row-reads)); storing it would need a raw change.
- **The history of a series' labels and notes** (the former `meta.versions` and `meta.notes`): no table holds it. Units and the SA code per vintage are on `observations` and today's notes in `_series.notes`; the rest stays in `duckdata.raw.fred.series.series` (string dates; [query 10](#querying-the-tables)). Lost from `duckdata.data`: title history (3,850 series changed title, 1,975 beyond case and `(DISCONTINUED)`), frequency wording (2,743) and notes rewrites (3,576, 3,111 of them Z.1). A `_versions` table would be `raw.fred.series.series` retyped: its interval merge collapses 2 of 20,959 raw rows.
- **The last 13 publication days as a list** (the former `meta.recent_releases`): recency is `last_publication`; the days are [query 9](#querying-the-tables).
- **A licence column on `_series`** (the former `meta.licence`, `unstated` where none): the `cc` row of `_fred_tags`, no row meaning unstated ([query 5](#querying-the-tables)).
- **Today's release on the series row** (the former `meta.release_id`, `release_name`): the `current` row of `_releases`.
- **A category path as a list** (the former `meta.categories[].path`): reshaped into the level columns.
- **A release's `press_release` flag**: constant per release (0 of 39 releases vary) and its meaning unverified; it stays in `duckdata.raw.fred.series.release` and `duckdata.raw.fred.catalog.releases`.
- **`_sources.release_id` and source notes**: the release depends on the series alone and is `_releases`' fact; source notes are null on 4,904 of 4,904 rows (`duckdata.raw.fred.catalog.sources.notes` by `source_id`).
- **Tag `notes`, `created` and `popularity`**: they describe the tag or change daily; they stay in `duckdata.raw.fred.series.tags`.
- **Catalog release notes and links beyond each series' own release rows**: in `duckdata.raw.fred.catalog.releases`.
- **Filling `dd_tags`**: always `[]`. The table is rebuilt whole, so **a tag written into `_series` by hand is erased by the next build**; tags of our own need a tag source the build joins.

## Reference figures a correct build reproduces

Of the lake on 2026-12-09 (snapshot 3100, 4,904 series, FRED pulls of 2026-12-06), the metadata tables built read-only from it. Figures to re-check after a change, not checks: the next fetch moves them. Re-measure and re-date them after the next pull.

| # | Figure | Query | Value |
|---:|---|---|---|
| 1 | Rows / `latest` / null `value` / null and `latest` | `select count(*), count(*) filter (where latest), count(*) filter (where value is null), count(*) filter (where latest and value is null) from duckdata.data.fred.series.observations` | 9,697,373 / 1,209,417 / 57,940 / 55,317 |
| 2 | `as_at_basis` | `group by as_at_basis` | `vintage` 8,727,115; `first_vintage` 961,329; `last_modified` 8,929 |
| 3 | `rows_reconcile`, `values_reconcile` differences | the checks, at snapshot 3100 | 0; 0 |
| 4 | `dd_effective_date <> date` | `count(*) filter (...)` | 0 |
| 5 | `M`, `Q` and `A` rows with `day(date) <> 1` | join `_series` on `series_id` | 0 of 1,530,085; 0 of 1,106,165; 0 of 248,956 |
| 6 | `dd_as_at_date > dd_sourced_at` in `observations` (holds, not checked) | `count(*) filter (...)` | 0 |
| 7 | Chicago `dd_as_at_date` before `date` | `(dd_as_at_date at time zone 'America/Chicago')::date < date` | 2,007 (IORB 1,958, VIXCLS 33) |
| 8 | HHMSDODNS 1945-10-01 | first and `latest` rows | 18.71 "Billions of Dollars" at 2015-09-18 05:00 UTC; 18706 "Millions of U.S. Dollars" at 2026-01-09 06:00 UTC |
| 9 | JTSJOL as of 2015-06-15 | query 2 | 2015-04-01 5376 (5598 now), as [as_at_dates.md query 2](as_at_dates.md#queries) |
| 10 | Span and lineage of `observations` | `min(date)`, `max(date)`, `min(dd_as_at_date)`, `max(dd_sourced_at)` | 1853-01-01 to 2026-12-07; 1996-12-03 06:00Z; 2026-12-06 23:05:50Z |
| 11 | Metadata rows | `count(*)` of each | `_series` 4,904; `_releases` 5,005; `_categories` 4,964; `_sources` 4,904; `_fred_tags` 70,440 |
| 12 | `_series` | `sum(publications)`; `as_at_basis` | 249,771; `vintage` 4,611, `first_vintage` 236, `last_modified` 57 |
| 13 | `publication_periodicity` | `group by publication_periodicity` | quarterly 3,110, annual 1,023, none 369, weekly 246, semiannual 60, monthly 38, daily 34, biweekly 21, multiyear 3 |
| 14 | Coverage against lineage and FRED | `dd_effective_date <> last_date`; `first_date <> observation_start or last_date <> observation_end` | 5; 5 |
| 15 | `_releases` | series with 1 and 2 rows; `current` rows; null `realtime_start`; distinct `release_id` | 4,803 and 101; 4,904; 57; 39 |
| 16 | `_categories` | series in 1 and 2 categories; distinct `id`; distinct `major`; null `detail_1`, `detail_2`, `detail_3` | 4,844 and 60; 75; 8; 3,769, 4,759, 4,964 |
| 17 | `_sources` | distinct `source_id`; distinct `dd_as_at_date`; series with more than one source | 22; 1,531; 0 |
| 18 | `_fred_tags` | distinct `group_id`; tags per series; licence (query 5's `coalesce` grouped) | 8; 5 to 22; public domain: citation requested 4,735, copyrighted: citation required 119, copyrighted: pre-approval required 26, unstated 24 |
| 19 | DFF publications | `publications` against distinct vintage dates | 5,178 of 5,179 |

Cost, 2026-12-09, read-only (no write): `series.observations` built in 5.0 s and checked by 8.4 s at 5.8 GB peak RSS (5,787,896 KB); the five metadata tables built and checked in one process in 5.3 s wall at 1.9 GB peak RSS, each build under 1.1 s and its checks under 0.7 s.
