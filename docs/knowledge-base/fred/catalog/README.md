# FRED catalog: releases, sources, categories and series (`fred/catalog`)

The catalog of FRED (Federal Reserve Economic Data, Federal Reserve Bank of St. Louis): every release, source and category, and the metadata of every series, without the observations themselves ([API index](https://fred.stlouisfed.org/docs/api/fred/)). It is what you search to find a FRED series and decide whether it is worth fetching.

Table names are written in full (`duckdata.raw.fred.catalog.release_series`); a local `duckdata.open_lake()` connection calls the catalog `lake`, so swap the prefix there. Counts are from the run stamped 20261204T135435Z (`dd_sourced_at` 2026-12-04 13:54:35 UTC, the only run in the lake) unless stated otherwise. How the API behaves and why the request plan has its shape is in [requests.md](../../../sourcing/fred/requests.md); every column is in [catalog_data_dictionary.md](catalog_data_dictionary.md).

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

`id` is a release, a source, a series (a string such as `UNRATE`) or a category depending on the table. A child table's first column (`source_id`, `release_id`, `category_id`) is the id the request asked for, not a field of FRED's item. The joins:

- `sources.id` = `source_releases.source_id`
- `source_releases.id` = `releases.id` = `release_series.release_id`
- `release_series.id` = `category_series.id`
- `category_series.category_id` = `category_children.id`; `category_children.parent_id` is the parent's `id`, 0 for the root, and always equals `category_children.category_id`

Every key above is unique and every join resolves: 0 orphans in each direction, every release has a source and at least one series, every source has a release, and `release_series` and `category_series` hold the same 853,468 series.

## How we scrape it

`uv run dd-scrape fred catalog fetch` ([catalog.py](../../../../packages/dd_scrape/src/dd_scrape/fred/catalog.py)) needs `FRED_API_KEY` and runs six sweeps of `api.stlouisfed.org/fred` ([request plan](../../../sourcing/fred/requests.md#request-plan)):

- Three root requests: `releases`, `sources` and `category/children` of the root (0).
- `releases` seeds one `release/series` listing per release, `sources` one `source/releases` per source, and each `category/children` item seeds `category/children` and `category/series` for that category. Nothing else seeds anything; series ids are never followed.
- Five endpoints are paged at `limit=1000`, FRED's maximum; `category/children` is not paged. Further pages come from page 0's `count`.
- The crawl is breadth-first: discoveries join the back of the queue and a listing's further pages the front, so a listing's pages follow its first at once: in this run the `Last-Modified` stamps of a multi-page listing span a median of 5 s and at most 81 s (release 308).
- No `realtime_*`, `order_by` or `sort_order` is sent (only the id, `limit`, `offset`, `api_key` and `file_type=json`), so FRED's defaults apply: the current real-time period, `series_id` order for series, ascending.

This run held 12,064 responses, the plan's count, in about 103 minutes (first response 13:54:36, last 15:37:10 UTC): `releases` 1, `sources` 1, `source_releases` 127, `release_series` 1,131, `category_children` 5,202, `category_series` 5,602. They are 2.55 GB of JSON and 108 MB gzipped. The pacing (8 workers, 118 request starts per rolling 60 s against FRED's 120 a minute) and the retry rules are in the [crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api) with the measurements behind them.

Not fetched ([discovery routes](../../../sourcing/fred/requests.md#discovery-routes) gives the cost and, where measured, the reason): observations (v2 `release/observations` included), `tags` and `tags/series`, `series`, `series/categories` and `series/release` per series, `release/tables` and `series/updates`; `releases/dates`, `category/related` and `category` (the root's own name) are simply not done.

## Quirks of the scraper

- **Every response is held as a file.** `.cache/raw/fred/catalog/<run>/<table>/<id>_<offset>.json.gz`, `id` 0 where the endpoint takes none: one gzipped line, FRED's JSON bytes with `{"id":N,"last_modified":"<Last-Modified header>",` spliced in front. Only the id, `Last-Modified` and the item list are landed, and `count` is read for the land check; the envelope's `realtime_*`, `order_by`, `sort_order`, `offset` and `limit` stay in the file. In this run 0 of 12,064 files hold a newline or the string `api_key` (why: [crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api)).
- **`--resume` continues the latest run.** It picks the latest directory holding `*/releases`, re-reads held files for the requests they lead to, fetches only what is missing, and lands with that run's `dd_sourced_at`. It neither refetches nor ages held files: a resume days later mixes old and new responses under one `dd_sourced_at`. Two processes must not crawl one run. A process killed outright (kill -9, power loss) is the same case without the message: every held `.json.gz` is complete, a half-written `.json.tmp` is ignored and refetched, the lake is untouched, and `--resume` finishes the run. Without `--resume` a new run directory starts from the first request and the partial one stays on disk.
- **All six tables are replaced together or not at all.** `land` replaces all six in one transaction, which rolls back unless, table by table, every page of a paged listing states a `count` equal to the items its pages hold and the lake wrote as many rows as the pages hold ([crawl patterns](../../../dev/extraction-patterns.md#crawling-an-api)). A failed count check names the ids whose files to delete before `--resume`. `category_children` states no `count`, so `land` checks only that the lake wrote as many rows as its files hold; that no file is missing rests on the crawl having finished. Any request that fails for good, an Akamai 403, Ctrl-C or a failed check exits non-zero with "nothing landed: run again with --resume", and the lake keeps the previous run.
- **A key FRED adds or drops.** Items are read with a fixed schema. An added key is silently not read and stays in the held file until it is declared in `SWEEPS` and V15; this run sent 0 undeclared item keys. A dropped key reads null, which the NOT NULL constraints reject on every column but `link` and `notes`, so the land fails and nothing is replaced.
- **No key, no run.** Without `FRED_API_KEY` the command exits before creating a run directory. An invalid key is a 400, which is final on the first request ([status codes](../../../sourcing/fred/requests.md#status-codes)).
- **Lineage is per response (one held file), not per table.** `dd_sourced_at` is the run start (whole UTC seconds, the directory stamp), one value on every row. `dd_as_at_date` is the `Last-Modified` of the response that carried the row: 1 value in `releases` and `sources`, 7 in `source_releases`, 275 in `category_children`, 318 in `release_series` and 3,840 in `category_series`. `dd_effective_date` is its UTC date, because the catalog states no period (0 mismatches). See [lineage](../../../dev/ARCHITECTURE.md#lineage) for the general model, which this dataset bends as described below.
- **No change detection.** Every new run (not `--resume`) refetches the whole plan and replaces the tables; there is no HEAD or "unchanged" path.

## Quirks of the scraped data

- **The tables are not an atomic snapshot.** `release_series` pages were generated between 13:55:37 and 14:05:49 UTC, `category_series` pages up to 15:37:10. 9 series changed in between and differ between the two tables in `last_updated` and `observation_end` only, the `category_series` copy being the later: OBFR, OBFR1, OBFR25, OBFR75, OBFR99 and OBFRVOL (release 375), INFECTDISEMVTRACKD, USEPUINDXD and WLEMUINDXD (release 279). Every other field agrees, and the copies of one series within `category_series` agree. Read series attributes from `release_series`, which has one row per series.
- **`dd_as_at_date` can be later than `dd_sourced_at`.** FRED builds series pages on request, so every `release_series` and `category_series` row is stamped after the run began; small lists come from FRED's cache, hours old (`sources` 2026-12-03 23:09:34, `releases` 12:32:02). `category_children` has 1,993 of 5,201 rows after the run start and 3,208 before. This breaks the `dd_as_at_date <= dd_sourced_at` invariant every other dataset keeps ([ARCHITECTURE.md](../../../dev/ARCHITECTURE.md#effective-date)).
- **`dd_effective_date` is not the run date.** All 127 `sources` rows and 784 `category_children` rows carry 2026-12-03, from cached responses; the other rows 2026-12-04.
- **`realtime_start` and `realtime_end` are not series dates.** They are FRED's [real-time period](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html), which defaults to today. Both hold one date per table, equal to each other: 2026-12-04, except `sources` at 2026-12-03 (a cache artefact: [consistency](../../../sourcing/fred/requests.md#consistency-over-a-long-crawl)). `category_children` has no such columns. The series' own span is `observation_start` and `observation_end`.
- **A series is on one release but in up to 8 categories.** Series per number of categories: 1 for 660,493, 2 for 188,528, 3 for 3,136, 4 for 1,124, 5 for 106 and 8 for 81. Count series in `category_series` with `count(distinct id)`, never `count(*)`. `PAYUCSA052SCEN` is under 7 countries in International Data and under Pennsylvania in U.S. Regional Data.
- **`category_series` holds only direct filings.** A category's row set does not include its subcategories' series, so a topic needs the recursive subtree (query 2 below). Of the 8 top-level categories only 5 hold series directly, 3,325 rows between them.
- **The root category (0) has no row.** It is asked only for its children: 8 rows have `parent_id = 0`, 0 rows have `id = 0`, and `category_series` has no `category_id = 0`. Its name is never fetched.
- **Category names repeat; paths do not.** 5,201 categories have 4,665 distinct names ("MSAs" 52 times, "Counties" 49). Identify a category by `id` or by its path from the root.
- **Series titles are not unique.** 853,468 series have 661,978 distinct titles, one shared by up to 20 series. Adjusted and unadjusted variants share a title (UNRATE and UNRATENSA are both "Unemployment Rate"); tell them apart by `id`, `units`, `frequency` and `seasonal_adjustment`.
- **Dates are strings.** `observation_start` and `observation_end` are `YYYY-MM-DD` on every row and compare correctly as text. `last_updated` is `YYYY-MM-DD HH:MM:SS` plus an hour-only offset, `-06` (526,530 rows) or `-05` (326,938); it casts with `::timestamptz` (0 failures), and its local time matches America/Chicago on 853,468 of 853,468 rows. FRED does not name the zone in the API docs, but the [UNRATE page](https://fred.stlouisfed.org/series/UNRATE) shows "7:50 AM CST" where the row has `2026-12-04 07:50:37-06`.
- **Discontinued is only a title tag, and an unreliable one.** 74,919 titles contain `(DISCONTINUED)` (no other spelling). 74,598 end with it, 248 end with a stray `"` after it, and 73 tag a partner country mid-title ("Value of Exports to Sudan (DISCONTINUED) from Ohio"). Match `'%(DISCONTINUED)%'`, not the suffix. Untagged does not mean current: 50,436 untagged series end before 2020, many from closed historical datasets (Penn World Table 7.1: 5,890; Banking and Monetary Statistics, 1914-1941: 1,993); whether FRED considers any of them discontinued is unverified. Tagged does not mean stopped: 23 tagged series end in 2026 or later (RESPPALTNWW ends 2026-12-02).
- **Which series are still updated: the catalog has no status field.** Use the tag together with `observation_end` against `frequency`. `last_updated` alone does not tell you: 5,895 tagged series were updated in the 365 days before the run (release 3's 1,066 tagged series end between 2000 and 2023 and carry `last_updated` 2026-05-19 or 20).
- **Observation dates run from 1086 to 2036.** `observation_start` goes back to 1086-01-01 (POPENA). 565 series end after the run date, up to 2036-10-01 (GDPPOT, NGDPPOT, NROU; that these are projections is unverified).
- **Short codes are ambiguous.** `frequency_short = 'SA'` is Semiannual (2,113 series); `seasonal_adjustment_short = 'SA'` is Seasonally Adjusted, and also 20 series whose long form is "Seasonally Adjusted Annual Rate". "10 Year" is coded both `10 Year` (19) and `10Y` (1). Filter on the long `frequency` and `seasonal_adjustment`.
- **A release can have several sources.** 304 releases have 1 source, 21 have 2, 11 have 3 and 1 has 4. Joining `release_series` through `source_releases` turns 853,468 rows into 949,545, and the catalog cannot say which co-source made a series.
- **`popularity` and `group_popularity` are undocumented.** Both run 0 to 100 and 754,715 series score 0 or 1. `group_popularity` is never below `popularity` and is constant within a title; that it ranks the group of same-title variants is unverified.
- **Text is as FRED sent it.** 57 series titles and 4 category names have leading or trailing spaces. `link` and `notes` are null where FRED omitted the key and never empty; `notes` is null on 71,464 series, 5,042 categories, 205 releases and 117 sources.

## How to find a dataset

Each query ran against run 20261204T135435Z. Search by category for a curated topic, by title for anything else, then read `release_series` for the series' attributes.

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

2. Every untagged series under a category and its subcategories, once each, with what it takes to judge whether it is still updated. For 22 Interest Rates: 26 categories, 1,095 rows, 1,080 series, 726 not tagged discontinued; the first are BAMLH0A0HYM2 (100), DGS10 (97), FEDFUNDS, MORTGAGE30US and T10Y2Y (95). Ids come from `category_series`, attributes from `release_series`.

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

3. Which releases cover a topic, by title. 14 releases; 50 Employment Situation leads (819 series, top popularity 93), then 112 State Employment and Unemployment (132 series, 58) and 257 NBER Macrohistory Database (9 series, 52). `like` is case-sensitive: `title like '%mortgage rate%'` finds 0 series, `ilike` 10.

```sql
select rs.release_id, r.name, count(*) as series,
       count(*) filter (where rs.title not like '%(DISCONTINUED)%') as live,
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

- **The values.** Observations are not crawled: fetch them with [`fred/series/observations`](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) and the series `id`. A series' page is `https://fred.stlouisfed.org/series/<id>`.
- **Revisions and vintages.** Only the current real-time period is asked for. Replaced versions of a series are kept in [ALFRED](https://fred.stlouisfed.org/help/data/understanding-the-data/how-does-fred-update-its-database).
- **When a release comes out.** `releases/dates` is not crawled; `last_updated` is only a series' latest change.
- **Tags, release table layouts, related categories and licences.** `tags/series`, `release/tables`, `category/related` and v2 `copyright_id` are not crawled; geography is only implicit in categories and titles ([discovery routes](../../../sourcing/fred/requests.md#discovery-routes)).
- **Which co-source made a series**, for the 33 releases with more than one source.
- **What `popularity`, `group_popularity` and `press_release` mean.** FRED's API pages use them only as sort keys or show them in examples.
- **Whether the data may be stored.** FRED's API terms restrict caching and databases; whether a lake copy is permitted is not settled ([access](../../../sourcing/fred/requests.md#access)).

## Files

| File | Content |
|---|---|
| [README.md](README.md) | This overview |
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
