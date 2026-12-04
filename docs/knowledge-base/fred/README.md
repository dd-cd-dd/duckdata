# FRED: Federal Reserve Economic Data

FRED (<https://fred.stlouisfed.org/>) is the economic time-series database "created and maintained by the Research Division at the Federal Reserve Bank of St. Louis" ([What is FRED](https://fred.stlouisfed.org/help/about/about-fred/what-is-fred/)). It is an aggregator, not a statistical agency: it republishes series from 127 sources, among them BLS, BEA, the Census Bureau, the Federal Reserve Board, the OECD and private firms such as S&P Dow Jones Indices and Indeed, under one id per series (`GDP`, `FEDFUNDS`) and one set of fields. A series is one measure at one frequency for one place: 853,468 of them, grouped into 337 releases and filed in a tree of 5,201 categories; more than half are annual and most are county, state, metro or country breakdowns of a few releases. What a value means (survey or count, methodology, lag) is its source's to say, in the series' `notes` and the source's own documentation. FRED adds one thing its sources mostly lack: [ALFRED](https://alfred.stlouisfed.org/), "a collection of vintage versions of U.S. economic data" ([help](https://alfred.stlouisfed.org/help)), which keeps what a series said on each day FRED updated it. This lake holds FRED's whole catalog, and the full history of the series asked for.

To inspect a table, use `describe duckdata.raw.fred.<dataset>.<table>`: `information_schema` and `duckdb_tables()` report only the last schema segment. There are no `duckdata.data.fred` tables yet; query the raw layer. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

- [Catalog](#catalog-releases-sources-categories-and-series): every release, source, category and series FRED lists, without values
- [Series](#series-observations-revisions-and-metadata): the values of the series asked for, with every revision FRED kept

## Catalog: releases, sources, categories and series

What FRED holds, not the numbers: one table per listing endpoint, one row per item as FRED sent it. Overview, traps and more queries: [catalog/README.md](catalog/README.md); every column: [catalog_data_dictionary.md](catalog/catalog_data_dictionary.md).

### Raw Data: `duckdata.raw.fred.catalog.release_series`
One row per series, on the one release that carries it: `id`, `title`, `units`, `frequency`, `seasonal_adjustment`, `observation_start` and `observation_end`, `last_updated`, `popularity`, `notes`. 853,468 rows.

### Raw Data: `duckdata.raw.fred.catalog.releases`, `sources`, `source_releases`
The 337 releases, the 127 sources and the 383 (source, release) pairs that say who publishes what.

### Raw Data: `duckdata.raw.fred.catalog.category_children`, `category_series`
The category tree (5,201 categories below a root that has no row) and the 1,052,631 filings of series directly under a category.

### Key details
- **Metadata as of one crawl**, replaced whole by the next; about 7,800 series change a day at FRED. `dd_sourced_at` names the crawl.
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
order by popularity desc, id;
```

Which releases hold the most series, and who publishes them? Small Area Income and Poverty Estimates (U.S. Census Bureau) leads with 81,007.

```sql
select
    r.id,
    r.name,
    count(*) as series,
    (
        select string_agg(so.name, '; ' order by so.name)
        from duckdata.raw.fred.catalog.source_releases as sr
        inner join duckdata.raw.fred.catalog.sources as so on sr.source_id = so.id
        where sr.id = r.id
    ) as sources
from duckdata.raw.fred.catalog.releases as r
inner join duckdata.raw.fred.catalog.release_series as rs on r.id = rs.release_id
group by all
order by series desc
limit 10;
```

## Series: observations, revisions and metadata

Everything FRED holds about each series scraped: on 2026-12-04 the 18 of `dd_scrape.fred.included` (S&P 500 and related indexes, Fed interest rates, job postings and labour-market series). One schema for any series, whatever its frequency or units. Overview and quirks: [series/README.md](series/README.md); every column: [series_data_dictionary.md](series/series_data_dictionary.md); the two dates of an observation: [as_at_dates.md](series/as_at_dates.md).

### Raw Data: `duckdata.raw.fred.series.observations`
One row per value an observation has held: `series_id`, `date` (the period), `realtime_start` (the vintage the value was published in) and `value`. A revised observation has one row per revision; the current value is the row of the latest vintage. 165,968 rows for the 18 series, 1 to 55 per date.

### Raw Data: `duckdata.raw.fred.series.series`
One row per version of a series' metadata (title, units, seasonal adjustment, notes), each with the interval it held over, `realtime_start` to `realtime_end`; the current one ends `9999-12-31`.

### Raw Data: `duckdata.raw.fred.series.release`, `tags`
The release that carried the series over each interval, and the series' tags today; the tag of group `cc` is its licence class.

### Key details
- **Two dates per value.** `date` is the effective date: the day, or the first day of the month, quarter or year, or the stated day of a week. `realtime_start` is the as-at date: the ALFRED vintage, a US Central calendar date.
- **Read one value per date**, or revisions count twice: `arg_max(value, (realtime_start, dd_sourced_at))` grouped by `date`. Add `realtime_start <= D` for the series as known on day D.
- **The as-at date can be missing.** ALFRED does not hold SP500 or DJIA: their `realtime_start` is null and only `dd_sourced_at`, the run that first saw a row, says when. Elsewhere it is not always a publication date: an observation older than ALFRED's tracking of its series carries the day tracking began ([as_at_dates.md](series/as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)).
- **`value` is FRED's string.** `.` is missing (a holiday, a period never published, a withdrawn value): `try_cast(value as double)` reads it as null.
- **Reported by each source on its own schedule**, daily to annual; modeled or counted is a property of the source, stated in `series.notes`. Units and seasonal adjustment are per metadata version and can change over a series' life.
- **Updated by hand**: a pull adds the values and revisions the lake lacks and never deletes, so the lake keeps observations FRED has stopped serving (SP500 and DJIA serve ten years).
- **Licence** is per series; storing FRED content is [not settled](../../sourcing/fred/requests.md#access).

### Usage
Which series are here, and how much history and revision does each have? `first_vintage` is null for a series ALFRED does not hold.

```sql
select
    s.id,
    s.title,
    s.frequency_short,
    s.units_short,
    count(distinct o.date) as dates,
    count(*) as value_versions,
    min(o.date) as first_date,
    max(o.date) as last_date,
    min(o.realtime_start) as first_vintage
from duckdata.raw.fred.series.series as s
inner join duckdata.raw.fred.series.observations as o on s.id = o.series_id
where s.realtime_end = '9999-12-31' or s.realtime_end is null
group by all
order by s.id;
```

What is the monthly federal funds rate, as numbers? Latest: 3.88 for 2026-11-01.

```sql
select date::date as month, try_cast(arg_max(value, (realtime_start, dd_sourced_at)) as double) as rate
from duckdata.raw.fred.series.observations
where series_id = 'FEDFUNDS'
group by all
order by month;
```

How did job openings for early 2015 look in mid-June 2015, against today? April 2015 read 5,376 thousand then and reads 5,598 now.

```sql
select
    date,
    arg_max(value, (realtime_start, dd_sourced_at)) filter (where realtime_start <= '2015-06-15') as known_2015_06_15,
    arg_max(value, (realtime_start, dd_sourced_at)) as known_now
from duckdata.raw.fred.series.observations
where series_id = 'JTSJOL' and date between '2015-01-01' and '2015-04-01'
group by all
order by date;
```
