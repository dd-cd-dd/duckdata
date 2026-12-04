# FRED catalog: releases, sources, categories and series (`fred/catalog`)

The catalog of FRED (Federal Reserve Economic Data, Federal Reserve Bank of St. Louis): every release, source and category, and the metadata of every series, without the observations themselves ([API index](https://fred.stlouisfed.org/docs/api/fred/)). It is what you search to find a FRED series and decide whether it is worth fetching.

Counts are from the run stamped 20261204T135435Z (`dd_sourced_at` 2026-12-04 13:54:35 UTC, the only run in the lake). Every column is in [catalog_data_dictionary.md](catalog_data_dictionary.md); API behaviour and the request plan are in [requests.md](../../../sourcing/fred/requests.md).

## What the catalog is

One table per API endpoint swept, one row per item of its response lists, columns under FRED's names ([V15](../../../../incubator/V15__raw_fred_catalog.sql)).

| Table | One row per | Rows | Key | Endpoint |
|---|---|---:|---|---|
| `releases` | Release: a named collection of series published on a schedule ([FRED help](https://fred.stlouisfed.org/help/data/finding-data/browse-release)) | 337 | `id` | [`fred/releases`](https://fred.stlouisfed.org/docs/api/fred/releases.html) |
| `sources` | Source: an agency, firm or person whose releases FRED carries | 127 | `id` | [`fred/sources`](https://fred.stlouisfed.org/docs/api/fred/sources.html) |
| `source_releases` | Release of a source; the release fields repeat `releases` | 383 | (`source_id`, `id`) | [`fred/source/releases`](https://fred.stlouisfed.org/docs/api/fred/source_releases.html) |
| `release_series` | Series, on the one release that carries it | 853,468 | `id` | [`fred/release/series`](https://fred.stlouisfed.org/docs/api/fred/release_series.html) |
| `category_children` | Category other than the root | 5,201 | `id` | [`fred/category/children`](https://fred.stlouisfed.org/docs/api/fred/category_children.html) |
| `category_series` | Series filed directly under a category | 1,052,631 | (`category_id`, `id`) | [`fred/category/series`](https://fred.stlouisfed.org/docs/api/fred/category_series.html) |

`id` is a release, a source, a series (a string such as `UNRATE`) or a category depending on the table. A child table's first column (`source_id`, `release_id`, `category_id`) is the id the request asked for, not a field of FRED's item. The joins, all on unique keys; every child row finds its parent, and the source, release and series joins have 0 orphans in either direction (so `release_series` and `category_series` hold the same 853,468 series), but 282 categories hold no series directly:

- `sources.id` = `source_releases.source_id`
- `source_releases.id` = `releases.id` = `release_series.release_id`
- `release_series.id` = `category_series.id`
- `category_series.category_id` = `category_children.id`; `category_children.parent_id` (equal to its `category_id`) is the parent's `id`, 0 for the root

## How we scrape it

`uv run dd-scrape fred catalog fetch` ([catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py)) runs the six sweeps of the [request plan](../../../sourcing/fred/requests.md#request-plan) against `api.stlouisfed.org/fred`: 12,064 responses in about 103 minutes, 108 MB gzipped. Three root requests (`releases`, `sources`, `category/children` of 0) seed everything else; series ids are never followed. No `realtime_*`, `order_by` or `sort_order` is sent, so FRED's defaults apply: the current real-time period, ascending `series_id` for series listings (`release_id`, `source_id` for the others). Pacing, retries and the paging order are in the [crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api); what is not fetched, and why, in [discovery routes](../../../sourcing/fred/requests.md#discovery-routes).

## Quirks of the scraper

- **No key, no run.** Without `FRED_API_KEY` the command exits before creating a run directory; an invalid key is a 400, final on the first request ([status codes](../../../sourcing/fred/requests.md#status-codes)).
- **Every response is held as a file.** `.cache/raw/fred/catalog/<run>/<table>/<id>_<offset>.json.gz` (`id` 0 where the endpoint takes none): one gzipped line: FRED's JSON object as sent, its opening `{` replaced by `{"id":N,"last_modified":"<Last-Modified header>",` ([crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api)). Only the id, `Last-Modified` and the item list are landed; the envelope's `count`, `realtime_*`, `order_by`, `sort_order`, `offset` and `limit` stay in the file. None of this run's 12,064 files holds the string `api_key`.
- **`--resume` continues the latest run.** It picks the latest directory holding `*/releases`, fetches only what is missing and lands with that run's `dd_sourced_at`, never refetching held files: a resume days later mixes old and new responses under one `dd_sourced_at`. Two processes must not crawl one run. After a hard kill (kill -9, power loss) every held `.json.gz` is complete, a half-written `.json.tmp` is refetched, the lake is untouched, and `--resume` finishes the run. Without `--resume` a new run directory starts from the first request, refetches the whole plan (there is no change detection) and leaves the partial one on disk.
- **All six tables are replaced together or not at all.** `land` replaces them in one transaction, after a check of each listing's pages against its stated `count` and of rows written against items held ([crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api)). A failed check names the ids whose files to delete before `--resume`. The check covers the pages within a listing; that no listing is missing altogether (and, as `category_children` states no `count`, that no category is missing) rests on `land` running only after the crawl finished. Any final request failure, an Akamai 403, Ctrl-C or a failed check exits non-zero with "nothing landed: run again with --resume", and the lake keeps the previous run.
- **A key FRED adds or drops.** Items are read with a fixed schema. An added key is silently not read and stays in the held file until declared in `SWEEPS` and V15 (this run sent none; [crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api)). A dropped key reads null, which the NOT NULL constraints reject on every column but `link` and `notes`, so the land fails and nothing is replaced.

## Quirks of the scraped data

- **Lineage is per response and can postdate the run.** `dd_sourced_at` is the run start, one value on every row. `dd_as_at_date` is the `Last-Modified` of the page that carried the row and `dd_effective_date` its UTC date. FRED builds series pages on request, so every `release_series` and `category_series` row, and 1,993 of 5,201 `category_children` rows, has `dd_as_at_date` after `dd_sourced_at`, breaking the invariant every other dataset keeps ([ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#effective-date)). Small lists come from FRED's cache, hours old, so all `sources` rows and 784 `category_children` rows carry `dd_effective_date` 2026-12-03, not the run date.
- **The tables are not an atomic snapshot.** The sweeps interleave: `release_series` pages were generated between 13:55:37 and 14:05:49 UTC, `category_series` pages between 13:55:36 and 15:37:10. 9 series changed between their two pages and differ in `last_updated` and `observation_end` only, the `category_series` copy being the later: OBFR, OBFR1, OBFR25, OBFR75, OBFR99 and OBFRVOL (release 375), INFECTDISEMVTRACKD, USEPUINDXD and WLEMUINDXD (release 279). Read series attributes from `release_series`, which has one row per series.
- **`realtime_start` and `realtime_end` are not series dates.** They are FRED's [real-time period](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html), defaulting to today as of when FRED generated the response: one value per table, 2026-12-04 except 2026-12-03 in the cached `sources`. The series' own span is `observation_start` and `observation_end`.
- **A series is on one release but in up to 8 categories.** Count series in `category_series` with `count(distinct id)`, never `count(*)`. `PAYUCSA052SCEN` is under 7 countries in International Data and under Pennsylvania in U.S. Regional Data.
- **`category_series` holds only direct filings.** A category's rows do not include its subcategories' series, so a topic needs the recursive subtree (query 2). Only 5 of the 8 top-level categories hold series directly, 3,325 rows between them.
- **The root category (0) has no row and no name.** It is asked only for its children: start a walk from `parent_id = 0` (8 rows); `category_series` has no `category_id = 0`.
- **Names and titles repeat.** 5,201 categories have 4,665 distinct names ("MSAs" 52 times): identify a category by `id` or by its path from the root. 853,468 series have 661,978 distinct titles, up to 20 series per title; adjusted and unadjusted variants share one (UNRATE and UNRATENSA are both "Unemployment Rate"), so tell them apart by `id`, `units`, `frequency` and `seasonal_adjustment`.
- **Dates are strings.** `observation_start` and `observation_end` are `YYYY-MM-DD` and compare correctly as text. `last_updated` is `YYYY-MM-DD HH:MM:SS` plus `-06` or `-05`: cast it with `::timestamptz` (0 failures) before comparing. That the offset is US Central is inferred: it matches America/Chicago on every row, and the [UNRATE page](https://fred.stlouisfed.org/series/UNRATE) shows "7:50 AM CST" for `2026-12-04 07:50:37-06`; the API docs name no zone.
- **There is no status field, and `(DISCONTINUED)` in the title is an unreliable flag.** 74,919 titles contain it, not always at the end ("Value of Exports to Sudan (DISCONTINUED) from Ohio"), so match `'%(DISCONTINUED)%'`, not the suffix. Untagged does not mean current: 50,436 untagged series end before 2020, many from closed historical datasets (Penn World Table 7.1: 5,890); whether FRED considers any of them discontinued is unverified. Tagged does not mean stopped: 23 tagged series end in 2026 or later. `last_updated` does not settle it either: 5,895 tagged series were updated in the 365 days before the run. Judge liveness from the tag together with `observation_end` against `frequency`, minding that 565 series end after the run date, up to 2036-10-01 (GDPPOT, NGDPPOT, NROU; that these are projections is unverified).
- **Short codes are ambiguous.** `frequency_short = 'SA'` is Semiannual; `seasonal_adjustment_short = 'SA'` is Seasonally Adjusted and also 20 "Seasonally Adjusted Annual Rate" series. "10 Year" is coded both `10 Year` and `10Y`. Filter on the long `frequency` and `seasonal_adjustment`.
- **A release can have several sources.** 33 releases have 2 to 4, so joining `release_series` through `source_releases` turns 853,468 rows into 949,545, and the catalog cannot say which co-source made a series.
- **Text is as FRED sent it.** 57 series titles and 4 category names have leading or trailing spaces. `link` and `notes` are null where FRED omitted the key, never empty.

## How to find a dataset

Search by category for a curated topic, by title for anything else, then read `release_series` for the series' attributes. Each query ran against run 20261204T135435Z. On a local `duckdata.open_lake()` connection the catalog is `lake`: swap the `duckdata.` prefix.

1. A category by its path. 28 rows, among them 22 "Money, Banking, & Finance > Interest Rates" and 114 "... > Interest Rates > Mortgage Rates".

```sql
with recursive tree(id, path) as (
    select id, name from duckdata.raw.fred.catalog.category_children where parent_id = 0
    union all
    select c.id, tree.path || ' > ' || c.name
    from duckdata.raw.fred.catalog.category_children c join tree on c.parent_id = tree.id
)
select id, path from tree where path ilike '%> Interest Rates%' order by path;
```

2. Every untagged series under a category and its subcategories, once each, with what it takes to judge whether it is still updated: ids from `category_series`, attributes from `release_series`. For 22 Interest Rates: 26 categories, 1,095 `category_series` rows, 1,080 series, of which the query returns the 726 untagged; the first are BAMLH0A0HYM2 (100), DGS10 (97), FEDFUNDS, MORTGAGE30US and T10Y2Y (95).

```sql
with recursive sub(id) as (
    select 22
    union all
    select c.id from duckdata.raw.fred.catalog.category_children c join sub on c.parent_id = sub.id
)
select distinct rs.id, rs.title, rs.frequency_short, rs.observation_end, rs.last_updated, rs.popularity
from duckdata.raw.fred.catalog.category_series s
join duckdata.raw.fred.catalog.release_series rs on rs.id = s.id
where s.category_id in (select id from sub) and rs.title not like '%(DISCONTINUED)%'
order by rs.popularity desc, rs.id;
```

3. Which releases cover a topic, by title. 14 releases; 50 Employment Situation leads (819 series, top popularity 93), then 112 State Employment and Unemployment (132, 58) and 257 NBER Macrohistory Database (9, 52). `like` is case-sensitive: `title like '%mortgage rate%'` finds 0 series, `ilike` 10.

```sql
select rs.release_id, r.name, count(*) as series,
       count(*) filter (where rs.title not like '%(DISCONTINUED)%') as untagged,
       max(rs.popularity) as top_popularity
from duckdata.raw.fred.catalog.release_series rs
join duckdata.raw.fred.catalog.releases r on r.id = rs.release_id
where rs.title ilike '%unemployment rate%'
group by all
order by top_popularity desc, series desc;
```

4. Everything known about one series: what it measures, its span and last update, its release, its release's sources and every category path it is filed under. UNRATE gives one row (Percent, Monthly, Seasonally Adjusted, 1948-01-01 to 2026-11-01, updated 2026-12-04 07:50:37-06; Employment Situation; U.S. Bureau of Labor Statistics; "Population, Employment, & Labor Markets > Current Population Survey (Household Survey) > Unemployment Rate"); `PAYUCSA052SCEN` gives 8.

```sql
with recursive up(series_id, id, path) as (
    select cs.id, cc.parent_id, cc.name
    from duckdata.raw.fred.catalog.category_series cs
    join duckdata.raw.fred.catalog.category_children cc on cc.id = cs.category_id
    where cs.id = 'UNRATE'
    union all
    select up.series_id, cc.parent_id, cc.name || ' > ' || up.path
    from up join duckdata.raw.fred.catalog.category_children cc on cc.id = up.id
)
select rs.id, rs.title, rs.units, rs.frequency, rs.seasonal_adjustment,
       rs.observation_start, rs.observation_end, rs.last_updated, r.name as release,
       (select string_agg(so.name, '; ' order by so.name)
        from duckdata.raw.fred.catalog.source_releases sr
        join duckdata.raw.fred.catalog.sources so on so.id = sr.source_id
        where sr.id = rs.release_id) as sources,
       up.path as category
from duckdata.raw.fred.catalog.release_series rs
join duckdata.raw.fred.catalog.releases r on r.id = rs.release_id
join up on up.series_id = rs.id and up.id = 0
order by category;
```

## What the catalog cannot tell you

What is not crawled, its cost and the reason are in [discovery routes](../../../sourcing/fred/requests.md#discovery-routes).

- **The values.** Fetch them with [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) and the series `id`; a series' page is `https://fred.stlouisfed.org/series/<id>`.
- **Revisions and vintages.** Only the current real-time period is asked for; replaced versions are kept in [ALFRED](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database).
- **When a release comes out.** `releases/dates` is not crawled; `last_updated` is only a series' latest change.
- **Tags, release table layouts, related categories and licences** (`tags/series`, `release/tables`, `category/related`, v2 `copyright_id`). Geography is only implicit in categories and titles.
- **What `popularity`, `group_popularity` and `press_release` mean.** FRED's API pages use them only as sort keys or show them in examples; what the data shows is in the [data dictionary](catalog_data_dictionary.md).
- **Whether the data may be stored.** FRED's API terms restrict caching and databases; whether a lake copy is permitted is not settled ([access](../../../sourcing/fred/requests.md#access)).

## Files

| File | Content |
|---|---|
| [catalog_data_dictionary.md](catalog_data_dictionary.md) | The six tables, field by field |
| [requests.md](../../../sourcing/fred/requests.md) | API behaviour, rate limit, status codes, discovery routes, request plan |
| [catalog.md](../../../sourcing/fred/catalog.md) | A tour of the category tree, from an earlier crawl with the previous crawler |
| [extraction-patterns.md](../../../dev/extraction-patterns.md#crawling-an-api) | The crawl's patterns, used and rejected |
| [ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#lineage) | The lineage columns |
| [catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py), [test_fred.py](../../../../packages/dd_scrape/tests/test_fred.py) | The crawler, the sink and their tests |
| [V15__raw_fred_catalog.sql](../../../../incubator/V15__raw_fred_catalog.sql) | Table DDL |

## References

| Document | What it covers |
|---|---|
| [FRED API v1](https://fred.stlouisfed.org/docs/api/fred/) | Index of endpoints by categories, releases, series, sources and tags |
| [`fred/releases`](https://fred.stlouisfed.org/docs/api/fred/releases.html), [`fred/sources`](https://fred.stlouisfed.org/docs/api/fred/sources.html), [`fred/source/releases`](https://fred.stlouisfed.org/docs/api/fred/source_releases.html) | The release and source lists; `link` and `notes` optional; `press_release` only as a sort key |
| [`fred/release/series`](https://fred.stlouisfed.org/docs/api/fred/release_series.html), [`fred/category/series`](https://fred.stlouisfed.org/docs/api/fred/category_series.html) | Series listings: paging, default order `series_id` ascending, series fields shown by example only |
| [`fred/category/children`](https://fred.stlouisfed.org/docs/api/fred/category_children.html) | Child categories; `category_id` default 0, the root |
| [Real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) | What `realtime_start` and `realtime_end` mean; FRED and ALFRED modes |
| [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) | The next call: a series' values |
| [Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format) | Lower frequencies dated by the first day of the period |
| [How FRED updates its database](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database) | Vintages, and replaced versions archived in ALFRED |
| [Browse by release](https://fred.stlouisfed.org/help/data/finding-data/browse-release) | What a release is |
| [API keys](https://fred.stlouisfed.org/docs/api/api_key.html), [API terms](https://fred.stlouisfed.org/legal/#api) | Key requirement; terms of use |
