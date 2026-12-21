# Extraction patterns: source -> cache -> `duckdata.raw`

The patterns `packages/dd_scrape` uses to find, download, read and land a source file, and the ones that were tried
or weighed and left out. One row per pattern: **Used** is in the code today, **Rejected** was investigated and
dropped, **Not done** is known and deliberately left. What a particular source needs (URLs, formats, quirks) is in
its [sourcing file](../sourcing/); the lake side of a sink is in [lake-patterns.md](lake-patterns.md).

## Deciding what to fetch

| Pattern | Status | Why, and what was observed |
|---|---|---|
| One HEAD per file; fetch unless its `Last-Modified` equals the `dd_as_at_date` the lake holds | Used | Equality, not "newer", so a rolled-back upload is sunk again. The lake is the only baseline ([ARCHITECTURE.md](ARCHITECTURE.md#change-detection)) |
| Where a presigned URL signs the method, the HEAD replaced by a ranged GET of the zip's last 128 KiB | Used | SigV4 signs the method, so a HEAD on a presigned GET URL is a 403. The tail costs one request like a HEAD, answers `Last-Modified` and total size, and holds the central directory the download needs anyway (Fannie Mae SFLP) |
| Conditional GET (`If-Modified-Since`) | Rejected | `download.bls.gov` answers 304 to any date at or after the file's `Last-Modified`: a 304 means "not newer", so a rollback keeps the lake's newer rows. A HEAD costs the same one request |
| `ETag` / `If-None-Match` | Rejected | Useless on `download.bls.gov`; `files.ffiec.cfpb.gov` ignores it and returns the whole body |
| Re-sinking an earlier run's cached copy (`--from-existing`) | Rejected | A sink is one transaction, so after a dead run each table holds its old upload or its new one and a plain rerun fetches exactly what the lake lacks. The cache is lineage only: nothing reads it back |
| A second, finer change test for files a source restamps without changing (zip member dates over `Range`) | Rejected | One rule for every source, and it cannot miss a correction. The cost is a yearly re-download of files that did not change |
| Discovery from the source's own listing or index page; where there is none, fixed URL patterns probed by HEAD until a period has no file | Used | No hand-kept list of files or years. A page regex names only the files we know how to read |
| `allow_redirects=False`, any status but 200 an error, where a missing file redirects | Used | A missing file can be a 301 to an HTML page that answers 200 with a `Last-Modified` of its own |
| A hand-kept or scraped release calendar | Rejected | In no file we fetch, undocumented for old years; `dd_effective_date` is a nominal rule instead ([ARCHITECTURE.md](ARCHITECTURE.md#effective-date)) |
| A dataset whose host, format or size differs is opt-in, not in the default fetch | Used | The default stays small and uniform |

## Downloading

| Pattern | Status | Why, and what was observed |
|---|---|---|
| One keep-alive session per host: a contact in the User-Agent (`DD_SCRAPE_CONTACT`), 1 s before every request, urllib3 `Retry` on 408/429/5xx with back-off | Used | Akamai answers generic agents with 403. A final 403 or 429 is not retried: stop and report |
| tenacity around the whole request for a body that breaks mid-download | Used | Up to 4 attempts with jittered back-off |
| A short-lived bearer token renewed 300 s before it expires; a fresh presigned link for every attempt, retries included | Used | No request carries a token about to lapse, and an expired link can never be retried. The API session has no urllib3 retries, whose first retry is immediate and would skip the API spacing |
| At most one API request started per 36 s, retries included, where the only published limit is per hour | Used | 100 an hour, the documented download cap (Fannie Mae SFLP, "100 files per hour"); a file takes longer than that to download and sink, so the spacing rarely waits |
| `Range` resume | Rejected | `download.bls.gov` ignores `Range`; elsewhere a file is about a minute and resume needs `If-Range` logic. Where files are larger (Fannie Mae SFLP, 2.5 GB zipped at most) a broken body is still re-fetched whole, with a fresh link, up to 4 attempts |
| `Accept-Encoding: identity`, and the bytes received must equal `Content-Length` | Used | A truncated body is otherwise found only later, as an obscure `BadZipFile` |
| Bodies handled as chunk iterators end to end, never as one `bytes` | Used | A per-line rewrite of one whole chunk allocated about 4.4x its input; streamed it stays at a few MiB. It is also the None-free way to read a niquests body |
| A zip read into memory, its one member streamed out CRC-checked | Used | `zipfile` must seek. Fine up to a few hundred MB, below the sink's own peak |
| A large zip spooled to an anonymous temporary file in the run directory | Used | 1.5 GB of transient disk, no RAM, and `zipfile` reads the central directory (ZIP64, data descriptors) |
| The central directory read from a ranged GET of the zip's tail (`zipfile` over an offset view), the member copied from one ranged GET into the gzip rewrap, nothing spooled | Used | Half the transient disk of the spool and one write of every byte instead of two; checked on plain, ZIP64 and data-descriptor zips. Needs a host that honours `Range` (206 and `Content-Range` are checked; a 200 is refused unread) |
| Inflating a zip on the wire | Rejected | It works (`zlib.decompressobj(-15)` after the local header), but the CRC and sizes must then be found by hand, and choosing the member needs the central directory anyway |
| Rewrapping a deflated zip member as gzip without inflating it | Used | A gzip file is a header, a raw deflate stream, a CRC-32 and a size, all of which the zip already holds: 0.3 s per uncompressed GB against about 14 s to inflate and re-gzip |
| Inflating to disk uncompressed | Rejected | 4 to 10 GB per file |
| Exactly one data member per zip, never a derived member name | Used | Member names drift between years; 0 or 2+ candidates is an error naming them |
| Every download kept gzipped under `.cache/raw/<source>/<dataset>/<run>/<file>_<as-at>.gz`, the gzip header stamped with `Last-Modified` | Used | The path states two lineage values, and the same body always gives the same bytes. Level 1; level 0 for a body already compressed (level 1 took 2.3 s of 11 s to save 3% of an `.xlsx`) |
| A failed file is logged and skipped, the command exits 1, and a rerun is the retry | Used | Files already sunk answer `unchanged` after one HEAD |
| The first failure stops the run, nothing skipped, for a source whose limits are unknown | Used | A 4xx (429, 403, 401, an edge's 400) is never retried and no further request is sent; a rerun resumes at once, as landed files answer `unchanged` (Fannie Mae SFLP, as FRED's crawls) |

## Crawling an API

For a source that is paged JSON responses behind a rate limit (`dd_scrape.fred`: the catalog crawl, and the series
scraper where a row says `fred.series`); the measurements are in [requests.md](../sourcing/fred/requests.md) and
[series.md](../sourcing/fred/series.md) unless a row says otherwise.

| Pattern | Status | Why, and what was observed |
|---|---|---|
| A thread pool behind one limiter of request starts per rolling window (a lock held across the wait, a deque of start times), retries counted | Used | The limit is on starts and one worker cannot reach it: 46 deep pages a minute sequentially against 120 allowed. 8 workers at 118 starts per rolling 60 s gave 354 x 200 and need no clock sync. Holding the lock while waiting serialises the starts: with 18 retries injected, the tightest 5 consecutive starts spanned 0.200 s of a 0.2 s window |
| A response returns the requests it leads to and only the main thread schedules: they go to the front of the queue in the order given, the next page of its listing first | Used | Depth-first with no shared queue logic: a listing is paged within seconds of the `count` its first page gave, and a series' observations are asked seconds after the vintage dates that cut them. The plan's listings were stable over 2 h, but a `tags/series` count moved by 1,564 in 23 min |
| Further pages to the front of the queue and discoveries to the back (breadth-first) | Rejected | The same requests in another order, for a `Protocol` over the request's `offset` to tell a page from a discovery. The order changes nothing that is held or landed |
| asyncio with a semaphore of workers | Rejected | The most readable crawl, but a listing's further pages join the back of the semaphore's FIFO: with one slot, a second page went out 5 requests after its first, so at full size a `count` is minutes old before its pages arrive |
| `concurrent.futures.wait` with no timeout in the scheduling loop | Rejected | With polars imported, Ctrl-C did not reach the main thread until a worker returned: 56 s, and 3 more requests started. With `timeout=1` the process exits 0.12 s after SIGINT offline and 0.58 s live, in-flight responses kept |
| A 429 is pacing: it spends no retry and waits until 1 s into the next UTC minute | Used | The budget is a fixed UTC minute that FRED counts 0.1-0.2 s after a request is sent, so waiting to exactly :00 on a clock slightly ahead re-sends into the spent minute. Counted as an attempt, six 429s on one request (another client on the key for five minutes) would fail a 100-minute run. Live: a process resumed in the minute its killed predecessor had half spent took it past 120; 8 workers each got one 429, waited 52 s and went on |
| Transient failures (timeout, reset, 502, the generic 500, a 200 that is not the page expected) retried 5 times with doubling back-off; any other status final; the first final failure stops the crawl before another request starts | Used | A partial catalog is indistinguishable from a small one, and the edge's 403 must not be answered with more requests. One code path for a 400, spent retries and the 403; the rerun fetches only what is missing |
| The generic 500 recognised by its message in the body bytes (`"Internal Server Error"`, closing quote included) | Used | A 500 with a longer message is deterministic. Matching the whole formatted failure text for equality made a trailing newline fatal |
| The key redacted from the whole failure text, before it is logged, raised or cut | Used | Cutting a body to 300 bytes first left half a key where it straddled the cut. `niquests` errors and Akamai pages can quote the URL |
| One file per response, written aside, fsynced and renamed; a file that exists is never fetched again (`--resume`) | Used | A 100-minute crawl must survive a crash, Ctrl-C or power loss, so this is the one cache that is read back: a sink cannot be the unit of retry when 12,064 requests feed one transaction. No index to keep in step with the files: a resumed crawl re-reads held responses for what they lead to (4.1 s for 7,533 files, 2.48 GB of JSON, on 8 threads). Live: killed with SIGKILL at 70 held and SIGINT at 150, 198 responses were each answered once |
| `--resume` takes the latest directory that holds the crawl's layout (`*/releases`), not the latest name | Used | The path outlives a crawler: the parquet directory of the one before sorted last, and a resume crawled the whole plan into it and landed every row with a `dd_sourced_at` earlier than any request, exit 0 (offline: 65 of 65 requests sent). A stray file there was a `strptime` traceback |
| An append-only log of responses | Rejected | A torn last line needs repair on resume, and gzip does not append cleanly |
| Resume state in memory or in an index beside the files (the `count` each listing promised) | Rejected | It dies with the process; the count is in the held page itself |
| The response body kept as sent, behind two keys spliced on in bytes: the id asked for and the response's `Last-Modified` | Used | The cached file is exactly what the sink reads (as QCEW's `filename`): one `pl.scan_ndjson` over a directory, then `explode` and `unnest`, and Python never parses the JSON. Live: 0 of 198 bodies held a newline, and every landed field equalled the body received (42,960 items) |
| `json.loads` then `json.dumps` with the two keys added | Rejected | The held file is no longer FRED's bytes, and the parsed value is `Any` |
| The id and paging state read back from the file name (`include_file_paths` and a regex) | Rejected | Works, but `Last-Modified` then needs a third place, and the sink gains a parse per column |
| A response validated on arrival by reading it with the schema the sink uses (`pl.read_ndjson`, one row, the list not null, `count` stated exactly where the endpoint pages) | Used | HTML, a cut body, an error document with a 200 and a string where an integer belongs are retried and then fail at that request, not as a constraint error after the crawl. Without the `count` rule a first page that states none asked for no further page and passed the landing check: 96 rows landed of 100, exit 0 (offline). Live: 48 of 48 responses over the six endpoints passed, `category/children` being the one that states no `count`. polars reads a number into a string column without complaint, and does not read a key the schema lacks: a field the source adds stays in the held file and reaches no table until it is declared |
| Every table of the crawl replaced in one transaction, each listing's pages checked against the `count` they state, the lake's row count against the items held | Used | The tables describe one crawl. The check names the ids that miss their count and the files to delete before `--resume`; a per-table sum hides which listing drifted, and a drifted run could not be finished without guessing. It collects each page's id, `count` and list length before windowing over the id: `.over` does not stream, and with it in the scan the 1.06M-row table peaked at 1.93 GB against 0.50 GB. A synthetic catalog of the real size (7,533 files, 2.48 GB of JSON, 1.92M rows) lands in 10 s at 4.1 GB peak RSS |
| `dd_as_at_date` from each response's `Last-Modified` | Used | It is the source's own stamp and a true upper bound: on 2,747 of 2,747 recorded 200s and 198 of 198 live. A cached list reads hours old (`sources` 13.4 h) and a series page seconds old, so it can exceed `dd_sourced_at` |
| `dd_as_at_date` as the run's start | Rejected | Not from the source and not an upper bound: 24 series changed between two passes of one crawl |
| The limiter, the retries, the held files, the schedule and the `fetch` command (run, crawl, landing, report) in one module (`dd_scrape.fred._api`), each dataset supplying its roots, one function from a request to the requests its response leads to, and its landing | Used | The catalog crawl and the series scraper spend one key's budget by the same rules; a second copy would let them drift |
| A 400 that is an answer held as a response, recognised by its message | Used (`fred.series`) | "does not exist in ALFRED" on `series/vintagedates` says the series has no vintages. Held, a resumed run does not ask twice; it reads as nulls but for `id`, so the list being null is the test |
| A realtime range cut on the series' vintage dates, 1,999 per request, each range ending the day before the next starts, the rows de-clipped per date in `realtime_start` order by keeping a row whose value differs from the one before | Used (`fred.series`) | FRED allows 2,000 vintage dates a request and counts one more for a bound that is not a vintage. A request over part of the range clips every row to it: 74,604 rows for DFF's 28,118. The ordered drop needs no date arithmetic and tolerates overlapping ranges; it reproduced the unwindowed rows on FEDFUNDS (923) |
| Ranges that share their cut date, so that no end is computed | Rejected (`fred.series`) | The same rows, but not the same `dd_as_at_date`: the `Last-Modified` of a range that ends in the past depends on its end (EFFR to 2024-02-15: `2024-02-15 14:01:02`; to 2024-02-16: `2024-02-16 14:01:02`), and a row that starts on the cut day arrives in two responses with different stamps. Live, landed into an empty lake: 6,168 of 165,968 rows carried another stamp |
| Merging clipped rows where `realtime_end` + 1 day = the next `realtime_start` | Rejected | Needs `realtime_end`, which is not landed, and breaks on a range cut twice |
| Each page of a listing leads to the next (`offset + limit < count`) | Used (`fred.series`) | No series listing of 23 probed needed a second page, so nothing is lost to paging in turn, and the windows are cut only once the last page of vintage dates is held, with no check that every page arrived |
| A range that outgrew one request since it was cut asks for its own vintage dates and is cut again | Not done (`fred.series`) | It needs a run resumed at least two vintage dates after its list was held, for a series whose last range sat that close to 2,000: 0 of 57 observation responses held over four live runs. FRED's 400 ends such a run with nothing landed, and a new run cuts on today's list. It cost a second 400 held as an answer, ranged `series/vintagedates` requests and a branch in the cut |
| Insert-only landing: a fetched row is written unless the row most recently sourced for its key has the same value, the anti-join done in polars against `arg_max(value, dd_sourced_at)` read from the lake | Used (`fred.series.observations`) | FRED stops serving old observations of licence-windowed series, so a pull must never delete. An anti-join on key and value would lose the third row of a value that goes A, B, A. Live: a second pull of 3 series wrote 0 of 22,869 rows |
| The same anti-join as a correlated subquery in the `insert` (`where value is distinct from (... arg_max(value, dd_sourced_at) ...)`) | Rejected (`fred.series.observations`) | Nothing comes back from the lake, but ruff flags the statement (S608), and the rows written can then only be counted by the lake, which the replace of the other three tables cannot give: its `merge` reports rows deleted plus inserted (3 for 2 and 1) |
| Replacing a series' rows with one `merge into ... on false when not matched by source and <the series> then delete when not matched then insert by name` | Used (`fred.series`: `series`, `release`, `tags`) | One statement, where `delete` then `insert` is two |
| Asking a series' whole realtime range first and its vintage dates only once FRED refuses it | Not done (`fred.series`) | It would save one request of five for a series under 2,000 vintage dates and cost one more for a series over (12 and 4 of the 18 test series of `dd_scrape.fred.included`): a refused request counts against the budget like any other. The vintage list first is one path for every series, and its 400 is the test for a series ALFRED does not hold |
| Skipping a series FRED has not updated (`If-Modified-Since`, or `Last-Modified` against the lake's `dd_as_at_date`) | Not done (`fred.series`) | `Last-Modified` of `series` and `series/observations` equalled the series' `last_updated` on 9 of 11 series compared, and `If-Modified-Since` gave a 304 with no body (one series; whether a 304 counts against the budget is unverified). |
| A polars `DataFrame` registered with DuckDB as such | Rejected | DuckDB reads it through pyarrow, which production does not install: register `frame.lazy().collect_batches(lazy=True)` |

## Crawling a server-rendered site

For a site with no export or API, only HTML pages (`dd_scrape.orcl.rcl`: the Register of Consultant Lobbyists, a
Salesforce Visualforce site); the measurements are in its [sourcing file](../sourcing/orcl/RCL_register_of_consultant_lobbyists.md).

| Pattern | Status | Why, and what was observed |
|---|---|---|
| A paged table walked by replaying its own postback: the page's `ViewState` fields, `AJAXREQUEST=_viewRoot`, the form id and the id of its `Next` link, POSTed in the session that fetched the page | Used | The site's only route to page 2 on. Each answer is that table's panel with a fresh `ViewState` (about 210 KB each way on the search) |
| Each walk checked to chain on the table's counter (`Displaying 51-100 of 6400.`: each page starts where the last ended, the last ends at the total) | Used | A regex that matched the `Previous` link replayed page 1 with a 200 and no error (live, the second postback) |
| Ids taken from the site's own listing, never counted out | Used | An unknown Salesforce id answers 200 with the login page; a listed one can redirect to it, and is held as such (`withheld/`) |
| One file per page, held under its id; the pages of a profile's cut tables held before the profile itself, so a profile held is complete; a file that exists is never fetched again (`--resume`) | Used | A crawl of hours must survive a crash, as FRED's does. A listing (the search) is walked whole before any page is held |
| One request at a time, 1 s before each | Used | No stated limit. About 1.5 s a request in all; no limit or challenge met |
| A lobbyist's earlier quarters through its profile, one postback each, on top of one GET per client profile | Used | Each client profile holds every quarter in one GET, but only for clients the search links: 116 of the 1,341 names on the lobbyists' July-September 2026 lists had no client profile of that name |

## Reading

| Pattern | Status | Why, and what was observed |
|---|---|---|
| `pl.scan_csv` with every column text, then strict casts in polars | Used | A bad token fails the file. Raw stays close to source: text except the columns that are plainly typed |
| DuckDB `read_csv` for the parse and the casts | Rejected | Lighter but 2x slower, and lenient: its CAST takes `'1.5'` as 2, `'1e2'`, `'0x10'`, `'1_000'` and `' 1'`; it reads `yes`/`1` as true; `strict_mode=True` returned 0 rows with no error |
| Null tokens only in the columns declared to have them; sentinels kept as the source writes them | Used | Nulls stay where they belong. A `-` code or a zero-filled suppressed cell is the source's statement; interpreting it is the clean layer's job |
| `replace_strict` for a closed set of codes (`T`/`F`, period codes) | Used | An unknown code raises. In a streamed sink it is a whole-column node that buffers every other column (2 GB per million wide rows): use element-wise casts there |
| An independent row count compared with what the lake wrote | Used | `lf.select(pl.len())` counts lines without parsing (0.04 s for 6M rows). Where short rows are possible, a pass over the physical lines that checks each field count, because polars pads a short row with `""` |
| Workbooks through `fastexcel` (calamine), every cell text | Used | One code path with or without pyarrow; about 7.5 s and 1.1 GB per 400k-row workbook |
| `polars.read_excel` | Rejected | It takes an eager pyarrow path when pyarrow is importable, and drops wholly empty rows |
| DuckDB `read_xlsx(all_varchar = true)` | Rejected | 0.2 to 0.3 GB, but it returns numbers as stored in the sheet XML (`6.4000000000000001E-2`) and needs the workbook as a real file. The fallback if memory ever matters |
| A column added to the file on the way to disk (QCEW's `filename`), so the cached file is exactly what the sink reads | Used | The partition key is in the bytes, not only in the code |

## Landing in `duckdata.raw`

| Pattern | Status | Why, and what was observed |
|---|---|---|
| One table per source file, replaced whole by `create or replace table ... as` | Used | For a source whose file is its own superset. The table holds one upload, so one `dd_as_at_date` |
| One table per kind of file, partitioned by a `filename` column and declared in a migration; a sink replaces its partition | Used | For a source that publishes one file per period |
| One table per period file | Rejected | Dozens of tables of one shape, with names that start with a digit and need quoting |
| Tables named after the source file without the source's prefix; source file names never translated | Used | The schema carries the prefix. The CLI, the cache and `filename` spell a file as its source does |
| Replacing part of a partition (`--quarter`) | Used | The sink also inserts every quarter the partition lacks, so a partition is never one upload short |
| A source that does not fit the shared engine gets its own module, sharing only the run model, the lineage stamp and the sink shape | Used | Bending the `time.series` descriptor to another host, container, separator and URL rule touched every field. HMDA duplicates a few dozen lines of session and retry on purpose |
| pyarrow | Not done | Arrow data crosses as the Arrow C stream, which polars and DuckDB both speak; tests block the pyarrow import |
