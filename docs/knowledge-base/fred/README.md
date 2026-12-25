# FRED: Federal Reserve Economic Data

FRED (<https://fred.stlouisfed.org/>) is the economic time-series database "created and maintained by the Research Division at the Federal Reserve Bank of St. Louis" ([What is FRED](https://fred.stlouisfed.org/help/about/about-fred/what-is-fred/)). It is an aggregator, not a statistical agency: it republishes series from 127 sources, among them BLS, BEA, the Census Bureau, the Federal Reserve Board, the OECD and private firms such as S&P Dow Jones Indices and Indeed, under one id per series (`GDP`, `FEDFUNDS`) and one set of fields. A series is one measure at one frequency for one place: 853,468 of them, grouped into 337 releases and filed in a tree of 5,201 categories; more than half are annual and most are county, state, metro or country breakdowns of a few releases. What a value means (survey or count, methodology, lag) is its source's to say, in the series' `notes` and the source's own documentation. FRED adds one thing its sources mostly lack: [ALFRED](https://alfred.stlouisfed.org/), "a collection of vintage versions of U.S. economic data" ([help](https://alfred.stlouisfed.org/help)), which keeps what a series said on each day FRED updated it. This lake holds FRED's whole catalog, and the full history of the series asked for.

To inspect a table, use `describe duckdata.<layer>.fred.<dataset>.<table>`: `information_schema` and `duckdb_tables()` report only the last schema segment. The series have clean tables, `duckdata.data.fred.series.observations` and six metadata tables beside it (`series`, `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags`; `_catalog`, `_categories` and `_sources` cover the whole catalog, `where scraped` the series with values): query those, and the raw layer for what the clean tables leave out. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Catalog](#catalog-releases-sources-categories-and-series): every release, source, category and series FRED lists, without values
- [Series](#series-observations-revisions-and-metadata): the values of the series asked for, with every revision FRED kept, and their clean tables: every published version dated by its vintage, and flat metadata tables of its labels, releases, categories, sources and tags

## Catalog: releases, sources, categories and series

What FRED holds, not the numbers: one table per listing endpoint, one row per item as FRED sent it. Overview, traps and more queries: [catalog/README.md](catalog/README.md); every column: [catalog_data_dictionary.md](catalog/catalog_data_dictionary.md).

### Raw Data: `duckdata.raw.fred.catalog.release_series`
One row per series, on the one release that carries it: `id`, `title`, `units`, `frequency`, `seasonal_adjustment`, `observation_start` and `observation_end`, `last_updated`, `popularity`, `notes`. 853,468 rows in a crawl (2026-12-04).

### Raw Data: `duckdata.raw.fred.catalog.releases`, `sources`, `source_releases`
The 337 releases, the 127 sources and the 383 (source, release) pairs that say who publishes what.

### Raw Data: `duckdata.raw.fred.catalog.category_children`, `category_series`
The category tree (5,201 categories below a root that has no row) and the 1,052,631 filings of series directly under a category.

### Key details
- **Metadata as of a crawl**, which `dd_sourced_at` names; about 7,800 series change a day at FRED. Raw keeps every crawl, so read one: the last `dd_sourced_at` of each table, as the queries below do ([landings](../../dev/ARCHITECTURE.md#landings)).
- **No values and no history**: those are in [Series](#series-observations-revisions-and-metadata), for the series scraped.
- **A series is on one release but in up to 8 categories**, and a release can have up to 4 sources: count series with `count(distinct id)` after either join.
- **`category_series` holds direct filings only**: a topic needs the recursive subtree ([query 2](catalog/README.md#finding-a-series)).
- **No status field.** `(DISCONTINUED)` in a title is unreliable; judge liveness from `observation_end` against `frequency` ([traps](catalog/README.md#traps)).
- **Dates and timestamps are FRED's strings.** They compare correctly as text; cast `last_updated::timestamptz` before comparing it with a timestamp.

### Usage
Which series are about job postings, most popular first? 452 that are not discontinued, all from Indeed (FRED carries none from LinkedIn).

```sql
select id, title, frequency_short, units_short, observation_start, observation_end, popularity
from duckdata.raw.fred.catalog.release_series
where title ilike '%job postings%' and title not like '%(DISCONTINUED)%'
    and dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
order by popularity desc, id;
```

Which releases hold the most series, and who publishes them? Small Area Income and Poverty Estimates (U.S. Census Bureau) leads with 81,007.

```sql
with releases as (
    from duckdata.raw.fred.catalog.releases
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.releases)
),

release_series as (
    from duckdata.raw.fred.catalog.release_series
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
),

source_releases as (
    from duckdata.raw.fred.catalog.source_releases
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.source_releases)
),

sources as (
    from duckdata.raw.fred.catalog.sources
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.sources)
)

select
    r.id,
    r.name,
    count(*) as series,
    (
        select string_agg(so.name, '; ' order by so.name)
        from source_releases as sr
        inner join sources as so on sr.source_id = so.id
        where sr.id = r.id
    ) as sources
from releases as r
inner join release_series as rs on r.id = rs.release_id
group by all
order by series desc
limit 10;
```

## Series: observations, revisions and metadata

Everything FRED holds about each series scraped: on 2026-12-10 the lake holds 4,904 (test series such as the S&P 500, Fed interest rates and job postings, and every series directly about mortgages, 3,606 of them from the Z.1 Financial Accounts). One schema for any series, whatever its frequency or units. Overview and quirks: [series/README.md](series/README.md); every raw column: [series_data_dictionary.md](series/series_data_dictionary.md); the two dates of an observation: [as_at_dates.md](series/as_at_dates.md); how the clean tables are derived and queried: [clean_tables.md](series/clean_tables.md).

### Clean Data: `duckdata.data.fred.series.observations`
One row per published version of every value: `series_id`, `date`, `value` (a double, null where FRED sent `.`), the `units` and `seasonal_adjustment_short` in force at its vintage, and `latest`, true on today's value of each date. `dd_as_at_date` is the value's publication date (its ALFRED vintage at Chicago midnight) and `as_at_basis` says where that is only a bound. 9,697,465 rows, 1,209,505 of them `latest` (2026-12-10). [Knowledge Base](series/series_clean_data_dictionary.md#duckdatadatafredseriesobservations)

### Clean Data: `duckdata.data.fred.series.series`
One row per cleaned series: its current labels and notes, the dates its latest values cover, how many days it was published on, the last of them and their `publication_periodicity`, FRED's popularity and the catalog's `group_popularity`. 4,904 rows (2026-12-10). [Knowledge Base](series/series_clean_data_dictionary.md#duckdatadatafredseriesseries)

### Clean Data: `duckdata.data.fred.series._releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags`
Flat tables keyed `series_id` first: the release that carried each series over each realtime interval, today's marked `current` (5,005 rows); every catalog series with its crawl labels and release, `scraped` true on the 4,904 with values here (853,620); each category FRED files it in, the path from the root over `major`, `minor`, `detail_1` to `detail_7` (1,052,783); the sources of its release (949,697); FRED's tags, the `cc` one its licence (70,440). Today's only, but for `_releases`; `_catalog`, `_categories` and `_sources` come from the catalog crawl (2026-12-18) and hold every catalog series. [Knowledge Base](series/series_clean_data_dictionary.md#duckdatadatafredseries_releases)

### Raw Data: `duckdata.raw.fred.series.observations`
One row per value an observation has held, and again for each run that landed it: `series_id`, `date` (the period), `realtime_start` (the vintage the value was published in) and `value`. A revised observation has one row per revision; the current value is the row of the latest vintage, last sourced. 9,697,465 rows for the 4,904 series, 1 to 331 per date (2026-12-10).

### Raw Data: `duckdata.raw.fred.series.series`
One row per version of a series' metadata (title, units, seasonal adjustment, notes) per landing of the series, each with the interval it held over, `realtime_start` to `realtime_end`; the version in force ends `9999-12-31`. Read a series' last `dd_sourced_at`.

### Raw Data: `duckdata.raw.fred.series.release`, `tags`
The release that carried the series over each interval, and the series' tags today; the tag of group `cc` is its licence class. Read a series' last `dd_sourced_at`.

### Key details
- **Two dates per value.** `date` is the effective date: the day, or the first day of the month, quarter or year, or the stated day of a week. `realtime_start` is the as-at date: the ALFRED vintage, a US Central calendar date.
- **Read one value per date**, or revisions count twice: in the clean table `where latest`; in raw `arg_max(value, (coalesce(realtime_start, ''), dd_sourced_at))` grouped by `date`. For the series as known on day D, the clean table's `(dd_as_at_date at time zone 'America/Chicago')::date <= D`, raw's `realtime_start <= D`.
- **The clean table dates a value by its publication**: `dd_as_at_date` is the vintage at Chicago midnight, an upper bound where `as_at_basis` is `first_vintage`, and FRED's `Last-Modified` for SP500 and DJIA (`last_modified`). Raw's `dd_as_at_date` is the API response's `Last-Modified`; `dd_effective_date` is `date` in both ([lineage](series/clean_tables.md#lineage-dated-by-the-data-not-the-api)).
- **The as-at date can be missing.** ALFRED does not hold SP500 or DJIA: their `realtime_start` is null, and only the first `dd_sourced_at` of a value, the run that first saw it, says when. Elsewhere it is not always a publication date: an observation older than ALFRED's tracking of its series carries the day tracking began ([as_at_dates.md](series/as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)).
- **Raw `value` is FRED's string.** `.` is missing (a holiday, a period never published, a withdrawn value): `try_cast(value as double)` reads it as null; the clean table holds it as a null double.
- **Reported by each source on its own schedule**, daily to annual; modeled or counted is a property of the source, stated in `series.notes`. `series.publication_periodicity` is the observed publication cadence, not the observation frequency (the daily Indeed series publish weekly, most annual Z.1 series quarterly). Units and seasonal adjustment are per metadata version and can change over a series' life: `latest` rows keep their own vintage's, so read today's labels from `series`.
- **One join per fact**: today's release is the `current` row of `_releases`, the licence the `cc` row of `_fred_tags` (none on 24 series); a series can be filed in two categories and a release can have co-sources, so filter those tables before joining them, or select the series with `in`.
- **`series`, `_catalog`, `_categories` and `_sources` need the catalog**: a series the crawl does not list, or lists on another release than its current one, fails their builds (`catalog_found`, `series_found`, `release_agrees`), so crawl it again (`just scrape --from-scratch fred catalog`) after adding series.
- **Updated by hand**: raw only gains rows, so the lake keeps observations FRED has stopped serving (SP500 and DJIA serve ten years; the lake has theirs from 2016-12-12). A value FRED withdraws outright, together with its vintage, stays and is read as before.

### Usage
Which series are here, how often are they published, on which release and under which licence? DFF is `D`, published `daily` on H.15 Selected Interest Rates; the Indeed series are `D` but `weekly`; 24 Z.1 series state no licence.

```sql
select
    s.series_id,
    s.title,
    s.frequency_short,
    s.publication_periodicity,
    s.first_date,
    s.last_date,
    r.release_name,
    coalesce(t.name, 'unstated') as licence
from duckdata.data.fred.series.series as s
inner join duckdata.data.fred.series._releases as r on r.series_id = s.series_id and r.current
left join duckdata.data.fred.series._fred_tags as t on t.series_id = s.series_id and t.group_id = 'cc'
order by s.series_id;
```

What is the monthly federal funds rate? Latest: 3.88 for 2026-11-01.

```sql
select date as month, value as rate
from duckdata.data.fred.series.observations
where series_id = 'FEDFUNDS' and latest
order by month;
```

Where does FRED file the series held here? Flow of Funds (Z.1) leads with 3,699 of 4,904.

```sql
select major, minor, count(distinct series_id) as series
from duckdata.data.fred.series._categories
where scraped
group by all
order by series desc;
```

How did job openings for early 2015 look in mid-June 2015, against today? April 2015 read 5,376 thousand then and reads 5,598 now.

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
