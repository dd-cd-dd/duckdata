# dd-console: the lake console

A SQL console over the published duckdata DuckLake that runs entirely in the browser. DuckDB
(duckdb-wasm, blocking build) runs in a module Web Worker, results are stored in OPFS keyed by a
hash of the lake snapshot and the SQL, and the UI polls OPFS for them. There is no server beyond
static files: the page, the published lake (`catalog.duckdb` + `duckdata/`), jsDelivr for the
wasm and extensions.duckdb.org for the extensions.

In production the page is https://console.mallard.fish/ and the lake is
https://lake.mallard.fish/: two Cloudflare Pages projects, so two origins, and every read of the
lake is a CORS request (see [A lake on another origin](#a-lake-on-another-origin)). In dev and in
the tests the lake is served beside the page.

The UI is deliberately plain: every engine and run state is spelled out in words on the ENGINE and
RUN lines, DuckDB errors are shown verbatim (caret included), and a result always says whether it
was run now (FRESH) or read back from this browser (CACHED, not re-run).

## Running it

From the repo root (the lake path is cwd-relative). Needs node >= 24.11 and pnpm 12.29.0. The
console is an app of the repo's Vite+ workspace: one `pnpm install` at the root installs it, its
format and lint config are the root's (`vite.config.ts`, `eslint.config.js`), and its tsconfigs
(`tsconfig.json`, and `src/worker/tsconfig.json` for the web worker) extend the root
`tsconfig.base.json`.

| Recipe              | What it does                                                                                                                                              |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `just console-lake` | Publishes the local lake into `apps/dd-console/.lake` with `dd-flock build` (catalog copy + hardlinked parquet; `.lake` must be on the lake's filesystem) |
| `just console-dev`  | Installs, publishes the lake, and serves the console and the lake on http://localhost:5173/                                                               |
| `just console-test` | `vp test` (Vite+'s Vitest) unit tests against real duckdb-wasm in Node (part of a bare `just test`); extra args go to vitest                              |
| `just console-e2e`  | Publishes the lake, then runs Playwright in headless Chromium against it; refuses to start while port 5173 is taken (Playwright serves its own Vite)      |
| `just check`        | Read-only: with the Python checks, the `check` script: svelte-check, `tsc` for the worker project, eslint, `vp fmt --check` (oxfmt)                       |
| `just fix`          | The `fix` script (`vp fmt`, eslint fixes) and the Python and SQL fixers, then `just check`                                                                |

Each recipe runs a script of `package.json`; from the root, any of them is
`pnpm exec vp run dd-console#<script>` (`dev`, `build`, `check`, `fix`, `test`, `e2e`). The
`build` script (`vp build`) writes `dist/`, the whole deployment: `index.html`, the hashed
`assets/`, and Cloudflare Pages' own `_headers` and `404.html`, which the build copies from
`pages/` (`vite.config.ts`). It never copies the lake.

Which lake the console reads, first match wins (`chooseLakeUrl` in `src/shared/protocol.ts`):

1. `?lake=<http(s) URL ending in />` in the page's URL: any published lake.
2. `VITE_LAKE_URL` in the environment of the build, when set and not empty.
   `scripts/publish-console.sh` builds with `VITE_LAKE_URL=https://lake.mallard.fish/`.
3. The directory the page is served from. Vite's dev server serves `.lake` as its `publicDir`, so
   `/catalog.duckdb` and `/duckdata/**` sit beside the page: `just console-dev`, the unit tests and
   the e2e suite all run this way, with the variable unset.

The URL in use is always on the ENGINE line.

## Using it

- **Tree.** Schemas, tables (with DuckDB's estimated row count) and columns (with types). Clicking a
  name inserts it at the cursor, fully qualified and quoted only where DuckDB needs it; it never
  runs anything.
- **Editor.** CodeMirror 6 with completion from the catalog and DuckDB's keyword list.
  Ctrl/Cmd+Enter or [Run] runs the whole editor; every statement runs, and only the last one's
  result is shown. The text survives reloads (localStorage).
- **Results.** Every result is stored whole: there is no row or size cap. The RUN line says
  `waiting for the first rows` until DuckDB produces some, then
  `streaming rows to browser storage (DuckDB still running)` with the rows and bytes stored so far
  (DuckDB streams, so most of a scan's time is spent in this phase). The only thing that stops
  storing is a full browser storage, which says how far it got, this site's quota, and either
  how much clearing the cache would free or, with nothing cached, to add a LIMIT or aggregate
  (`Failed: browser storage full after storing 2,263,033 rows · 1.7 GB …`). Chromium's sync
  handle reports a full storage as a short write, not an error; the worker treats it as one. If
  Clear cache or a restart deletes the result on screen, the RUN line says
  `Result discarded: …` and why. The table shows 1,000 rows a page. Above it, so it is on screen
  at any window size, the pager line says which rows are shown, of the stored total
  (`Rows 1,001–2,000 of 6,023,970 · read in 0.02 s`), with [First] [Prev] [Next] [Last] and
  `page N of M`, and says `Reading rows … from browser storage…` while a page loads. The header
  has the FRESH/CACHED badge, the cache key, the run id and the SQL that produced it (for several
  statements, the last one, whose result is shown:
  `SQL (last of 2 statements, whose result is shown): select * from t`), and says when the editor
  no longer matches. Cells keep every space (`'   '` is not `''`, `'a  b'` is not `'a b'`) and
  spell out control characters, marked, as `\n`, `\t`, `\r` or `\x01`, so a value stays on one
  line; a cell's tooltip always holds its whole value, for a value cut off with `…`.
- **Cancel.** [Cancel] stops a running query. If it has not stopped 3 s later, [Force stop]
  terminates the engine and starts a new one (temp tables and settings are lost).
- **Cache bar.** How many reusable results this browser holds, and [Clear cache].

### What is cached

A result is reused only when it is safe to:

- The cache key is a SHA-256 of the format version, the wasm package, DuckDB's version
  and source id, the lake URL, the lake's snapshot id and snapshot time, the catalog file's
  fingerprint (below) and the SQL (trimmed, trailing `;` removed; inner whitespace and case kept).
  A new snapshot or a new engine never reuses an old result. DuckLake numbers snapshots from 0, so
  a lake rebuilt by the same pipeline repeats its snapshot ids with other data; its snapshot time
  (to the microsecond) and its catalog file's fingerprint still differ.
- Only SELECTs are cached, judged by `json_serialize_sql`, and only those whose result cannot
  change between runs:
  - no function whose `duckdb_functions().stability` is not CONSISTENT (`now()`, `random()`), no
    SQL-standard clock value (`current_date`, `current_timestamp`, `current_time`, `localtime`,
    `localtimestamp`, which the parser sees as column names), and none of the clock functions
    that DuckDB mislabels or lists only once ICU loads (`current_localtimestamp()`, `today()`, …);
  - no `USING SAMPLE` / `TABLESAMPLE` without a `REPEATABLE` seed: it draws new rows every run
    (`not cached (can change between runs: sample (no seed))`); with a seed it is cached;
  - no table function in a FROM clause but `range`, `generate_series`, `unnest` and `repeat`
    (`read_csv` and friends read data outside the lake snapshot). Only FROM-clause calls count as
    table functions, so the string function `repeat('ab', 2)` is fine.

  `select random()` runs every time and says `not cached (can change between runs: random)`;
  `select * from read_csv(…)` says `not cached (reads outside the lake: read_csv)`.

- Text with no statement in it (empty, or only comments) is not run, and says
  `Nothing to run (editor is empty or only comments)`.
- `EXPLAIN` and `EXPLAIN ANALYZE` of a SELECT are never cached (`not cached (EXPLAIN output)`)
  and leave the cache on.
- The first statement that is not a SELECT (`create temp table`, `set`, …) turns the cache off for
  that engine, because it may change what later SQL means. The ENGINE line says so and quotes that
  statement's first line of code (`cache off: "set threads = 1" may have changed session state`);
  [Restart engine] turns it back on. Text that DuckDB's parser rejects as a whole (`selec 1`) runs nothing,
  so it does not count; a statement that fails part-way still does, because the statements before
  it already ran.
- [Run fresh] on a CACHED result runs that result's SQL again regardless, even if the editor has
  changed since. The new result replaces the cached copy: only the newest copy of a result is
  ever reused, so older ones are deleted rather than kept and counted.

## Architecture

```
 main thread (App.svelte)                          module worker (src/worker/engine.ts)
 ┌──────────────────────────────┐  ToWorker         ┌──────────────────────────────────────┐
 │ EngineView / RunView         │ ───────────────▶  │ duckdb-wasm blocking build           │
 │ status.ts: every state → text│  start, submit,   │ LOAD httpfs, ducklake, json, icu     │
 │ Tree, Editor, Results        │  cancel, clear    │ ATTACH ducklake:<lake>catalog.duckdb │
 │                              │  ◀─────────────── │ classify → run → stream Arrow IPC    │
 │ poll every 100 ms:           │  FromWorker       │ chunks straight into OPFS            │
 │   store.ts reads manifest,   │  (engine stages,  │ holds Web Lock lake-console-worker:  │
 │   then one page of .arrows   │   accepted, …)    │   <workerId> for its whole life      │
 └──────────────┬───────────────┘                   └──────────────────┬───────────────────┘
                │ read only                                            │ only writer
                ▼                                                      ▼
        OPFS /lake-console/v6/queries/<key>/<runId>.json    RunManifest (replaced atomically)
                                            <runId>.arrows  schema + batches + EOS
```

- **One contract.** `src/shared/protocol.ts` holds valibot schemas for both directions of worker
  messages and for the manifest; both sides parse everything they receive, so nothing is cast.
  `src/shared/sql.ts` has the quoting, the catalog and identity SQL, the classifier and the pure
  catalog tree builder.
- **Result data never crosses postMessage.** The worker writes the running manifest, streams every
  chunk of the result into the `.arrows` file, then writes the done manifest; the UI trusts the
  file only when the manifest says done and the size matches. Heartbeats rewrite the manifest about
  once a second. DuckDB runs with `SET memory_limit = '2GB'` and
  `SET max_temp_directory_size = '0GB'` (the ENGINE line says `memory limit 2 GB, no spilling`),
  which bounds the engine, not the result. The wasm build would otherwise spill to JS memory in the
  worker with no cap, so a sort, aggregate or join too big for 2 GB grew the tab until the browser
  killed it; now it fails with DuckDB's own `Out of Memory Error` and the next query runs.
- **Paging, never the whole file.** For each page the UI streams the `.arrows` file through
  apache-arrow's `RecordBatchReader` over `file.stream()`: whole record batches before the page
  are skipped, the page's rows are taken, and the stream is cancelled. Only the page on screen and
  the batch being read are in memory, so the main thread never holds a result, however big. The
  cost is a sequential read up to the page: the last page of a 1.6 GB result reads the whole file
  (see the e2e timings). There is no byte-offset index. The total row count comes from the
  manifest.
- **Housekeeping.** Each worker deletes its own previous non-reusable run at its next submit. At
  boot, a worker sweeps the runs of workers whose lock is no longer held (crashed, terminated,
  closed tabs) and keeps only finished, cacheable runs. The locks are read after every manifest
  is, and a worker takes its lock before it writes any run, so a run whose worker holds no lock
  really is a dead worker's. A run whose owner cannot be read (a manifest is empty from its
  creation until its first write lands) is kept while any of its files is under 2 s old, and the
  UI retries such a manifest for 2 s too. Key directories are never removed, so no race with
  another tab can delete a directory it is about to write into.
- **Republish check.** At attach the worker fingerprints `catalog.duckdb` (a hash of the file's
  first 12,288 bytes, plus ETag and Last-Modified where the page may read them) and re-checks it
  with one ranged GET on every submit; if it changed, nothing runs and the ENGINE line offers
  [Reattach]. See [Republish check](#republish-check-r12).

## Constraints

- **Pinned pre-release engine.** `@duckdb/duckdb-wasm` `1.33.1-dev115.0` is the only build on
  DuckDB 2.0. Every dependency is pinned exactly. The browser blocking build is not in the
  package's `exports` map, so it is reached through the `duckdb-blocking` alias (Vite
  `resolve.alias` + a tsconfig `paths` entry). `tests/unit/engine.test.ts` pins the engine
  behaviour the worker relies on, so an upgrade that changes it fails there first.
- **Never the threads bundle.** The published wasm_threads extensions lack shared memory and fail
  with `LinkError … mismatch in shared state of memory` (duckdb-wasm#2288). The console uses the
  base (single-threaded) wasm, so the page needs no COOP/COEP headers.
- **Runtime network.** The wasm (33.75 MB, about 7 MB brotli) always comes from jsDelivr, pinned
  to the package version: it is over Cloudflare Pages' 25 MiB file limit, so it cannot sit beside
  the page there. httpfs, ducklake, json and icu come from extensions.duckdb.org, loaded
  explicitly in that order, so every engine starts in the same state (ICU, with `TimeZone` set to
  UTC, makes TIMESTAMPTZ casts and arithmetic work from the first query). Dev and e2e therefore need the internet; neither runs offline.
- **A lake on another origin** must send `Access-Control-Allow-Origin`. The set that is tested is
  production's: `Content-Range` and `Accept-Ranges` exposed, `ETag` not. See
  [A lake on another origin](#a-lake-on-another-origin).
- **Chromium only, verified.** Tested in headless Chromium (Playwright 1.62.1). It needs
  WebAssembly exceptions, OPFS sync access handles and Web Locks; other browsers are untested.
- **Each tab boots its own engine** (about 1.5 s plus the wasm).
- **Big results take browser storage.** A result is as big as its Arrow IPC form (`select *` of
  the 6M-row `lake.raw.bls.oews.series` is about 1.6 GB), and it stays cached until [Clear cache]
  or a quota error. Results are stored under format `v6`; [Clear cache] also removes the
  directories of older formats.
- **Cells.** Every value is formatted as DuckDB's own `::varchar` prints it, from the raw Arrow
  buffers where Arrow's own values are lossy: integers, decimals (HUGEINT included; a
  DECIMAL(p,p) has no integer digit, `.5`), floats (`1.0`, `1e+16`, `nan`, `-0.0`), dates,
  timestamps (TIMESTAMPTZ in UTC, `+00`: the engine runs with `TimeZone = 'UTC'`), times, intervals, blobs
  (printable ASCII as itself, other bytes as `\xHH`: `a\x00b`), and lists,
  structs and maps item by item (`[1, 2, NULL]`, `{'a': x}`, `{k=1}`). Known limits, each pinned in
  `tests/unit/cells.test.ts`: UHUGEINT values of 2^127 and above arrive as a signed Decimal(38,0)
  and show as negative; TIMETZ arrives as a plain TIME, so its offset is dropped (`12:34:56` for
  `12:34:56+02`); BIT arrives as BLOB bytes (`\x05\xFD` for `101`); BIGNUM is not decoded and says
  `(BIGNUM: cast to varchar to view)`. Cast to varchar to see any of these exactly.
- **Production.** `scripts/publish-console.sh` builds `dist/` with
  `VITE_LAKE_URL=https://lake.mallard.fish/` and deploys it to the Pages project
  `duckdata-console`, https://console.mallard.fish/. `dist/_headers` caches the hashed `/assets/*`
  for a year as immutable and has `/` revalidated on every visit, and `dist/404.html` makes a wrong
  path a 404 (without one, Pages answers every path with `index.html`). The lake must be read from
  its custom domain: `*.pages.dev` answers a ranged GET with the whole file, and DuckDB then fails
  with `Server sent back more data than expected`. Results are cached per origin, so what a
  browser stored under an earlier address of the console is not seen from this one.

## Engine notes

### If-Match on catalog reads (duckdb-wasm#2306)

httpfs sends `If-Match: <etag>` on its range reads of `catalog.duckdb`, but the wasm HTTP runtime
passes every header value except `Authorization` through `encodeURI`, so the server receives
`If-Match: %22…%22`. A server that enforces If-Match (nginx, Caddy, S3, R2) answers 412 and ATTACH
fails with `ETag on reading file ".../catalog.duckdb" changed after it was opened`. The blocking
build has the same code as the async one; upstream's fix is the open PR #2297.

The fix lives in the worker (`src/worker/engine.ts`): it replaces `XMLHttpRequest` in its own
global scope with a subclass that undoes the encoding on `If-Match` only, and only when the value is
exactly what `encodeURI` produces. Why there, and not by stripping `ETag` from `/catalog.duckdb` in
a dev-server middleware:

- Vite's dev server (sirv) never looks at If-Match, so the bug cannot bite in dev; stripping ETag
  there would fix nothing.
- The bug bites on strict hosts that let the page read their ETag, which a dev middleware cannot
  reach. The worker fix works on every such host and keeps httpfs's own "ETag changed" check
  working.
- When the runtime stops encoding, the fix passes values through unchanged.

It does nothing against production's lake, which is on another origin and exposes no ETag, so
httpfs never sends If-Match there (next section).

Two tests guard it. `tests/unit/engine.test.ts` fails when the bundled runtime stops URI-encoding
header values, so the fix can then be removed. `tests/e2e/engine.spec.ts` (the worker alone)
attaches through `tests/e2e/strict-server.ts` with its `exposing` headers, which answers 412 to a
wrong If-Match, and checks that httpfs really sent If-Match, unencoded. Without the fix it fails
at ATTACH.

### A lake on another origin

Production's console reads its lake from another origin, so the browser applies CORS to every
request the page and the engine make. What that changes, and what the lake has to send
(`infra/main.tf` sets it for https://lake.mallard.fish/; `tests/e2e/strict-server.ts production`
sends the same):

- **Reading at all** needs `Access-Control-Allow-Origin` on `catalog.duckdb` and every file under
  `duckdata/`. Without it the browser reports only `Failed to fetch`, the same as for a lake that
  is down, so the attach error names both causes:
  `catalog not reachable: …: TypeError: Failed to fetch (the lake is on another origin than this
  page, …: either the request failed, or the lake does not send Access-Control-Allow-Origin for
  it)`.
- **Response headers.** A script may read only the CORS-safelisted response headers
  (`Content-Length`, `Content-Type`, `Last-Modified` among them) and those the lake lists in
  `Access-Control-Expose-Headers`. The engine is handed whatever the script may read
  (`getAllResponseHeaders`); production's lake exposes `Content-Range` and `Accept-Ranges` for it,
  on top of the safelisted `Content-Length`.
- **No ETag, so no If-Match.** httpfs sends `If-Match` only when it could read an `ETag`.
  Production's lake does not expose one, on purpose: `If-Match` is a header browsers preflight, and
  with duckdb-wasm#2306 it would also be malformed. So from another origin httpfs sends no
  `If-Match`, the fix above has nothing to do, and httpfs itself cannot notice a catalog replaced
  under it. The republish check below is then the only guard, which is why it reads the file
  rather than its headers. A lake that does expose `ETag` (strict-server's `exposing` set) must
  also answer `OPTIONS` and allow `If-Match`.
- **Preflights.** The console sends none. Measured in the e2e suite against the production header
  set: the engine's `HEAD`s and ranged `GET`s (`Range: bytes=a-b`, a CORS-safelisted form) and the
  republish check's ranged `GET` with `cache: "no-store"` (which adds only headers the browser sets
  itself) reach the lake with no `OPTIONS` before them. The lake's preflight Worker (it answers
  `Access-Control-Allow-Headers: *` and `Access-Control-Allow-Methods: GET, HEAD`) is there for
  other readers: suffix ranges (`bytes=-N`), `If-None-Match`, and Firefox's preflight of a
  script-set `User-Agent`.
- **The write-ahead log.** DuckDB asks for `catalog.duckdb.wal` at attach and gets a 404, the
  only request the lake refuses in the e2e run. The lake's deployment keeps a `404.html` so that
  Cloudflare Pages answers a missing path with a 404 and never with a page and status 200.
- **Nothing else moves.** The wasm and the extensions come from jsDelivr and
  extensions.duckdb.org either way, the console's own files and its worker stay on the page's
  origin, and the page needs no COOP/COEP headers.

### Republish check (R12)

The worker fingerprints `catalog.duckdb` when it attaches and again before every run
(`readCatalogFingerprint` in the worker, `catalogFingerprint` in `src/shared/protocol.ts`): one
`GET` with `Range: bytes=0-12287` and `cache: "no-store"`. The fingerprint is the SHA-256 of those
12,288 bytes, then the response's `ETag` and `Last-Modified` when the page may read them.

- **Why the bytes.** They are the three 4096-byte blocks every DuckDB file starts with: the main
  header and the two database headers. DuckDB gives a file a random 16-byte identifier when it
  creates it, kept in the main header, and every checkpoint writes a database header with the next
  iteration count. Measured with DuckDB 2.0.1: two files built by the same steps differ in the
  identifier (and the header's checksum) and nowhere else in the head, and a write changes the
  database headers. `dd-flock build` creates a new catalog file every time, so every publish has
  a fingerprint of its own, on any host and from any origin.
- **Why not the headers alone.** From another origin the page cannot read production's `ETag`,
  Cloudflare Pages sends no `Last-Modified`, and `Content-Length` is 12,288 bytes plus a whole
  number of 256 KiB blocks, which most republishes leave the same. The check used to be
  `ETag | Last-Modified | Content-Length` from a `HEAD`, and read cross-origin from Pages it would
  have compared sizes only.
- **Why the validators stay in.** Where the page can read `ETag`, so can httpfs, which then sends
  it as `If-Match`: a catalog replaced by the same bytes (`touch` in dev changes Vite's weak
  `ETag: W/"<size>-<mtime ms>"` and its `Last-Modified`) fails httpfs's reads on a strict host, so
  the engine must reattach then too.
- **What it accepts.** A server that ignores `Range` and sends the whole file is read for its head
  only. An answer that is an HTML page, or whose bytes are not the start of a DuckDB file (no
  `DUCK` at byte 8, or under 12,288 bytes), fails the attach with `Check the lake URL.` A check
  that cannot be made before a run (the network is down) is not taken for a republish.
- **Limit.** A catalog file without the identifier (an older storage format) that is rebuilt by
  the same steps to the same layout has the same head; only a readable `ETag` or `Last-Modified`
  tells such builds apart.

## Tests

- **Unit (`tests/unit`, vitest in Node).** `protocol` and `sql`: the contract, keys, which lake
  URL a page reads, the catalog fingerprint (two builds with no header to tell them apart, a
  validator alone, bytes that are not a DuckDB file), quoting and the catalog builder. `status`: every engine and run state gives a distinct, non-empty line.
  `cells` and `engine` run real duckdb-wasm (the Node blocking build): exact cell strings for every
  type, and the engine behaviour the worker relies on (classifier verdicts, synchronous binder
  errors, the cancel message, last-statement results, all 250,000 rows of `range(250000)` streamed,
  the memory limit, the drain that frees a connection after an abandoned stream, the If-Match
  encoding), and `store.ts`'s page reader on a real stored stream (first page, a page across two
  batches, the short last page, no rows, and that it stops reading after the page).
- **End to end (`tests/e2e`, Playwright, headless Chromium, against `.lake`).**
  `console.spec.ts` drives the UI on one shared page, in order: boot and tree, tree insertion and
  Ctrl+Enter, cache hit and [Run fresh] of the cached SQL after the editor changed, a verbatim
  Catalog Error, all 250,000 rows of `range(250000)` stored and paged (Next, Last, Prev, First,
  with the pager line on screen at 1280x720) then a cached run, a volatile SELECT, cancelling a
  remote scan of `lake.raw.ffiec.hmda.lar`, cache-off after `create temp table` and the header of a
  two-statement run, the OPFS invariants, a reload (sweep, cache hit, [Clear cache]), and cells
  whose rendered text keeps spaces and marks control characters; then, each in a context of its
  own, boot failures (the wasm blocked, a lake URL that answers with an HTML page), a result
  bigger than the storage quota, `select * from lake.raw.bls.oews.series` (about 6M rows), whose
  stored row count must match native DuckDB's `count(*)` (through `uv run`), paged to its last
  page and back with the main thread's memory (JS heap plus ArrayBuffers, via CDP) checked to
  stay flat; then a republish of a served copy of the catalog, [Reattach], and a RUN line that no
  longer says to reattach. Three tests pin the production shape, a lake on another origin with
  production's CORS headers: a parquet scan whose answer matches native DuckDB's, with no
  preflight, no If-Match and no refused request but the WAL probe; a lake swapped for another of
  the same size, which no header the page can read shows, caught by the republish check and run
  fresh after [Reattach]; and an unreachable lake, whose error says the origin may not be allowed.
  `engine.spec.ts` drives the worker alone through `tests/e2e/engine-harness.html`, including the
  classifier on clock functions, `repeat` and comment-only text, and two lakes built with the same
  snapshot ids served one after the other at one URL (the second must run fresh).
  `playwright.config.ts` starts Vite on 5173 and the strict server on 127.0.0.1:8841, with its
  `exposing` headers; the tests that build, copy or re-serve a lake (`tests/e2e/lakes.ts`, through
  `uv run`) serve it on 8842 and 8843, with `exposing` or `production` headers. All of these are
  other origins than the page's `localhost:5173`.

## Manual checks

The e2e suite cannot reach these reliably, because no single step of a real query blocks long
enough on its own. Check them by hand after changes to the worker, the polling loop or `status.ts`,
with `just console-dev` and Chrome DevTools. Pausing the engine worker (Sources → Threads → the
`engine.ts` worker → pause) stands in for a step that never returns.

1. **Boot stall.** Reload and pause the worker while the ENGINE line says `Loading…`. After 20 s in
   one stage it adds `· taking unusually long` and [Restart engine]; click it and the engine boots.
   With `cdn.jsdelivr.net` blocked (Network → block request domain) the boot instead fails with the
   verbatim network error and [Retry — start a new engine].
2. **Stale heartbeat and force stop.** Run
   `select count(*) from (select distinct * from lake.raw.ffiec.hmda.lar)` and pause the worker
   while it says `Running`. After 2 s the RUN line adds `· no progress report for N s (…)`. Click
   [Cancel]: `Stopping…`, and 3 s later [Force stop — restarts engine; …]. Click it: the RUN line
   reads `Cancelled — engine was restarted; in-memory tables and settings were lost` and the
   ENGINE line boots a new engine.
3. **Lock release on terminate (R11).** Once the new engine from step 2 is ready, click [Clear
   cache]. The note must not say `skipped (in use by another tab)`: the terminated worker's lock
   was released, so its orphaned `running` run counts as a dead worker's and is removed.
4. **No reply.** Pause the worker while it is ready, then [Run]. After 5 s `Submitting…` adds
   `· no reply from engine for N s` and [Restart engine], which starts a new engine and fails the
   run with `engine restarted before the run finished`.
5. **Republish check.** With the engine ready, rerun `just console-lake` (a new catalog file), or
   `touch apps/dd-console/.lake/catalog.duckdb` (the same bytes under a new ETag). The next [Run]
   reads `Not run: the lake was republished — reattach first`, the ENGINE line says `Lake was republished since this engine attached`, and
   [Reattach] boots a new engine on the new catalog.
6. **Two tabs.** Run a query in one tab, then the same SQL in a second: it is CACHED there too. Run
   `select random() r` in the first tab, then [Clear cache] in the second: the note says
   `1 skipped (in use by another tab)`.
