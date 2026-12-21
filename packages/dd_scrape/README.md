# dd-scrape

## Sourcing

What each source publishes, how its files and endpoints are fetched, and what was measured along the way is
documented in [docs/sourcing](../../docs/sourcing/): [BLS](../../docs/sourcing/bls/),
[Fannie Mae](../../docs/sourcing/fanniemae/), [FFIEC](../../docs/sourcing/ffiec/),
[FRED](../../docs/sourcing/fred/) and the [UK Electoral Commission](../../docs/sourcing/ukec/). This README covers only how the package
behaves towards the hosts it fetches from.

## Polite scraping

**BLS and HMDA** (`download.bls.gov`, `www.bls.gov`, `data.bls.gov`, `files.ffiec.cfpb.gov`). Each has one niquests
`SESSION` and one tenacity `RETRY`, in `src/dd_scrape/bls/_common.py` and `src/dd_scrape/ffiec/hmda/_files.py`.

- **One request at a time.** `bls fetch` and `ffiec hmda fetch` work through their files in a plain loop over one
  kept-alive session, with no threads.
- **A pause before every request.** The session's `pre_request` hook sleeps `POLITE_DELAY_S` before each request it
  sends: 1 s for BLS, 0.25 s for HMDA (no rate limit was seen there in about 130 HEADs). The same hook logs each
  request's method and URL to stderr.
- **Identified.** Every request carries `User-Agent: dd-scrape/<version> (<contact>)`. The contact comes from
  `DD_SCRAPE_CONTACT` and defaults to the author, so set it to your own address when you run the scraper. BLS's
  Akamai edge returns a 403 to generic agents.
- **Nothing is downloaded twice.** Before a GET, `fetch` reads the `Last-Modified` of every upload of the file the
  lake holds (`dd_as_at_date`: raw keeps each upload landed, and readers take the current one). If the lake has the
  file, one HEAD asks for the `Last-Modified` served now, and when it is any held upload's, the latest or an older
  one, the file is `unchanged`: no GET, so a rollback to a held upload lands nothing. If the lake doesn't have it,
  there's no HEAD, just the GET. `--force` skips the check and lands a second copy, which readers then take. This is a
  HEAD and a lookup, not an `If-Modified-Since` GET, because `download.bls.gov` answers 304 to any date at or after
  the file's, so a conditional GET would miss a rollback to an upload the lake lacks. The
  check lives in `fetch` in `bls/_ces.py`, `bls/_oews.py`, `bls/_qcew.py` and `ffiec/hmda/_lake.py`.
- **Small listings.** A listing is one GET of an index page (a `time.series` directory, the QCEW download page or
  the OEWS tables page). HMDA has no index, so `discover` sends a HEAD for each year's TS and LAR from 2018 and stops
  at the first year where neither exists (18 HEADs per product today). Within a year the ~200 KB TS goes before the
  ~1 GB LAR, so a broken setup fails before a large download starts.
- **Bounded retries, in two layers.** urllib3's `Retry` handles connection failures and 408/429/500/502/503/504: up to 5
  retries, backoff factor 2 capped at 120 s, honouring `Retry-After`. tenacity's `RETRY` repeats a whole request,
  4 attempts in all with jittered exponential backoff from 5 s to 120 s, but only when the body breaks mid-stream
  or the connection fails. A final 403 or 404, or a 429 that urllib3 gave up on, is never repeated: the file is
  logged and skipped, and the run moves on to the next one.

**FRED** (`api.stlouisfed.org`), in `src/dd_scrape/fred/_api.py`, shared by `fred catalog` and `fred series`. The
numbers below come from [docs/sourcing/fred/requests.md](../../docs/sourcing/fred/requests.md).

- **Keyed.** Requests are identified by `FRED_API_KEY`, sent as `api_key`. The session sets no User-Agent of its
  own. Error messages and logs replace the key with `***`.
- **Under the rate limit.** FRED allows 120 requests per UTC minute and blocks clients that keep exceeding it.
  `crawl` runs `WORKERS` (8) threads behind one limiter in `Api.hold`, which allows at most `PER_WINDOW` (118)
  request starts in any rolling `WINDOW_S` (60 s), retries included.
- **A 429 means wait.** It costs no retry: the worker waits until `SKEW_S` (1 s) into the next UTC minute.
- **Bounded retries.** A timeout, a reset, a 502, the generic 500, and a 200 that doesn't parse as the expected page
  are retried up to `RETRIES` (5) times, with a wait that starts at 2 s and doubles up to 32 s. Anything else (400,
  404, a 500 with its own message, the edge's 403) is final, and the first final failure stops the crawl before
  another request starts.
- **Nothing is requested twice.** Every response is saved as a file in the run directory. `--resume` crawls the same
  directory again and sends only the requests that have no saved response.

**Fannie Mae** (`auth.pingone.com`, `api.fanniemae.com`, and the presigned S3 URLs it answers), in
`src/dd_scrape/fanniemae/sflp/_source.py`. Its limits are unknown, so it is the most cautious of the sources
([docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md](../../docs/sourcing/fanniemae/SFLP_single_family_loan_performance.md)).

- **Keyed, and the key kept to its host.** The `API` session's `Gate` mints a PingOne client-credentials token
  (`FANNIE_MAE_CLIENT_ID`, `FANNIE_MAE_CLIENT_SECRET`) and renews it `RENEW_BEFORE_S` (300 s) before it expires; it
  goes only to `api.fanniemae.com`, in `x-public-access-token`: directly, or through our own `us-proxy` Worker
  ([infra](../../infra/README.md)) when `FANNIE_MAE_PROXY` is set, as that host's edge refuses our network. The
  `BYTES` session that reads S3 carries no credential and is never proxied. No log or message holds the token, the
  proxy's token or a presigned URL's query (written `?<signature>`).
- **Under the only published limit.** At most one API request starts per `API_INTERVAL_S` (36 s), retries included:
  100 an hour, the "100 files per hour" of the data's FAQ. S3 requests wait `BYTES_DELAY_S` (1 s) and go one at a
  time; never a HEAD, which a presigned GET URL refuses.
- **The first failure stops the run.** A 4xx from any host (a 429, 403, 401, or the edge's empty 400) is never
  retried and ends the run before another request, saying not to rerun until the cause is fixed. A broken
  connection or body, a timeout or a 5xx repeats the whole quarter's attempt (a fresh link) up to 4 times with
  jittered back-off.
- **Nothing is downloaded twice.** A ranged GET of the zip's last 128 KiB plays the HEAD's part: when its
  `Last-Modified` equals the `dd_as_at_date` of an upload the partition holds, no body is fetched. A body is one
  ranged GET of exactly the member's bytes.
- **Identified.** `User-Agent: dd-scrape/<version>`, plus `(<DD_SCRAPE_CONTACT>)` only when that is set: the client
  id already identifies us.

**UK Electoral Commission** (`search.electoralcommission.org.uk`), in `src/dd_scrape/ukec/pef/_source.py`. No limit is
published or was met ([docs/sourcing/ukec/PEF_political_finance.md](../../docs/sourcing/ukec/PEF_political_finance.md)).

- **Four requests at a time, no pause.** `fetch` schedules on the main thread and `WORKERS` (4) threads download on
  one kept-alive session: past 4 the origin queues requests (deep pages took 0.37 s each at 4 workers, 0.62 s at 8,
  for 10.4 and 12.1 a second). A full run is 6,764 requests, about 10 min, where one at a time a second apart took
  2 h 46 min (2026-12-21).
- **Pushback slows every worker.** `PACE`, shared by the workers, holds every request start for a retried
  request's back-off and then spaces the starts, from 0.25 s doubling to 8 s with each further pushback and easing
  back to none over the 200s that follow.
- **Bounded retries, all through `PACE`.** `download` sends a request 4 times at most: after a 408/429/5xx, a
  connection failure or a broken or stalled body, 5, 10 and 20 s apart, or after `Retry-After` seconds. The session
  has no retries of its own, so every attempt waits on `PACE`. A 524 (the edge's 125 s cutoff) is not retried:
  asking again costs the origin another 125 s.
- **The first failure stops the run.** Anything but a 200 of the expected `Content-Type` (a 403 challenge, a 524, an
  HTML page) ends it: no further request starts, the ones in flight finish; `--resume` continues the same run
  directory. A held JSON file that cannot be read is deleted
  first, so the resume asks for it again.
- **Nothing is downloaded twice in a run.** With `--resume`, a file already in the run directory is not asked for
  again, and a run the lake already holds is neither fetched nor landed. A register whose `Total` moves mid-crawl is
  crawled again from its first page once its pages in flight are in. A new run asks for everything: the host sends no `Last-Modified`, so nothing
  can be found `unchanged`.
- **Identified.** `User-Agent: dd-scrape/<version>`, plus `(<DD_SCRAPE_CONTACT>)` only when that is set.
