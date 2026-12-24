# FRED catalog: releases, sources, categories and series (`fred/catalog`)

The catalog of FRED (Federal Reserve Economic Data, Federal Reserve Bank of St. Louis): every release, source and category, and the metadata of every series, without the observations ([API index](https://fred.stlouisfed.org/docs/api/fred/)). Counts are from the crawl of 2026-12-04. Columns are in [catalog_data_dictionary.md](catalog_data_dictionary.md); API behaviour and the request plan in [requests.md](../../../sourcing/fred/requests.md); a tour of the category tree, from an earlier crawl, in [catalog.md](../../../sourcing/fred/catalog.md).

## Tables

`duckdata.raw.fred.catalog` has one table per endpoint swept, one row per item of its response lists, under FRED's field names ([V15](../../../../incubator/V15__raw_fred_catalog.sql)). Raw keeps every crawl beside the others: the rows of a table's last `dd_sourced_at` are its current ones ([landings](../../../dev/ARCHITECTURE.md#landings)), and keys, joins and counts here are of one crawl.

| Table | One row per | Rows | Key | Endpoint |
|---|---|---:|---|---|
| `releases` | Release: a named collection of series published on a schedule ([FRED help](https://fred.stlouisfed.org/help/data/finding-data/browse-release)) | 337 | `id` | [`fred/releases`](https://fred.stlouisfed.org/docs/api/fred/releases.html) |
| `sources` | Source: an agency, firm or person whose releases FRED carries | 127 | `id` | [`fred/sources`](https://fred.stlouisfed.org/docs/api/fred/sources.html) |
| `source_releases` | Release of a source; the release fields repeat `releases` | 383 | (`source_id`, `id`) | [`fred/source/releases`](https://fred.stlouisfed.org/docs/api/fred/source_releases.html) |
| `release_series` | Series, on the one release that carries it | 853,468 | `id` | [`fred/release/series`](https://fred.stlouisfed.org/docs/api/fred/release_series.html) |
| `category_children` | Category other than the root | 5,201 | `id` | [`fred/category/children`](https://fred.stlouisfed.org/docs/api/fred/category_children.html) |
| `category_series` | Series filed directly under a category | 1,052,631 | (`category_id`, `id`) | [`fred/category/series`](https://fred.stlouisfed.org/docs/api/fred/category_series.html) |

Joins, all on unique keys: `sources.id` = `source_releases.source_id`; `source_releases.id` = `releases.id` = `release_series.release_id`; `release_series.id` = `category_series.id`; `category_series.category_id` = `category_children.id`; `category_children.parent_id` = the parent's `id`. Every child row finds its parent, and the source, release and series joins have 0 orphans either way, so both series tables hold the same 853,468 series; 282 categories hold no series directly.

## Running the crawl

`just scrape --from-scratch fred catalog` ([catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py)) sends the 12,064 requests of the [request plan](../../../sourcing/fred/requests.md#request-plan) in about 103 minutes. Pacing, retries, the format of a held response and the landing check are in the [crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api).

- **Whole, from scratch only.** It takes no subset and has no `--if-changed`.
- **No key, no run.** Without `FRED_API_KEY` it exits 2 before any request; an invalid key is a final 400.
- **Responses are held** in `.cache/raw/fred/catalog/<run>/<table>/<id>_<offset>.json.gz` (`id` 0 where the endpoint takes none). Only the item lists and `Last-Modified` are landed; each listing's `count` and the rest of the envelope stay in the file.
- **All six tables land together or not at all.** After a final request failure, an Akamai 403, Ctrl-C or a failed check nothing has landed, readers go on reading the previous crawl, and the command to continue is printed: `just scrape --from-scratch fred catalog --resume`. A failed check names the ids whose files to delete first.
- **A crawl that finds nothing for a table adds no rows to it**, so readers go on reading the previous crawl's rows of that table.
- **`--resume`** continues the latest run's directory, also after a hard kill: it asks only for what the directory lacks and lands under that run's `dd_sourced_at`, so a resume days later mixes old and new responses. Two processes must not crawl one run. Without `--resume` a new run asks for the whole plan, and the partial one cannot be resumed after it.
- **Four FRED series clean tables need the crawl.** `duckdata.data.fred.series.series` takes each series' `group_popularity` from `release_series`, `_catalog` every series and its release from `release_series` and `releases`, `_categories` the filings and their paths from `category_series` and `category_children`, and `_sources` the sources of each series' release from `release_series`, `source_releases` and `sources`; each fails for a series of `observations` these tables do not list (`catalog_found` on `series`, `series_found` on the other three), and `_catalog` and `_sources` for one listed on another release than its current one (`release_agrees`): crawl the catalog again after adding series ([clean tables](../series/clean_tables.md#running-and-rebuilding)).
- **A key FRED adds** is not read until declared in `SWEEPS` and V15 (it stays in the held file). **A key FRED drops** reads null, which NOT NULL rejects on every column but `link` and `notes`, so the land fails.

## Traps

- **Not an atomic snapshot.** The sweeps interleave: `category_series` pages were generated up to 15:37:10 UTC, `release_series` pages by 14:05:49. 9 series (releases 375 and 279) changed between their two pages and differ in `last_updated` and `observation_end`. Read series attributes from `release_series`.
- **`category_series` fans out.** A series is on one release but in up to 8 categories: count series with `count(distinct id)`, never `count(*)`.
- **`category_series` holds only direct filings.** A topic needs the recursive subtree (query 2).
- **The root category (0) has no row and no name.** Start a walk from `parent_id = 0`; `category_series` has no `category_id = 0`.
- **A release can have up to 4 sources** (33 have several), so joining `release_series` through `source_releases` turns 853,468 rows into 949,545, and the catalog cannot say which co-source made a series.
- **Dates are strings.** `observation_start` and `observation_end` compare correctly as text; cast `last_updated::timestamptz` (0 failures) before comparing it with a timestamp.
- **There is no status field, and `(DISCONTINUED)` in the title is unreliable.** 74,919 titles contain it, not always at the end: match `'%(DISCONTINUED)%'`. Untagged does not mean current: 50,436 untagged series end before 2020, many from closed historical datasets (Penn World Table 7.1: 5,890); whether FRED considers them discontinued is unverified. Tagged does not mean stopped: 23 tagged series end in 2026 or later, and 5,895 were updated in the 365 days before the run. Judge liveness from the tag together with `observation_end` against `frequency`, minding that 565 series end after the run date, up to 2036-10-01 (GDPPOT, NGDPPOT, NROU; that these are projections is unverified).

## Finding a series

Raw keeps every crawl, so each table is filtered to its last `dd_sourced_at`. On a local `duckdata.open_lake()` connection, swap the `duckdata.` prefix for `lake.`.

1. A category by its path from the root ("Money, Banking, & Finance > Interest Rates" is 22).

```sql
with recursive children as (
    from duckdata.raw.fred.catalog.category_children
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.category_children)
), tree(id, path) as (
    select id, name from children where parent_id = 0
    union all
    select c.id, tree.path || ' > ' || c.name
    from children c join tree on c.parent_id = tree.id
)
select id, path from tree where path ilike '%> Interest Rates%' order by path;
```

2. Every untagged series under category 22 and its subcategories, once each: ids from `category_series`, attributes from `release_series`. 726 series, led by BAMLH0A0HYM2, DGS10, FEDFUNDS, MORTGAGE30US and T10Y2Y.

```sql
with recursive children as (
    from duckdata.raw.fred.catalog.category_children
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.category_children)
), sub(id) as (
    select 22
    union all
    select c.id from children c join sub on c.parent_id = sub.id
)
select id, title, frequency_short, observation_end, last_updated, popularity
from duckdata.raw.fred.catalog.release_series
where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
  and title not like '%(DISCONTINUED)%'
  and id in (
      select id from duckdata.raw.fred.catalog.category_series
      where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.category_series)
        and category_id in (select id from sub))
order by popularity desc, id;
```

3. One series with its release, sources and every category path. UNRATE gives one row (Employment Situation; U.S. Bureau of Labor Statistics; "Population, Employment, & Labor Markets > Current Population Survey (Household Survey) > Unemployment Rate"); `PAYUCSA052SCEN` gives 8.

```sql
with recursive children as (
    from duckdata.raw.fred.catalog.category_children
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.category_children)
), filings as (
    from duckdata.raw.fred.catalog.category_series
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.category_series)
), listed as (
    from duckdata.raw.fred.catalog.release_series
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.release_series)
), releases as (
    from duckdata.raw.fred.catalog.releases
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.releases)
), pairs as (
    from duckdata.raw.fred.catalog.source_releases
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.source_releases)
), publishers as (
    from duckdata.raw.fred.catalog.sources
    where dd_sourced_at = (select max(dd_sourced_at) from duckdata.raw.fred.catalog.sources)
), up(series_id, id, path) as (
    select cs.id, cc.parent_id, cc.name
    from filings cs join children cc on cc.id = cs.category_id
    where cs.id = 'UNRATE'
    union all
    select up.series_id, cc.parent_id, cc.name || ' > ' || up.path
    from up join children cc on cc.id = up.id
)
select rs.id, rs.title, rs.units, rs.frequency, rs.seasonal_adjustment,
       rs.observation_start, rs.observation_end, rs.last_updated, r.name as release,
       (select string_agg(so.name, '; ' order by so.name)
        from pairs sr join publishers so on so.id = sr.source_id
        where sr.id = rs.release_id) as sources,
       up.path as category
from listed rs
join releases r on r.id = rs.release_id
join up on up.series_id = rs.id and up.id = 0
order by category;
```

## Not in the catalog

The values, revisions and vintages, and the tags, of the series asked for are in [`fred/series`](../series/README.md) ([`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) with the series `id`; vintages from [ALFRED](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database)). Not in the lake at all: release dates (`last_updated` is only a series' latest change), the tags and licences of every other series, table layouts and related categories: what is not crawled and why is in [discovery routes](../../../sourcing/fred/requests.md#discovery-routes).

## References

| Document | What it covers |
|---|---|
| [FRED API v1](https://fred.stlouisfed.org/docs/api/fred/) | Index of endpoints |
| [`fred/releases`](https://fred.stlouisfed.org/docs/api/fred/releases.html), [`fred/sources`](https://fred.stlouisfed.org/docs/api/fred/sources.html), [`fred/source/releases`](https://fred.stlouisfed.org/docs/api/fred/source_releases.html) | Release and source lists; `link` and `notes` optional; `press_release` only as a sort key |
| [`fred/release/series`](https://fred.stlouisfed.org/docs/api/fred/release_series.html), [`fred/category/series`](https://fred.stlouisfed.org/docs/api/fred/category_series.html) | Series listings; series fields shown by example only |
| [`fred/category/children`](https://fred.stlouisfed.org/docs/api/fred/category_children.html) | Child categories; `category_id` default 0, the root |
| [Real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) | What `realtime_start` and `realtime_end` mean |
| [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) | The next call: a series' values |
| [Date format](https://fred.stlouisfed.org/help/data/understanding-the-data/date-format) | Lower frequencies dated by the first day of the period |
| [How FRED updates its database](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database) | Vintages, and replaced versions archived in ALFRED |
| [Browse by release](https://fred.stlouisfed.org/help/data/finding-data/browse-release) | What a release is |
| [API keys](https://fred.stlouisfed.org/docs/api/api_key.html), [API terms](https://fred.stlouisfed.org/legal/#api) | Key requirement; terms of use |
