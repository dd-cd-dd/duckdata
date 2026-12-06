# FRED series clean tables: how they are derived

Why `duckdata.data.fred.series` is two tables, the rules that turn the raw series tables into them, how to query them without double counting, what was left out and the figures a correct build reproduces. Every column is in the [clean data dictionary](series_clean_data_dictionary.md); where the raw vintages come from, and where they are not publication dates, in [as_at_dates.md](as_at_dates.md). The builds are `dd_clean/fred/_series.py` ([source](../../../../packages/dd_clean/src/dd_clean/fred/_series.py)) and `dd_clean/fred/_series_meta.py` ([source](../../../../packages/dd_clean/src/dd_clean/fred/_series_meta.py)), the DDL [V18](../../../../incubator/V18__data_fred_series.sql) and [V19](../../../../incubator/V19__data_fred_series_meta.sql); the patterns they share with every clean table, used and rejected, with their measurements, are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md). Each table is built from one lake snapshot and replaced whole. Figures are of the lake on 2026-12-06: 22 series (the 18 of the first `dd_scrape.fred.included` plus DGS2, INDPRO, PAYEMS and TOTBKCR), as FRED served them on 2026-12-04, with daily (`D`), weekly (`W`) and monthly (`M`) frequencies only. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

| Table | Analyst question | Key | Raw that feeds it | Rows, 2026-12-06 |
|---|---|---|---|---:|
| `duckdata.data.fred.series.observations` | A series' values, today or as known on any day | (`series_id`, `date`, `dd_as_at_date`) | `raw.fred.series.observations`, labelled from `raw.fred.series.series` | 440,239 |
| `duckdata.data.fred.series.meta` | Everything known about a cleaned series: labels, coverage, release cadence, histories, licence | `series_id` | `observations` above, `raw.fred.series.series`, `release`, `tags`, and `raw.fred.catalog` (required) | 22 |

## Lineage: dated by the data, not the API

The raw tables date a row by the API: their `dd_as_at_date` is the `Last-Modified` of the response that carried it. The clean tables date a value by the data. The whole change is in `dd_as_at_date`, which becomes the value's publication date: its ALFRED vintage (`realtime_start`, a US Central calendar date) at 00:00 America/Chicago, stored as UTC (06:00, or 05:00 under daylight saving time), so `(dd_as_at_date at time zone 'America/Chicago')::date` gives the vintage back. `dd_effective_date` does not change: it is FRED's `date`, the period label, exactly as raw already held it, with no period start or end imposed on a daily, weekly or biweekly date. `dd_sourced_at` is carried from raw: the dd-scrape run that downloaded the value, never the build's clock. The model is in [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage).

`as_at_basis` says what `dd_as_at_date` is on each row:

| `as_at_basis` | `dd_as_at_date` | Read it as | Rows (series), 2026-12-06 | Raw case |
|---|---|---|---:|---|
| `vintage` | The ALFRED vintage the value was published in | Its publication date (but see backfills below) | 381,743 (18) | [How a row reads](as_at_dates.md#how-a-row-reads) |
| `first_vintage` | The series' earliest ALFRED vintage, the day ALFRED began to track it | An upper bound: published no later than this | 53,277 (20) | [Observation older than ALFRED's tracking](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |
| `last_modified` | FRED's `Last-Modified` of the pull, as raw held it (SP500, DJIA) | An upper bound: published no later than the pull saw it | 5,219 (2) | [Series ALFRED does not hold](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date) |

`meta` is an aggregating build over `observations`: each lineage column is the max over the series' rows there, so `dd_as_at_date` is its latest publication, `dd_effective_date` the last period FRED dates (equal to `last_date` on 22 of 22 series; later where the last date's latest value was withdrawn) and `dd_sourced_at` the last run that downloaded one of its values. Its `as_at_basis` is that of the rows at that max: `vintage` (two vintages or more), `first_vintage` (one) or `last_modified` (none). Metadata, tag and catalog pulls are labels and move none of the three.

## Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| `observations` grain | **Every published version of every value**: key (`series_id`, `date`, `dd_as_at_date`). 440,239 rows for 99,156 values | "As-at = publication date" means something only per version: a latest-only table would date each value by its latest revision, and drop every as-of query |
| Today's values | **`latest`, the one filter**: true on the greatest `dd_as_at_date` of each (`series_id`, `date`) | Without it every reader writes `arg_max(value, dd_as_at_date) ... group by`, and a query that forgets double counts revisions. Never tied: the key holds |
| `dd_as_at_date` | **The vintage at 00:00 America/Chicago, stored as UTC** | ALFRED vintages are US Central dates ([as_at_dates.md](as_at_dates.md#alfred-is-where-vintages-live)), so the Chicago date of the column is the vintage. Rejected: midnight UTC (the previous Chicago day), `last_updated` (the series', not the value's), `dd_sourced_at` (our clock) and the observation date ([patterns](../../../dev/clean-table-patterns.md)) |
| No vintage (SP500, DJIA) | **FRED's `Last-Modified` of the pull**, as raw held it | The only date FRED states for those values; `as_at_basis = 'last_modified'` marks it |
| `as_at_basis` | **A `Literal` of three values** (above), chosen over an `in_alfred` boolean | It subsumes `in_alfred` (`as_at_basis <> 'last_modified'`) and also marks `first_vintage`, a bound rather than a publication date |
| `dd_effective_date` | **`= date`**, FRED's own period label | FRED's label, the project's day-1 convention for month, quarter, half and year, and weekly labels contradict their own dates (42 of the 61 "Ending Thursday" series were dated Fridays until a later re-dating, from a probe, not in the lake: unverified here), so no start or end derives from them ([patterns](../../../dev/clean-table-patterns.md)). "Series-appropriate" is asserted by `effective_matches_period`, not recomputed. Exception: an `Annual, Fiscal Year` series is dated at its fiscal year's last day (FYFSD 1976-06-30, 2025-09-30), not its start |
| Labels | **`units` and `seasonal_adjustment_short` as of the row's vintage**: the metadata version in force then, by an as-of join on its start; a series' earliest version also covers older vintages (DFEDTARU has 1,327 distinct vintages, 1,933 rows, before its first version) | Today's label on an old vintage mislabels it: INDPRO 1990-01-01 is 140.9 in "Index 1977=100" at vintage 1990-02-16 and 60.9018 in "Index 2022=100" today |
| `value` | **`double`, null exactly where FRED sent `.`**; those rows are kept | A withdrawal is a revision like any other (GDP 1946-01-01 has read `199.7`, `.`, `210.4` and `.`: [as_at_dates.md](as_at_dates.md#how-a-row-reads)): 2,505 rows, 1,556 of them `latest` |
| Raw duplicates | **Raw rows of one key collapse to the last sourced** | A value FRED changed without a new vintage is a second raw row; a tie survives for `unique_key` to refuse |
| No `frequency_short` in `observations` | **It is in `meta`** | A series has one; a column per value would repeat it 440,239 times |
| Write | **The whole table replaced in one transaction**, every read (the checks' included) pinned to one lake snapshot | A fetch landing mid-build cannot make the checks' raw disagree with the build's; a failure keeps the previous rows |
| `meta` rows | **One per `series_id` of `observations`**: the series downloaded and cleaned, not the catalog's 853,468 | The question is "everything we know about the series we hold"; `lineage_reconcile` requires the ids to be exactly raw's |
| `meta` sources | **Labels from the per-series pull; from the catalog only `group_popularity`, `categories` and `sources`** | The same item from the catalog is staler: a crawl at 19:12Z already lagged `observation_end` for 5 of 22 series |
| Coverage | **`first_date`, `last_date`, `latest_values` from the series' `latest` non-null values**, and FRED's `observation_start` and `observation_end` beside them | Equal today on 22 of 22; they drift apart as FRED trims licence-windowed history the insert-only raw keeps |
| Release cadence | **`recent_releases` and `release_periodicity`** ([below](#release-periodicity)) | "Periodicity of recent releases" from the data, not FRED's `frequency` text |
| Histories | **`LIST<STRUCT>` columns** (`versions`, `notes`, `release_history`, `sources`, `categories`, `fred_tags`), NOT NULL, their insides asserted | One row per series. VARIANT reads into polars as an opaque `Extension` type it can neither build nor inspect; JSON reads as text the schema check cannot see into; a MAP has one value type ([patterns](../../../dev/clean-table-patterns.md)) |
| `versions`, `notes` | **Consecutive metadata versions with equal labels (or equal note text) merged into one interval** | A version whose only change is a field the list does not keep is not history: INDPRO's 18 metadata versions are 16 label intervals and 4 note intervals |
| Tags | **`fred_tags`, FRED's own (`group_id`, `name`); `licence`, the one `cc` tag, `unstated` where FRED gives none; `tags`, always `[]`** | `tags` is a placeholder for tags of our own; it needs a source the build joins (see [deliberately not done](#deliberately-not-done)) |
| Inlining | **Off for the schema, set in V19 before the create** | `dd_flock` cannot publish an inlined `LIST` or `STRUCT` column ([lake-patterns.md](../../../dev/lake-patterns.md)) |

## Which raw row lands where

Every raw observation is one `observations` row: 440,239 raw rows give 440,239 clean rows on 2026-12-06. The duplicate collapse (keep the greatest `dd_sourced_at` per key) never fires live: raw holds 0 duplicate (`series_id`, `date`, `realtime_start`); only the PAYEMS test seed exercises it. Raw `series`, `release` and `tags` rows are labels: they land in `observations` as `units` and `seasonal_adjustment_short`, and in `meta` as its columns and lists.

## Rules column by column

Where a column is not FRED's value as raw holds it. Semantics are in the [dictionary](series_clean_data_dictionary.md); the `meta` rules in full are in the V19 header.

| Output | Rule |
|---|---|
| `observations.dd_as_at_date` | `coalesce(vintage at 00:00 America/Chicago as UTC, raw dd_as_at_date)`: raw's `Last-Modified` only where `realtime_start` is null |
| `as_at_basis` | `last_modified` where the vintage is null; `first_vintage` where it equals the series' `min(vintage)`; `vintage` otherwise |
| `units`, `seasonal_adjustment_short` | Backward `join_asof` on the vintage, by `series_id`, against the series' metadata versions; the earliest version's start (and a null vintage) is taken as `0001-01-01`, so it covers everything before it |
| `value` | Null where raw is `.`, else raw's text through polars' `Float64` cast |
| `latest` | `dd_as_at_date = max(dd_as_at_date)` over (`series_id`, `date`) |
| `dd_effective_date`, `dd_sourced_at` | Carried from raw |
| `meta` labels | The current metadata version (`realtime_end` `9999-12-31`, or null where ALFRED holds none) and current release; `last_updated` parsed to UTC |
| `first_date`, `last_date`, `latest_values` | Min, max and count of `date` over the series' `latest` rows with a non-null `value` |
| `releases`, `recent_releases`, `release_periodicity` | [Release periodicity](#release-periodicity) |
| `categories` | Every catalog `category_series` filing, each with its `path` of names walked up `category_children` from the root's child down to it |
| `sources` | The catalog sources of the current release (`source_releases`, `sources`); `''` read as null |
| `meta` lineage | Max of each over the series' `observations` rows; `as_at_basis` of the rows at the max `dd_as_at_date` |

## Release periodicity

A release is a distinct America/Chicago date of a series' `as_at_basis = 'vintage'` rows. `releases` counts them; `recent_releases` are the last 13, ascending; `release_periodicity` bands the lower median of their 12 gaps in days (the bands are in the V19 header; `none` under two releases). "Recent" means the series' own last 13 releases: a definition, not a cap, as every release stays in `observations`, and relative to its own last release, so a discontinued series is measured over its final ones.

- **Publication cadence, not observation frequency.** The Indeed series (IHLCHGUS, IHLIDXUS, IHLIDXUSCA) are `frequency_short` `D` but `weekly`; in the test seeds GDP is `Q` but `monthly` (advance, second and third estimates). Expect many quarterly and annual series to read `monthly` or `quarterly`.
- **`daily` covers business-day releases** (gaps of 1 and 3, median 1) as well as 7-day ones.
- **The first vintage date is not a release**, since it is when ALFRED began to track the series: DFF has 5,179 vintage dates and `releases` = 5,178. A series with two vintages has `releases` 1 and `none`; SP500, DJIA and a series of one vintage (DFEDTAR, M1125AUSM343NNBR) have 0, `[]` and `none`.
- **A discontinued series keeps its last cadence.** IHLCHGUS last released on 2022-12-01 and still reads `weekly`: pair the column with `recent_releases[-1]` or `last_date`.
- **Backfills count as releases**: a date FRED added old values on is a vintage like any other.
- Live, 2026-12-06: `daily` 7 (DFEDTARU, DFF, DGS2, EFFR, IORB, SOFR, VIXCLS), `weekly` 5 (ICSA, IHLCHGUS, IHLIDXUS, IHLIDXUSCA, TOTBKCR), `monthly` 6 (CSUSHPINSA, FEDFUNDS, INDPRO, JTS00WEJOL, JTSJOL, PAYEMS), `none` 4 (DFEDTAR, DJIA, M1125AUSM343NNBR, SP500). The quarterly and longer bands are covered by the test seeds only.

## Null policy

- **`observations`**: only `value` is nullable: 2,505 rows, exactly raw's `.` rows. A null is a holiday, a period never published, or a value FRED withdrew (CSUSHPINSA 1975-01 to 1986-12: 144 `latest` rows, all null since vintage 2018-01-30). Nothing is filled or imputed.
- **`meta`**: every column is NOT NULL. NOT NULL does not reach list elements or struct fields, so `nulls_where_documented` asserts them: inside the lists a null is allowed only where FRED states nothing, namely `realtime_start` and `realtime_end` of `versions`, `notes` and `release_history` exactly where `as_at_basis` is `last_modified` (SP500, DJIA), and a release's or source's `link` and `notes` where FRED omits them (`''` read as null; live: every source's `notes`, 16 of 27 releases' `notes`). `9999-12-31` is FRED's own "still current", kept as given.
- **The uneven case:** a series' notes of `''` are not normalised to null, so `nulls_where_documented` refuses them and the whole `meta` build fails. 0 live cases; a known follow-up if FRED ever sends one.
- **Note text is stored untrimmed**: DFF's notes from 2025-01-07 start with a space.

## What a build guarantees

`dd-clean fred build` collects each table once, refuses an empty build or a schema that drifted from its DDL, and runs its checks on the frame before the write. A failed check raises an `AssertionError` that names it, with its first offending rows, and the previous rows stay. Any single bad series refuses the whole table.

| Check | Table | What it guards |
|---|---|---|
| `values_numeric` (raw) | `observations` | Every raw value but `.` is a number to the build's own polars cast, so no malformed value becomes a null read as a withdrawal ([patterns](../../../dev/clean-table-patterns.md#checks)) |
| `vintages_or_none` (raw) | `observations` | In both `raw.fred.series.observations` and `series`, a series' rows all have a `realtime_start` or none do: `as_at_basis` and the as-of label join take a series whole |
| `versions_contiguous` (raw) | `observations` | Each metadata version starts the day after the previous one ends, the last ends `9999-12-31`: a gap would keep the previous units |
| `unique_key` | both | One row per key |
| `labels_found` | `observations` | Only `value` is null (a vintage without a metadata version, or a series without metadata, would leave a label null) and `as_at_basis` is one of its three values |
| `effective_matches_period` | `observations` | Refuses twice: a series with more than one `frequency_short` over its metadata versions (the `frequency` text may change: Z.1's "Quarterly" became "Quarterly, End of Period" on 2026-01-09), then any row where `dd_effective_date <> date` or `date` is not the series' period label: day 1 of a month `_PERIOD_MONTHS` lists for its code, any day for `D`, `W`, `BW`, and the last day of a month for a series any version of which is `Annual, Fiscal Year`. An unlisted code (or none) fails |
| `as_at_not_after_snapshot` | `observations` | `dd_as_at_date` is no later than the commit time of the raw snapshot read: the lake cannot hold a value before it is published, so a later one is a misread vintage or zone. Not checked against `dd_sourced_at`, which a resumed run keeps from its start |
| `rows_reconcile` | `observations` | The build's keys are raw's, each once, restated in DuckDB SQL |
| `values_reconcile` | `observations` | Each `latest` value is raw's last published value of its date, ranked in DuckDB SQL as the build ranks (vintage in Chicago, or raw `dd_as_at_date` where none, then `dd_sourced_at`): a second formulation, so a rule the build gets wrong is not checked against itself |
| `catalog_found` | `meta` | Each series has one catalog `release_series` row, a category, a path to the root for every category, and a listed source for its current release: fetch the catalog first |
| `one_licence` | `meta` | At most one `cc` tag per series (none is licence `unstated`: FRED tags 24 Z.1 series with none) |
| `nulls_where_documented` | `meta` | No top-level null; nested nulls only where documented (above); no `''`; `as_at_basis` and `release_periodicity` in their `Literal`s; `versions`, `release_history`, `sources`, `categories` non-empty; `recent_releases` strictly ascending, at most 13 |
| `intervals_contiguous` | `meta` | `versions` and `release_history` tile realtime to `9999-12-31`; `notes` do not overlap |
| `effective_matches_period` | `meta` | `dd_effective_date` is no earlier than `last_date` |
| `lineage_reconcile` | `meta` | Each series' lineage and `as_at_basis` restated from raw observations in SQL, and the series exactly raw's: an `observations` built before the latest fetch fails |
| `coverage_reconcile`, `releases_reconcile` | `meta` | Coverage and releases restated in SQL over `observations` |
| `labels_reconcile` | `meta` | The labels are the current raw metadata version and release, the catalog `release_series` row and the `cc` tag |

## Querying the tables

Results quoted were read from the lake on 2026-12-06.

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

3. Each series' current labels with its last value. `latest` rows keep the labels of their own vintage, so today's labels come from `meta` (or the raw `series` row with `realtime_end = '9999-12-31' or realtime_end is null`).

```sql
select m.series_id, m.title, m.units, m.frequency_short, m.release_periodicity, o.date, o.value
from duckdata.data.fred.series.meta as m
inner join duckdata.data.fred.series.observations as o
    on o.series_id = m.series_id and o.date = m.last_date and o.latest
order by m.series_id;
```

4. True first releases. `as_at_basis = 'vintage'` is not "first release": backfilled history stays `vintage` (145 PAYEMS dates from 1939 first appear at vintage 1961-11-03). [as_at_dates.md query 4](as_at_dates.md#queries) adapted: a date counts when it is later than every date first seen in an earlier vintage. FEDFUNDS: 360 dates, 1996-12-01 to 2026-11-01.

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

5. The nested columns. DuckDB's lambda is `lambda x: ...` (the arrow form `x -> ...` raises a `BinderException` in this DuckDB).

| Question | Query | Result |
|---|---|---|
| A series' notes over time | `select n.* from duckdata.data.fred.series.meta, unnest(notes) as u(n) where series_id = 'DFF'` | 4 intervals, 2005-06-28 to `9999-12-31` |
| The gaps, in days, between recent releases | `select list_transform(range(1, len(recent_releases)), lambda i: recent_releases[i + 1] - recent_releases[i]) from duckdata.data.fred.series.meta where series_id = 'PAYEMS'` | `[24, 33, 23, 28, 35, 28, 27, 36, 28, 28, 35, 28]` |
| Which release carried a series when (in place of the raw `release` table) | `select h.realtime_start, h.realtime_end, h.id, h.name from duckdata.data.fred.series.meta, unnest(release_history) as u(h) where series_id = 'FEDFUNDS'` | 131 (G.13) to 2002-02-03, then 18 (H.15) |
| Where FRED files a series | `select categories[1].path from duckdata.data.fred.series.meta where series_id = 'DFF'` | `['Money, Banking, & Finance', 'Interest Rates', 'FRB Rates - discount, fed funds, primary credit']` |
| What may be republished | `select licence, count(*) from duckdata.data.fred.series.meta group by all` | public domain: citation requested 12; copyrighted: citation required 4; copyrighted: pre-approval required 6 (CSUSHPINSA, DJIA, IHLCHGUS, IHLIDXUS, IHLIDXUSCA, SP500) |

### Reading the rows

- **SP500 and DJIA are all `last_modified`** (5,219 rows), each stamped with a pull's `Last-Modified`: SP500's 2,609 rows 2026-12-04 16:10:55Z; DJIA's 2,609 2026-12-04 00:02:34Z and its 2026-12-04 value 23:01:33Z. Those are upper bounds: SP500's Chicago date is 2026-12-04 and DJIA's 2026-12-03, so an as-of query for 2026-12-03 returns only DJIA's 2,609 rows and no SP500, and one for an earlier day returns neither.
- **As-at before the period:** 1,991 rows have a Chicago `dd_as_at_date` earlier than `date` (IORB 1,958, a rate announced ahead; VIXCLS 33, back-dated vintages: [as_at_dates.md](as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)). `date` can be in the future (IORB 2026-12-07). Never assume `dd_as_at_date >= date`.
- **`latest` rows mix labels.** VIXCLS's 9,633 `latest` rows are 6,203 `Percent` (1990-01-02 to 2014-04-16) and 3,430 `Index`; IHLCHGUS has 3 `NSA` `Percent Change from Year Ago` among 1,026 `SA` `Percent Change from Feb 01, 2020`. A probe of 60 catalog series found 29 changing labels across versions (not in the lake: unverified here), so expect most mortgage and Z.1 series to mix. Never group today's values by `units`.
- **A date FRED drops keeps `latest = true`**: raw keeps no `realtime_end`. Live it is harmless, as every dropped date was withdrawn by a `.` row (CSUSHPINSA above); a date dropped without one would keep a stale value. Re-measure once the mortgage series land (PMMS re-dated its weeks from Friday to Thursday).
- **`dd_sourced_at` can be earlier than `dd_as_at_date`**: a run, and a `--resume` of it, keeps its start for values fetched later. 0 such rows live; not asserted.
- **`meta.last_date` can be in the future** (IORB 2026-12-07), and `dd_effective_date` later than `last_date` where the last date's latest value was withdrawn.
- **`observation_start` and `observation_end` are FRED's** and will drift from `first_date` and `last_date` as FRED trims licence-windowed history.
- **`group_popularity` is joined on `series_id` alone**, not on the current `release_id`, and no check compares the two: after a stale crawl it can be another release's.
- **Quarterly, semiannual, annual and fiscal-year rules are untested live**: the lake holds `D`, `W` and `M` series only, so those rules are covered by the test seeds alone.
- **No row order** is promised: `order by` when order matters.

## Running and rebuilding

- Order: `just migrate` (V15-V19; on a lake already at V17 only V18 and V19 are new, and they may come after the fetches), `uv run --env-file .env dd-scrape fred catalog fetch` (once, and again after adding a series), `uv run --env-file .env dd-scrape fred series fetch`, then `uv run --env-file .env dd-clean fred build` (`observations`, then `meta`; `dd-clean fred build series.meta` for one). `just refresh fred-catalog fred-series` does all but the migration, the first time; later `just refresh fred-series` fetches and builds both tables.
- `refresh` does not migrate. On a `step=build` failure the fetch has landed: rerun the build alone (`refresh` prints the command).
- Each rebuild writes the whole table as a new DuckLake snapshot even when nothing changed: identical data, about 3.2 MB of churn per run for `observations` (one 3,238,621-byte file), 38 KB for `meta`.
- If `observations` fails, `meta` still runs from the previous `observations` and fails `lineage_reconcile` once raw has moved.
- **Known failures and remedies:**
  - `vintages_or_none` fails for good if a series moves into or out of ALFRED, because raw is insert-only: delete that series' stale raw rows by hand, or drop the series.
  - `as_at_not_after_snapshot` could fail for a few hours if FRED stamped an evening Central-time release with the next day's vintage: it passes after 06:00 UTC (05:00 under daylight saving time). 0 rows today.
  - A version gap, or a missing `frequency_short`, in one series blocks `observations`; a series without a catalog row, a `cc` tag or a latest non-null value, or with a `''` note, blocks `meta` (rerun the catalog crawl for a new series). At about 4,900 series after the mortgage fetch, that is an operational risk by design.
- `just publish` exposes `meta`'s notes for the pre-approval series, as the raw tables already do ([access](../../../sourcing/fred/requests.md#access)).

## Deliberately not done

- **A latest-only grain**: it drops every as-of query.
- **A period-end or recomputed `dd_effective_date`**: it invents dates FRED never states.
- **A `status` column**: it would equal the null pattern of `value`.
- **An `in_alfred` boolean**: `as_at_basis` subsumes it.
- **Banding the build by `series_id`**: one collect is 0.8 GB at 22 series; band only if the run after the mortgage fetch demands it.
- **FRED's `realtime_end` on observations**: raw does not store it and it derives from the next row's start ([as_at_dates.md](as_at_dates.md#how-a-row-reads)); storing it would need a raw change.
- **Tag `notes`, `created` and `popularity`**: they describe the tag or change daily; they stay in `duckdata.raw.fred.series.tags`.
- **Catalog release notes and links beyond the current release's sources**: in `duckdata.raw.fred.catalog.releases`.
- **Filling `tags`**: always `[]`. The table is rebuilt whole, so **a tag written into `meta` by hand is erased by the next build**; tags of our own need a tag source the build joins.

## Reference figures a correct build reproduces

Of the lake on 2026-12-06 (22 series, FRED pull of 2026-12-04). Figures to re-check after a change, not checks: the next fetch moves them. Re-measure and re-date them once `select count(distinct series_id) from duckdata.raw.fred.series.observations` is more than 22.

| # | Figure | Query | Value |
|---:|---|---|---|
| 1 | Rows / `latest` / null `value` / null and `latest` | `select count(*), count(*) filter (where latest), count(*) filter (where value is null), count(*) filter (where latest and value is null) from duckdata.data.fred.series.observations` | 440,239 / 99,156 / 2,505 / 1,556 |
| 2 | `as_at_basis` | `group by as_at_basis` | `vintage` 381,743; `first_vintage` 53,277; `last_modified` 5,219 |
| 3 | Rows whose Chicago date is not a raw `realtime_start` of their (`series_id`, `date`) | join to raw, `as_at_basis <> 'last_modified'` | 0 |
| 4 | `values_reconcile` differences | over the 99,156 `latest` values | 0 |
| 5 | `dd_effective_date <> date` | `count(*) filter (...)` | 0 |
| 6 | `M` rows with `day(date) <> 1` | join `meta` on `series_id`, `frequency_short = 'M'` | 0 |
| 7 | `dd_as_at_date > dd_sourced_at` (holds, not checked) | `count(*) filter (...)` | 0 |
| 8 | Chicago `dd_as_at_date` before `date` | `(dd_as_at_date at time zone 'America/Chicago')::date < date` | 1,991 (IORB 1,958, VIXCLS 33) |
| 9 | INDPRO 1990-01-01 | first and `latest` rows | 140.9 "Index 1977=100" at 1990-02-16 06:00 UTC; 60.9018 "Index 2022=100" at 2026-11-24 06:00 UTC |
| 10 | SP500 and DJIA | `as_at_basis`, max `dd_as_at_date` | all `last_modified`; DJIA 2026-12-04 23:01:33Z, the max of the table |
| 11 | JTSJOL as of 2015-06-15 | query 2 | 2015-04-01 5376 (5598 now), as [as_at_dates.md query 2](as_at_dates.md#queries) |
| 12 | Span and lineage | `min(date)`, `max(date)`, `max(dd_sourced_at)` | 1871-01-01 to 2026-12-07; 2026-12-04 23:04:14Z |
| 13 | `meta` rows, `sum(releases)` | `select count(*), sum(releases) from duckdata.data.fred.series.meta` | 22; 31,365 |
| 14 | `release_periodicity` | `group by release_periodicity` | daily 7, weekly 5, monthly 6, none 4 |
| 15 | `licence` | `group by licence` | public domain 12, citation required 4, pre-approval required 6 |
| 16 | Coverage against lineage and FRED | `dd_effective_date <> last_date`; `first_date <> observation_start or last_date <> observation_end` | 0; 0 |
| 17 | Nested lengths | `len(versions)`, `len(notes)` | INDPRO 16 and 4; DFF notes 4; SOFR and JTS00WEJOL notes `[]`; every `categories` and `sources` of length 1; `tags = []` on 22 |
| 18 | DFF releases | `releases` against distinct vintage dates | 5,178 of 5,179 |

Cost, 2026-12-06: `dd-clean fred build series.observations` 2.07 s wall and about 0.8 GB peak RSS (817,508 KB) including checks and insert; `meta` built and checked without the write in 1.7 s at 0.71 GB peak RSS. Not verified: how the console (`dd_console`) renders the `LIST<STRUCT>` columns.
