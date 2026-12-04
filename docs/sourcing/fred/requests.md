# FRED API: requests and catalog discovery

How the FRED API (`api.stlouisfed.org`) behaves under load and the cheapest route to its whole catalog. Every measured row is from 2026-12-04 (UTC times, one key, one IP, 6,792 probe requests); counts of series, categories and releases are from the full crawl of 2026-12-04 01:25-03:21 behind [catalog.md](catalog.md). Probe scripts were scratch and are not committed. Docs: [v1 index][v1], [errors][err], [v2][v2].

## Access

| Fact | Detail |
|---|---|
| Base URL | `https://api.stlouisfed.org/fred/<endpoint>`, GET only (POST/PUT -> 400 "Only GET is supported"). `file_type=json`; omitted, the body is XML |
| Key | 32 lowercase alphanumerics, sent as `api_key` ([key page][key]: "All web service requests require an API key"; "a distinct API key for each application"). Missing, malformed and unregistered keys are each a 400, checked before the rate limit (3 of 3 each while exhausted) |
| Terms | [API terms][legal] prohibit "storing, caching, or archiving any portion of the FRED® Services or FRED® Content ... or incorporating any FRED® Content in any database" (l) and "wholesale downloading ... in violation of the FRED® Services Terms of Use" (m). Whether a lake copy of the catalog is permitted is **not settled here**; ask via the [contact form](https://fred.stlouisfed.org/contactus/) |
| Transport | Akamai edge -> AWS ELB -> Apache. HTTP/2 by ALPN, HTTP/3 by `Alt-Svc` (niquests used h3 for 636 of 637 requests). gzip only: a 1000-series page is 2,445,401 bytes decoded, 37,698 on the wire |

## Rate limit and pacing

| Fact | Evidence |
|---|---|
| 120 requests per minute | [Docs][err]: "Up to 120 requests per minute are allowed before being served a 429 error code. Not complying with the throttling can result in a temporary block." |
| Fixed UTC calendar-minute window, not sliding, not a token bucket | 100 sent 10:09:48-52 and 120 sent 10:10:00.7-06.7 gave 220 x 200 in 18.7 s, then 429. Repeated across 08:07:00 (221 x 200 in 23.8 s) |
| Resets at the server's :00; the server counts a request 0.1-0.2 s after it is sent | Train at 100 ms spacing: sends 10:10:59.000-59.800 -> 429, 59.900 onwards -> 200 |
| One budget for all endpoints | Six endpoints in rotation at 3/s capped at 120 in total, 3 minutes of 3; while exhausted, seven different endpoints each returned 429 |
| Every request counts, whatever the result | One identical (cached) URL capped at 120; 30 x 400 then 90 x 200, then 429. One generic 500 apparently did not count (n=1). Keyless requests and HEAD: unverified |
| Per key or per IP | Unverified; the docs do not say |
| The 429 | `{"error_code":429,"error_message":"Too Many Requests.  Exceeded Rate Limit"}`, 76 bytes, `Server: Apache`. No `Retry-After`, no rate-limit header on any response (18 of 18). Clears at the next :00; more 429s do not extend it (40 in minute 08:09, 200 at 08:10:00) |
| Fastest safe schedule | 118 starts per minute, spent as a burst: 5 consecutive minutes x 118 on 8 workers, 4 of them fired at :00.000, zero 429. Same at 118 starts per rolling 60 s (354 x 200), which needs no clock sync. Flat 2/s: 360 x 200 in 3 min; flat 2.5/s and 3/s: 429 at request 121 every minute |
| Edge block | 120 requests in 83 ms on 120 warm connections: 96 x 200, 24 x 403, then every request (keyless too) `403 Access Denied` HTML from `Server: AkamaiGHost` for 9.5-12 min. 120 cold connections opened at once (113 ms) and 10 connections at 30-35 requests/s (3 runs) were fine; the threshold is unverified |

## Parallelism

| Fact | Evidence |
|---|---|
| One sequential worker cannot reach the cap | Deep `release/series` pages: 46 per minute (p50 1,214 ms). The sequential crawl, self-paced at 0.51 s, averaged 103.6 per minute, 68 in its release phase |
| Latency grows with `offset` | Uncached `release/series` pages, p50: 384 ms at offset 0, 918 ms below 20k, 1,499 ms at 20-50k, 2,036 ms above 50k (max 5,590 ms). A cached repeat is about 260 ms |
| 8 workers spend the budget with slack; 4 just fit | 118 mixed plan requests done 8.0-20.8 s into the minute; 118 deep pages in 28.7-32.6 s (max 8,276 ms). 4 workers: 118 deep pages in 40.4 s; fewer untested |
| Parallelism reaches the cap, never passes it | Deep pages slow down 8-way (p50 1,547-2,822 ms against 1,214 ms sequential); throughput is 120 per minute either way |
| Pages of one listing are independent | 396 pages of 7 listings (391,410 rows) fetched shuffled and concurrently: `count` constant, rows sum to it, ids equal to the crawl's slice on all 90 pages compared |
| HTTP/2 multiplexing works, no faster | 8 streams on one connection: 64 x 200; a batch of 8 deep pages took 856-11,050 ms |
| What we do | 8 workers behind one limiter of 118 request starts per rolling 60 s |

## Status codes

Error bodies are `{"error_code": N, "error_message": "..."}` as `application/json` on 400, 404, 429 and 500 when `file_type=json` (the [docs][err] example shows `text/xml`).

| Status / condition | Meaning | Retry? |
|---|---|---|
| 200, `count: 0` | No series, or an id that does not exist, on `category/series`, `release/series` and `source/releases`. An offset past the end is a 200 with the true `count` and an empty list | - |
| 200, slow | Normal for 1-2 min after each hour: p50 2,103 ms against 280 ms at 10:00:00, 240 of 240 x 200; the crawl logs show the same stall at all 4 hour boundaries they crossed. Slowest 200 on a plan endpoint: 8.3 s (`tags`: 31.5 s) | - |
| 400 | A real client error, deterministic (3 of 3 per case): key problems; unknown id on `category`, `category/children`, `release`, `series`; `limit` outside 1-1000; `offset=-1`; a future `realtime_start`. There is no 401 or 404 for these | Never |
| 404 | Unknown path under `/fred` | Never |
| 429 | Minute budget spent. The only transient 4xx | After the next :00 |
| 500, message exactly "Internal Server Error" | Transient: `category/children?category_id=27314` gave 500 at 10:10:01 and 200 at 10:11:39; one on `release/tables` cleared in 4 s. 2 seen on `/fred` in 6,792 | Yes |
| 500 with a specific message | Deterministic: `series/updates` with an old `start_time`, 5 of 5 | Never |
| 502 HTML, `Server: awselb/2.0` | 1 in 3,184 (`category/children`); the same URL gave 200 5.6 min later | Yes |
| 504 HTML, `awselb/2.0`, after 60.17 s | Only on full-text `series/search` (3 of 3), never on a plan endpoint. A client timeout must exceed 60 s to see it | Once |
| 403 HTML, `AkamaiGHost` | Edge block (above) | No: stop the crawl |
| 423 | [Documented][err] without explanation; never observed | Unverified |
| Timeout, reset, invalid-JSON 200 | None in 6,792 requests, bar resets on 6 deliberately oversized (33k+) URLs | Yes |

## Discovery routes

No endpoint lists all series or all categories. "Requests" is the cost of a full pull. Each v1 endpoint is documented at `https://fred.stlouisfed.org/docs/api/fred/<endpoint, / as _>.html` (e.g. [`release/series`](https://fred.stlouisfed.org/docs/api/fred/release_series.html)).

| Endpoint | Uniquely gives | Requests | Status and why |
|---|---|---:|---|
| `releases` | The 337 releases | 1 | Used |
| `sources` | The 127 sources | 1 | Used |
| `source/releases` | 383 (release, source) pairs | 127 | Used: reproduces `release/sources` x 337 exactly |
| `release/series` | All 853,468 series, 16 fields each; every series is on exactly one release | 1,131 | Used: the cheapest full series listing |
| `category/children` | The tree: `id`, `name`, `parent_id`, `notes` | 5,202 | Used: one per node; no response says a node is a leaf or empty (4,816 return no children) |
| `category/series` | 1,052,631 (category, series) pairs | 5,602 | Used: the only bulk route to membership. Re-ships full series items; `fields=id` is ignored |
| `series/search` `search_type=series_id&search_text=*` | The global `count` (853,468) | 1 | Dead end: offset 4001 -> 400 "Exceeded 5000 maximum searchable results". Full-text `*` counts 0 |
| `category/series` on root or a parent | - | - | Dead end: `count: 0`, no subtree aggregation; a list of ids -> 400 |
| `categories`, `series/all`, `category/descendants`, `source/series` | - | - | Dead end: 404 |
| Bulk files | - | - | Dead end: the old `downloaddata` zips 404; the website sitemap has bare ids only (`series-1..19.xml` with `lastmod`, `categories.xml` without parents) |
| `tags/series` per tag | (series, tag) pairs | ~15,700 | Skipped: costs more than the whole plan, no universal tag (`nsa` 759,142, `usa` 679,278), and counts drift (`nsa` 757,578 -> 759,142 in 23 min). `series/tags` is the per-series alternative: 853,468 requests at p50 4.3 s |
| `tags` | Tag vocabulary | 7 | Skipped: `count` 6,036 but four full pulls returned 5,987-5,990 rows, 5,100-5,983 distinct |
| `release/tables` | Table trees for 140 of 337 releases | > 5,000, unverified | Skipped: a root call returns top-level elements with `children: []`, not the tree |
| `series/updates` | Series changed in the last two weeks (108,890) | 109 | Skipped: incremental only |
| `series`, `series/categories`, `series/release` | Nothing: 30 of 30 sampled series added no field or value | 853,468 each | Skipped: 5 days each at 120 per minute |
| [v2 `release/observations`][v2] | `copyright_id` (equal to the series' `cc` tag, 565 of 565 on release 51) | ~588, ~6 GB (estimate) | Skipped: `limit` counts observations, so metadata cannot be had without them |
| `category`, `category/related`, `releases/dates` | Root's name; cross-links (14 of 150 sampled); release calendar | 1; 5,202; 117 | Not done |

## Request plan

| # | Sweep | Requests |
|---|---|---:|
| 1 | `releases?limit=1000` | 1 |
| 2 | `sources?limit=1000` | 1 |
| 3 | `source/releases?source_id=S&limit=1000` per source | 127 |
| 4 | `release/series?release_id=R&limit=1000&offset=k` | 1,131 |
| 5 | `category/children?category_id=C`, breadth-first from 0 | 5,202 |
| 6 | `category/series?category_id=C&limit=1000&offset=k`, every node but root (5,320 data pages + 282 empty) | 5,602 |
| | **Total** | **12,064** |

- Wall time: 102.2 min at 118 per minute (100.5 at the full 120). The request count is the floor for these endpoints. The sequential crawl took 115.2 min for 11,938.
- Sweeps 1-4 (1,260 requests, 10.7 min) already give every series with its release and sources; sweeps 5-6 (10,804 requests, 91.6 min) add only the tree and category membership.
- Paging: `limit=1000` is the maximum (1001 -> 400). Page 0 gives `count`, which is the true total (210 of 210 listings equal their rows); fetch the other offsets in parallel and stop at `offset + 1000 >= count`. Stopping on a short page costs an extra request wherever a count is a multiple of 1000 (release 463 has exactly 26,000). Default order is `series_id` ascending: 0 order violations and 0 duplicates in 1,906,099 crawled rows.
- Both category calls are needed on every node: 177 categories have children and series, and 152,633 series are filed only under non-leaf categories.

## Consistency over a long crawl

| Fact | Evidence |
|---|---|
| Send no `realtime_*` parameters | The default is today ([docs][rt]). The full range (`1776-07-04` to `9999-12-31`) returns history rows: `releases` 404 rows for 341 ids, `series/search *` 1,870,998. A future `realtime_start` -> 400 (3 of 3) |
| `realtime_start`/`realtime_end` in a response are cache artefacts, not a snapshot date | Fetched on 2026-12-04: `releases` and 8 of 127 `source/releases` echoed `2026-12-03`; all 292 series pages echoed `2026-12-04` |
| Small lists are served from a cache for hours; series pages are not | Oldest `Last-Modified`: `releases` 17.4 h, `source/releases` 14.9 h, `category/children` 11.1 h (70 of 95 cached). 249 of 292 series pages were generated on request. An unknown extra parameter forces a fresh response (n=2). Whether a cached list can hold stale content is unverified |
| A crawl is not an atomic snapshot of series metadata | 24 series (`DTP*`, release 72) differ in `observation_end` and `last_updated` between the category pass (01:29) and the release pass (03:06); FRED updated them at 02:02. About 7,800 series update per day |
| The tree and memberships were stable | Two crawls 2 h apart agree on every category's child and series counts; the global count stayed 853,468 from 03:21 to 10:04 |
| An unknown id looks empty or fails | `count: 0` with a 200 on the series listings, 400 on `category/children` (status table); ids actually deleted mid-crawl are unverified |

[v1]: https://fred.stlouisfed.org/docs/api/fred/
[v2]: https://fred.stlouisfed.org/docs/api/fred/v2/index.html
[err]: https://fred.stlouisfed.org/docs/api/fred/errors.html
[key]: https://fred.stlouisfed.org/docs/api/api_key.html
[legal]: https://fred.stlouisfed.org/legal/#api
[rt]: https://fred.stlouisfed.org/docs/api/fred/realtime_period.html
