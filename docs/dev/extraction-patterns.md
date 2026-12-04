# Extraction patterns: source -> cache -> `duckdata.raw`

The patterns `packages/dd_scrape` uses to find, download, read and land a source file, and the ones that were tried
or weighed and left out. One row per pattern: **Used** is in the code today, **Rejected** was investigated and
dropped, **Not done** is known and deliberately left. What a particular source needs (URLs, formats, quirks) is in
its [sourcing file](../sourcing/); the lake side of a sink is in [lake-patterns.md](lake-patterns.md).

## Deciding what to fetch

| Pattern | Status | Why, and what was observed |
|---|---|---|
| One HEAD per file; fetch unless its `Last-Modified` equals the `dd_as_at_date` the lake holds | Used | Equality, not "newer", so a rolled-back upload is sunk again. The lake is the only baseline ([ARCHITECTURE.md](ARCHITECTURE.md#change-detection)) |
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
| `Range` resume | Rejected | `download.bls.gov` ignores `Range`; elsewhere a file is about a minute and resume needs `If-Range` logic |
| `Accept-Encoding: identity`, and the bytes received must equal `Content-Length` | Used | A truncated body is otherwise found only later, as an obscure `BadZipFile` |
| Bodies handled as chunk iterators end to end, never as one `bytes` | Used | A per-line rewrite of one whole chunk allocated about 4.4x its input; streamed it stays at a few MiB. It is also the None-free way to read a niquests body |
| A zip read into memory, its one member streamed out CRC-checked | Used | `zipfile` must seek. Fine up to a few hundred MB, below the sink's own peak |
| A large zip spooled to an anonymous temporary file in the run directory | Used | 1.5 GB of transient disk, no RAM, and `zipfile` reads the central directory (ZIP64, data descriptors) |
| Inflating a zip on the wire | Rejected | It works (`zlib.decompressobj(-15)` after the local header), but the CRC and sizes must then be found by hand, and choosing the member needs the central directory anyway |
| Rewrapping a deflated zip member as gzip without inflating it | Used | A gzip file is a header, a raw deflate stream, a CRC-32 and a size, all of which the zip already holds: 0.3 s per uncompressed GB against about 14 s to inflate and re-gzip |
| Inflating to disk uncompressed | Rejected | 4 to 10 GB per file |
| Exactly one data member per zip, never a derived member name | Used | Member names drift between years; 0 or 2+ candidates is an error naming them |
| Every download kept gzipped under `.cache/raw/<source>/<dataset>/<run>/<file>_<as-at>.gz`, the gzip header stamped with `Last-Modified` | Used | The path states two lineage values, and the same body always gives the same bytes. Level 1; level 0 for a body already compressed (level 1 took 2.3 s of 11 s to save 3% of an `.xlsx`) |
| A failed file is logged and skipped, the command exits 1, and a rerun is the retry | Used | Files already sunk answer `unchanged` after one HEAD |
| `flock` per shared host and around the big-memory steps when datasets are fetched in parallel | Used | One process per host keeps the polite delay honest; one writer process per table is a lake rule ([lake-patterns.md](lake-patterns.md#concurrency)) |

## Crawling an API

For a source that is thousands of paged JSON responses behind a rate limit (`dd_scrape.fred.catalog`).

| Pattern | Status | Why, and what was observed |
|---|---|---|
| A thread pool behind one lock-and-deque limiter of request starts per rolling window, retries counted | Used | The limit is on starts and one worker cannot reach it. A response returns the requests it leads to and only the main thread submits, so the crawl is breadth-first with no shared queue logic |
| One file per response, written aside, fsynced and renamed; a file that exists is never fetched again (`--resume`) | Used | A crawl of 100 minutes must survive a crash, Ctrl-C or power loss. No index to keep in step with the files: a resumed crawl re-reads held responses for what they lead to (10 s for 11,840 files, 3 GB of JSON) |
| An append-only log of responses | Rejected | A torn last line needs repair on resume, and gzip does not append cleanly |
| The request's id and the response's `Last-Modified` added to the JSON object on the way to disk | Used | The cached file is exactly what the sink reads (as QCEW's `filename`): one `pl.scan_ndjson` over a directory, then `explode` and `unnest` |
| The first request to fail for good stops the crawl; nothing lands until every response is held | Used | A partial catalog is indistinguishable from a small one. One code path for a 400, spent retries and the edge's 403, and the rerun fetches only what is missing |
| Every table of the crawl replaced in one transaction, each listing's rows checked against the `count` it stated | Used | The tables describe one crawl; 2.5M rows land in 9 s at 2.8 GB peak |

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
