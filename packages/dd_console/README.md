# dd_console: the lake console

A SQL console over the published duckdata DuckLake that runs entirely in the browser. DuckDB
(duckdb-wasm, blocking build) runs in a module Web Worker, results are stored in OPFS keyed by a
hash of the lake snapshot and the SQL, and the UI polls OPFS for them.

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
  there would fix nothing and would weaken the republish fingerprint.
- The bug bites on strict production hosts, which a dev middleware cannot reach. The worker fix
  works on every host and keeps httpfs's own "ETag changed" check working.
- When the runtime stops encoding, the fix passes values through unchanged.

Two tests guard it. `tests/unit/engine.test.ts` fails when the bundled runtime stops URI-encoding
header values, so the fix can then be removed. `tests/e2e/engine.spec.ts` attaches through
`tests/e2e/strict-server.ts`, which answers 412 to a wrong If-Match, and checks that httpfs really
sent If-Match, unencoded. Without the fix that test fails at ATTACH.

### Republish check headers (R12)

The worker fingerprints `catalog.duckdb` from `ETag | Last-Modified | Content-Length`. Checked
against Vite 8.3.8: the dev server serves `publicDir` through sirv with `etag: true`, so it sends a
weak `ETag: W/"<size>-<mtime ms>"` and `Last-Modified`, and ignores `If-Match` (only
`If-None-Match` is honoured). The republish check is therefore on in dev, and a rebuilt `.lake`
changes the fingerprint. Cloudflare Pages also sends ETag.
