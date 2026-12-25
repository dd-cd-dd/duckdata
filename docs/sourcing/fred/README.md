# FRED: Federal Reserve Bank of St. Louis

FRED (Federal Reserve Economic Data, <https://fred.stlouisfed.org/>) is "created and maintained by the Research Division at the Federal Reserve Bank of St. Louis" ([What is FRED](https://fred.stlouisfed.org/help/about/about-fred/what-is-fred/)). It is an aggregator: it republishes series from 127 sources (BLS, BEA, the Federal Reserve Board, Census, the OECD, private firms such as Indeed) under one id scheme and one API. [ALFRED](https://alfred.stlouisfed.org/) is its archive of the versions FRED has replaced, read through the same API. We use one channel, the v1 JSON API at `https://api.stlouisfed.org/fred/` ([index][v1]); the website, the [v2 API][v2] (today's values of a whole release, no vintages) and the Maps API are not used.

## Access rules common to both datasets

Measured on 2026-12-04; the evidence for every row is in [requests.md](requests.md).

| Rule | Detail |
|---|---|
| Key | `FRED_API_KEY`, one per application ([key page](https://fred.stlouisfed.org/docs/api/api_key.html)), sent as `api_key`; never logged, and redacted from every failure text |
| Rate limit | 120 requests per UTC calendar minute for the key, over all endpoints, whatever the result ([limit](requests.md#rate-limit-and-pacing)). Each scraper process paces itself to the whole budget, so two at once overrun it |
| Our pacing | 8 workers behind one limiter of 118 request starts per rolling 60 s (`dd_scrape.fred._api`). A 429 waits until 1 s into the next UTC minute |
| Retries | A timeout, a reset, a 502 and the generic 500 five times with doubling back-off; any other status is final ([status codes](requests.md#status-codes)) |
| Edge block | A burst is answered `403 Access Denied` by the Akamai edge for about 10 minutes, keyless requests included. Never retried: the run stops |
| Realtime parameters | With none, a response is FRED's answer of today and the `realtime_start` and `realtime_end` it echoes are a request or cache date, never stored. The catalog sends none; the series scraper sends the whole range, `1776-07-04` to `9999-12-31` ([real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)) |
| Resume | Each response is one file under `.cache/raw/fred/<dataset>/<run>/`; `--resume` continues the dataset's latest run, asking only for what it does not hold. Resume a crawl that died before starting another scrape of its dataset |

## Datasets we source

| Dataset | Sourcing file | Knowledge base | Lake tables | Cadence |
|---|---|---|---|---|
| Catalog: every release, source, category and series, without values | [requests.md](requests.md) (API behaviour, discovery routes, request plan) | [catalog](../../knowledge-base/fred/catalog/README.md) | `duckdata.raw.fred.catalog`: `releases`, `sources`, `source_releases`, `release_series`, `category_children`, `category_series` (also read by the builds of `duckdata.data.fred.series.series`, `_catalog`, `_categories` and `_sources`) | By hand: 12,064 requests, about 103 minutes. `--from-scratch` only: a crawl lands all six tables, and readers take each table's last crawl. About 7,800 series change a day at FRED |
| Series: observations with every revision, metadata versions, release history and tags of the series asked for | [series.md](series.md) | [series](../../knowledge-base/fred/series/README.md) | `duckdata.raw.fred.series`: `observations`, `series`, `release`, `tags`; built into `duckdata.data.fred.series`: `observations`, `series`, `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags` ([clean tables](../../knowledge-base/fred/series/clean_tables.md)) | By hand: 5 requests for most series. `--from-scratch` lands everything asked for; `--if-changed` leaves out the series whose `last_updated` the lake holds, and of the others the observations it holds ([landing](series.md#scraping-and-change-detection)) |

What the data means and how to query it: [FRED knowledge-base README](../../knowledge-base/fred/README.md).

Scrapers: `packages/dd_scrape/src/dd_scrape/fred/` (`just scrape --from-scratch fred catalog`, `just scrape <--from-scratch|--if-changed> fred series [ID...]`, by default the series of `dd_scrape.fred.included`; [what each mode does](../../dev/ARCHITECTURE.md#change-detection)). Builder: `packages/dd_clean/src/dd_clean/fred/` (`just build fred`). Migrations: `incubator/V15__raw_fred_catalog.sql`, `incubator/V16__raw_fred_series.sql`, `incubator/V17__raw_fred_catalog_row_groups.sql`, `incubator/V18__data_fred_series.sql`, `incubator/V19__data_fred_series_metadata.sql`, `incubator/V26__data_fred_series_catalog.sql`.

## Discovering more

In the lake and this directory:

| Where | Use |
|---|---|
| `duckdata.raw.fred.catalog.release_series` | All 853,468 series with title, units, frequency, span and popularity: where an id for `just scrape --if-changed fred series ID` is found ([queries](../../knowledge-base/fred/catalog/README.md#finding-a-series)) |
| [datasets/README.md](datasets/README.md) | Every kind of data in the catalog, 2,072 rows in 12 topic files, with example series |
| [catalog.md](catalog.md) | A tour of the same catalog by FRED's category tree, from an earlier crawl |
| [Discovery routes](requests.md#discovery-routes) | Every listing endpoint weighed, with what it gives, its cost and why it is used or not |

At FRED:

| Link | Use |
|---|---|
| [API v1 index][v1], [v2][v2] | Endpoint documentation |
| [Categories](https://fred.stlouisfed.org/categories), [Releases](https://fred.stlouisfed.org/releases), [Sources](https://fred.stlouisfed.org/sources), [Tags](https://fred.stlouisfed.org/tags/series) | The website's four ways into the catalog |
| [Release calendar](https://fred.stlouisfed.org/releases/calendar) | When each release is scheduled; not collected |
| [ALFRED](https://alfred.stlouisfed.org/) | A series' vintages: `https://alfred.stlouisfed.org/series?seid=<ID>` |

Not collected:

- Every series outside `dd_scrape.fred.included`: add an id there, or name it: `just scrape --if-changed fred series ID`.
- Release dates (`release/dates`, `releases/dates`), release table layouts (`release/tables`), related categories and the global tag vocabulary: [discovery routes](requests.md#discovery-routes).
- LinkedIn job postings: FRED carries none (0 of 853,468 titles and notes, and 0 hits on 7 API searches of series, sources, releases and tags on 2026-12-04). The Indeed series of release 476 are the nearest.
- Values dated before 1600-01-01, which nine series of release 389 have: `series/observations` does not serve them ([as_at_dates.md](../../knowledge-base/fred/series/as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)).
- What FRED computes on request: `units`, `frequency` and `aggregation_method` transforms, `output_type` 2 to 4.

[v1]: https://fred.stlouisfed.org/docs/api/fred/
[v2]: https://fred.stlouisfed.org/docs/api/fred/v2/index.html
