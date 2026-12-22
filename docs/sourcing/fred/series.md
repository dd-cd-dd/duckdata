# FRED series: observations, revisions and metadata (`fred/series`)

Everything FRED holds about the series ids it is given, from the per-series endpoints of the FRED API ([index][v1]; find an id in `duckdata.raw.fred.catalog.release_series` or the [category walk](datasets/README.md)). Lands in `duckdata.raw.fred.series` (`observations`, `series`, `release`, `tags`), declared by [V16](../../../incubator/V16__raw_fred_series.sql) and written by `dd-scrape fred series fetch` (`dd_scrape.fred.series`), then built into `duckdata.data.fred.series` (`observations`, `series`, `_releases`, `_catalog`, `_categories`, `_sources`, `_fred_tags`) by `dd-clean fred build` ([clean tables](../../knowledge-base/fred/series/clean_tables.md)). Given no ids it pulls the 4,904 series of `dd_scrape.fred.included`: the 18 S&P 500, Fed interest-rate and job-postings series the schema was designed on, then the 4,886 series directly about mortgages (rates, rate locks, delinquencies, repayments, loan values, lending standards, MBS). At five requests a series and FRED's 120 a minute, that run takes about three and a half hours, and lands once every response is held.

Per series the scraper asks for its vintage dates, then for every value each observation has held, every version of its metadata, the release that carried it over time and its tags. Pacing, retries and status codes are in [requests.md](requests.md) and shared with the catalog crawl; what the columns mean, and where the as-at date is missing, in the [knowledge base](../../knowledge-base/fred/series/README.md). Every figure is from 2026-12-04: probes of 23 series (the samples were scratch and are not committed) and the live runs at the end.

## Request plan

`GET https://api.stlouisfed.org/fred/<endpoint>?series_id=<ID>` with `api_key` and `file_type=json`. "Whole range" is `realtime_start=1776-07-04&realtime_end=9999-12-31`.

| # | Request | Asked | Lands in |
|---|---|---|---|
| 1 | `series/vintagedates?limit=10000&offset=k` (its default range is the whole one) | Once per series, first | Nothing: the list only cuts the realtime range of 2, and is the distinct `realtime_start` of the series' observations (15 of 16 series; DFEDTARU's rows state 1,327 more) |
| 2 | `series/observations?realtime_start=a&realtime_end=b&limit=100000&offset=k` | Once per 1,999 vintage dates: the first range starts at `1776-07-04`, each next one at its first vintage date, each ends the day before the next, the last at `9999-12-31`. One whole-range request up to 1,999 vintages | `observations` |
| 3 | `series` over the whole range | Once | `series` |
| 4 | `series/release` over the whole range | Once | `release` |
| 5 | `series/tags?limit=1000&offset=k`, no range | Once | `tags` |

- **A series ALFRED does not hold** (SP500, DJIA) answers 1 with a 400 "The series does not exist in ALFRED but may exist in FRED". That is an answer, not a failure: 2 to 4 are then asked with no realtime parameters, and the dates FRED echoes in their realtime fields (a request or cache date) are not kept.
- **Cost**: 4 requests and one per 1,999 vintage dates. 5 for most series, 6 for DFEDTARU (3,860 vintages), 7 for DFF (5,179), 5 for a series not in ALFRED. `series/tags` is the slow one (0.5 to 2.8 s).
- **Paging**: each page leads to the next while `offset + limit < count`. No response of the 23 series needed a second page (most vintage dates 5,179, most rows in one range 32,302, most tags 16).
- **Never sent**: `output_type` 2 to 4, `units`, `frequency`, `aggregation_method` and `vintage_dates` (derived or clipped views of 2); `series/categories` (in the catalog); the plain observations of a series ALFRED holds (they equal the latest row per date, 21 of 21 series).

## What the API does

| Fact | Evidence |
|---|---|
| With no realtime parameters every endpoint but `series/vintagedates` answers for today, and the `realtime_start` and `realtime_end` on each row are one request or cache date | Fetched 2026-12-04: IHLIDXUS rows said 2026-11-18, DFEDTAR 2026-10-26, FEDFUNDS 2026-12-03 and, minutes later, 2026-12-01. The vintage is stated only over a range ([real-time periods][rt]) |
| Over the whole range a row is one value of one date with the days it held, both inclusive, `9999-12-31` if it still does | Per date the intervals leave no gap and consecutive rows differ in value; the rows ending `9999-12-31` equal the plain response (21 of 21 series) |
| Largest page: 100,000 observations, 10,000 vintage dates | `limit=100001` and `limit=10001` are a 400 "Variable limit is not between 1 and N". `count` is the true total, an offset past the end a 200 with an empty list, and 4 pages of 10,000 equal the one 32,302-row response. `series/tags` echoes `limit` 1,000 by default; more was not tried (unverified) |
| A realtime range may hold 2,000 vintage dates | 2,001 is a 400 "There are N vintage dates in the specified real-time period ... exceeds the maximum number of vintage dates allowed for this file type (2000)" |
| A bound that is a real date but not a vintage date counts as one more | 2,000 inside with a non-vintage end: 400 reporting 2,001; 1,999: 200. `1776-07-04` and `9999-12-31` add nothing. Hence 1,999 per range |
| A request over part of the range clips each row's `realtime_start` and `realtime_end` to it | DFF: 74,604 rows over 3 ranges for 28,118 value versions. Per date, sorted by `realtime_start`, a row is kept when its value differs from the row before: this reproduced the unwindowed rows exactly (FEDFUNDS 923) |
| `series/vintagedates` takes a realtime range, both ends inclusive | `realtime_start=2026-11-02&realtime_end=2026-11-10` on DFF: the 7 vintage dates from 2026-11-02 to 2026-11-10 |
| No observation before 1600-01-01 | `observation_start` before it is a 400; nine series start earlier ([as_at_dates.md](../../knowledge-base/fred/series/as_at_dates.md#where-the-as-at-date-is-missing-or-is-not-a-publication-date)) |
| A 400 carries no `Last-Modified` | 15 of 15 recorded |
| An id FRED does not know | 400 "The series does not exist." on every endpoint. Ids are `[A-Z0-9]+` (853,468 of 853,468 in the catalog); a lowercase id is accepted, so the scraper uppercases what it is given |

## How a run works

- **Held responses.** As the catalog crawl: one gzipped line per response under `.cache/raw/fred/series/<stamp>/<endpoint>/<id>_<realtime_start>_<realtime_end>_<offset>.json.gz` (the two dates empty where no range was asked), FRED's bytes behind `id` and `last_modified`. The 400 that is an answer ("does not exist in ALFRED" on 1) is held too, without `last_modified`.
- **Resume.** `--resume` re-enters the latest run directory and fetches only what it does not hold, for the ids given on that command line. The ranges are cut from the vintage dates the run holds: resumed after a series' last range (1,999 vintage dates at most when cut) has grown past 2,000, FRED refuses that range and the run ends with its 400; start a new run.
- **Landing**, one transaction once every response is held. `observations` only gains rows: a row is written unless the row most recently sourced for its (`series_id`, `date`, `realtime_start`) has the same `value`. So a second pull adds nothing, a value FRED stops serving stays (SP500 keeps a rolling ten years), and a value changed without a new vintage is a second row. `series`, `release` and `tags` keep every pull: a series' fetched rows (its pull) land beside the ones held, unless the table holds a pull of the series whose latest `dd_as_at_date` is the fetched rows' latest, and never twice from one run, so landing a run twice adds nothing. `--force` lands them anyway, a second copy with a newer `dd_sourced_at` (`observations` keeps its own rule). The `Last-Modified` of `release` and `tags` is about when FRED generated the response, so most of their pulls land a new copy. Readers take a series' current pull: the rows of its last `dd_sourced_at` holding its latest `dd_as_at_date`. A series whose `release` or `tags` answer comes back empty keeps its old pull current.
- **Failures.** An unknown id, a request that fails for good, the edge's 403 or Ctrl-C end the run non-zero with nothing landed; fix the ids or wait, then `--resume`.

```bash
uv run dd-scrape fred series fetch                             # the series of dd_scrape.fred.included
uv run dd-scrape fred series fetch SP500 DFF PAYEMS            # these three instead: 17 requests, a few seconds
uv run dd-scrape fred series fetch SP500 DFF PAYEMS --resume   # continue the latest run after it died
uv run dd-scrape fred series fetch SP500 DFF PAYEMS --force    # land series, release and tags even when unchanged
```

## Measured live

2026-12-04 22:37 to 23:53 UTC, into the local lake.

| Step | Result |
|---|---|
| `fetch DFEDTARU PAYEMS SP500`, interrupted by SIGINT with 7 responses held | Exit 1, nothing landed; the 6 requests in flight were answered and kept: 13 of 16 held |
| The same with `--resume` | 3 requests (the 3 not held; the 13 files untouched). Landed 22,869 observations, 4 `series`, 3 `release`, 31 `tags` |
| DFEDTARU (daily, never revised, 3,860 vintages: 2 ranges) | 6,563 rows = the plain request's `count`; 5,187 distinct `realtime_start` |
| PAYEMS (monthly, 862 vintages) | 13,697 rows = `count` of the whole-range request; 1,055 dates; 2 metadata versions |
| SP500 (not in ALFRED) | 2,609 rows = the plain `count`, every `realtime_start` null |
| A second run, `fetch dfedtaru PAYEMS SP500 DFF` (23 requests, 6.8 s) | 28,119 observations written, all DFF's (3 ranges; 26,454 dates and 5,179 vintages, as the API states); none for the three already held. 0 keys held twice in 50,988 rows |
| Latest value per date against the plain request | Equal on 4 of 4 series (36,681 dates) |
| `fetch` with no ids, the 18 series of `dd_scrape.fred.included` (23:00:48) | 95 responses in 37 s (98 requests: three generic 500s, each retried once). 126,067 observations written, all of the 14 series the lake did not hold yet, none for the four it did; 32 `series`, 23 `release` and 177 `tags` rows |
| The same again (23:04:14) | 95 requests in 9 s; 1 observation written: DJIA's 2026-12-04, which FRED published at 23:01:33, after the first run had held DJIA |
| Those 18 series against the responses held, stitched by a script that shares no code with the scraper | The same (`date`, `realtime_start`, `value`) rows on 18 of 18 (165,968). No date has a gap between two realtime intervals or a last interval that ends before `9999-12-31` |
| `fetch` with no ids after the scraper was simplified (23:52:38), killed with SIGKILL at 37 of 95 responses held, then `--resume` | Nothing landed by the killed run; the resume made 58 requests, none for a response already held, and wrote 0 observations: the four tables equal the ones before it in every column but `dd_sourced_at`. The same 95 responses landed into an empty lake: the same 165,968 observations, DJIA's with the `Last-Modified` of its 23:01:33 update |
| Those 18 series against FRED asked another way (62 requests) | Latest row per date equals the plain request on 18 of 18 after the second run (17 before it). Read as of a vintage date `V` (per date the greatest `realtime_start <= V`), the lake equals the request with `realtime_start=realtime_end=V` for the first, middle and last vintage of each of the 16 series ALFRED holds: 44 of 44 |

## Updates and revisions

| Aspect | Value |
|---|---|
| Update frequency | Per series, on its source's schedule: daily series each business day, monthly ones once a month. About 7,800 series update a day ([requests.md](requests.md#consistency-over-a-long-crawl)) |
| Revised | Yes, and FRED keeps every revision it saw as a vintage (ALFRED), back to the day it began tracking the series. Not for the series ALFRED does not hold, where a revision is caught only between two pulls |
| Dropped upstream | Licence-windowed series lose their oldest observations (SP500 and DJIA serve ten years, BAMLH0A0HYM2 three) |
| Detecting a change | `Last-Modified` of `series` and `series/observations` is the series' last update; the scraper pulls everything each run and uses it only to leave out a `series`, `release` or `tags` pull the lake holds |
| `dd_effective_date` | An observation's own `date`, with no lag; in `series`, `release` and `tags`, whose rows state no period, the UTC date of `dd_as_at_date` ([lineage](../../dev/ARCHITECTURE.md#effective-date)). Carried unchanged into `duckdata.data.fred.series.observations`, whose `dd_as_at_date` is the vintage instead ([clean tables](../../knowledge-base/fred/series/clean_tables.md#lineage-dated-by-the-data-not-the-api)) |
| History kept in the lake | `observations` keeps every row any pull has seen. `series`, `release` and `tags` keep every pull that landed (each a series' rows of one `dd_sourced_at`); the current one is the last `dd_sourced_at` holding the series' latest `dd_as_at_date` |

[v1]: https://fred.stlouisfed.org/docs/api/fred/
[rt]: https://fred.stlouisfed.org/docs/api/fred/realtime_period.html
