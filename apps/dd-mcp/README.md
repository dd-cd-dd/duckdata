# dd-mcp: the lake as an MCP App

An MCP server that Claude adds as a custom connector. Its tools explore and query the published
DuckLake (https://lake.mallard.fish) and search its docs (https://docs.mallard.fish), and every one
of them computes its answer in the user's browser, inside the view Claude frames in the
conversation. No server runs a query or sees a row: the server is static files and one stateless
function.

This is the user-ready rebuild of the proof of concept on branch `dd-mcp-poc`, whose README records
what it proved. This app keeps those facts and re-derives the design. All six tools work, each
built and reviewed in a stream of its own and merged on 2026-12-13: `show_tables` and
`show_columns` read the lake's catalog, `ls_docs` and `grep_docs` list and search the docs,
`run_sql` runs any SQL and pages what does not fit through saved files, and `build_chart` compiles
a LayerChart component in the view. They share one contract, below. A preview is deployed at
https://mcp-app.duckdata-mcp.pages.dev/ (the connector URL ends in `mcp`; see "Deploying"), but
nothing has been seen in Claude yet.

## The tools' contract

| Tool           | Parameters                                                                                                                                                                                                       | Answer                                                                                                                                                                                                                            |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `show_tables`  | `schemas`: lake paths, default `["data"]`                                                                                                                                                                        | A tree per schema, `├── annual (33,152 rows) -- comment`; too long, the schemas alone, fewer levels down                                                                                                                          |
| `show_columns` | `tables`: lake paths (a schema is every table under it); `columns`: column globs, default `["*"]`                                                                                                                | Per table `lake.x.y (N rows, M columns)`, its comment, then `name TYPE [NOT NULL] -- comment`; tables that do not fit whole are brief, then left out, each with its `Next`                                                        |
| `ls_docs`      | `paths`: docs paths, default `["docs/*"]`; `long`: default `false`                                                                                                                                               | `ls -p`'s output (`ls -lp` with `long`)                                                                                                                                                                                           |
| `grep_docs`    | `pattern`; `paths`: docs paths, default `["docs"]`; `case`, `fixed_strings`, `word_regexp`, `max_count`, `context`, `before_context`, `after_context`, `output` (rg's flags, rg's defaults); `offset`: default 0 | `rg`'s output; longer than one answer, the lines that fit and a `Next` with the `offset` to go on from                                                                                                                            |
| `run_sql`      | `sql`: SQL or a saved file's bare name; `save_as`: a file name; `stop`: a file an earlier call left saving                                                                                                       | A markdown table `\| name (TYPE) \|` of every row; too long, the rows that fit, every row saved as `result-<hash>.parquet` (a whole saved file is paged in place), and `Next` pages; with `save_as`, a summary and the first rows |
| `build_chart`  | `sql`: as `run_sql`'s; `chart`: a Svelte component's source; `output`: `"view"` (default) or `"svg"`                                                                                                             | What was drawn (size, columns, layers, marks, warnings, text); with `svg`, the SVG, or too long, `chart-<hash>.svg` and the `Next` calls that read it                                                                             |

What every tool keeps to:

- **Inputs.** Every input is a `z.strictObject`, so an argument a tool does not take is refused by
  name (`ToolDefinitionShape` checks it). Names are snake_case; a parameter has a default where
  one is obvious and is optional only where leaving it out means something. Both listings show
  `inputSchemaOf(input)`: zod's JSON Schema without its safe-integer bounds.
- **Three vocabularies.** A _lake path_ (`LakePath`, `src/catalog/path.ts`) is dot-separated names:
  `lake.` is optional and `lake` alone is the whole lake; `*` and `?` match within one name and
  `**` any number of names; case is ignored; SQL's `"quotes"` keep a name as written. A _docs
  path_ is a repo path or glob as `rg -g` reads it, or a docs.mallard.fish page URL, which names
  the file it renders from. A _file_ is a saved file's name (`SaveName`); where a tool takes SQL, a
  bare file name reads all of it (`from 'name'`).
- **An answer's shape.** A note first, only when something was missing or left out, then the body.
  Every pointer to another call is a line of its own, `Next: <tool> <JSON arguments>` (`next` in
  `src/answer.ts`), which the agent can call as written; advice goes before it, never after it on
  the line. Every tool test passes each answer through `nextCalls` (`src/test/fixtures.ts`), which
  fails on a `Next` that is not a line of its own, names no tool, or whose arguments that tool's
  input refuses. The limit is always said as "one answer (100,000 characters)" (`ONE_ANSWER`). Numbers
  in prose are written with en-US separators (`count`, `counted`); a program's own output is left
  as it prints. Answers are text alone: no `structuredContent` reaches the agent.
- **Names that select nothing** are each a line of the note, with what is there instead, from the
  deepest part that exists (`data.bls.qcw names no schema. Under lake.data.bls are …`), or a
  `Next` where the name is another kind of thing (a table given to `show_tables`, a saved file).
  The call answers if anything was selected and fails only when nothing was. `ls_docs` and
  `grep_docs` keep `ls`'s and `rg`'s own complaint lines and add the tool's line after them.
- **Outcomes.** A call is answered, refused, failed or stopped (`OutcomeKind`, `src/answer.ts`),
  and the agent reads (`told`): the answer itself; `<name> did not run; fix its arguments:` and zod's
  account; `<name> failed:` and the message; `<name> was stopped: <reason>.`, where an app
  tool's time running out is "the app tool's 40 s were up".
- **The server's form** answers `<name> is running in the duckdata view as call <id>. Its answer
  comes with the user's next message, not in this turn.`, and the view's model context is
  `Answer to <name> (call <id>):` and what the agent would have read, without the arguments again.
- **Catalog figures.** Row counts are `count(*)`, exact (DuckLake answers it from its catalog,
  deletes subtracted), in both catalog tools; names are printed as DuckDB quotes them (`quoted`,
  keyword-aware).
- **Files a tool names itself** are `<kind>-<hash>.<ext>` (`ownName`, `src/data/protocol.ts`), a
  hash of what made them, so the same call replaces its own file.
- **A value too long for one answer** is read back in parts: each `Next` is a `substr` whose cell
  fits one answer, measured as `run_sql` writes it (`textParts`) on the very text `substr` cuts:
  DuckDB's own VARCHAR of the value, read back from the file, or the saved SVG's text.
- **Values in cells** read as DuckDB 2.0 casts them to VARCHAR: inside a list or struct a string is
  quoted only where it would be misread, and decimals and dates are bare (`valueText`).
- **The view** keeps every call in the conversation's order, oldest first, each with its
  arguments (short ones inline, long ones folded), its answer as the tool draws it, and "What
  Claude read", the text the agent was given.

## Layout

| Path                         | What it is                                                                                                                                                                                                         |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `src/tools/<slug>/`          | One tool each, and everything it is: `tool.ts` (what the agent sees), `view.ts` and its Svelte (how it runs and draws in the browser), its tests, and a `README.md` with its contract. See "For tool authors"      |
| `src/tool.ts`                | `defineTool`, `inputSchemaOf` (the JSON Schema both listings show) and the shape a tool definition must have, strict input included. Read by the build in Node, so no DOM or Svelte                                |
| `src/answer.ts`              | How every answer reads: `ANSWER_CHARS` and `ONE_ANSWER`, `count` and `counted`, `next`, `cell` and `textParts`, and `told` for each `OutcomeKind`. No DOM: the server, the view and the tools' Node code import it |
| `src/catalog/`               | What both catalog tools share: `path.ts` (the `LakePath` grammar and its matching; no data layer, as `tool.ts` files import it) and `catalog.ts` (the catalog read, `quoted` names, `count(*)` rows, `missed`)     |
| `src/server/mcp.ts`          | The whole function: the MCP endpoint, the lake relay, and the static files. `worker.ts` is its entry; the build bundles it into `dist/_worker.js` with every tool definition                                       |
| `src/view/`                  | The one page every tool opens: finds which tool was called, runs it, sends the answer back, and offers every tool as an app tool. `Shell.svelte` frames a tool's `View`                                            |
| `src/data/`                  | The data layer every tool reads the lake through (`context.lake`): `protocol.ts`, `engine.ts`, `worker/`, `client.ts`. See "The data layer"                                                                        |
| `src/kb/`                    | The knowledge base: `kb.ts` (the index's zod schema, `loadKb`, `kbFileUrl`, `globMatcher`, `kbSelect`; no DOM or Node) for the tools, `build.ts` (Node) for the build. See "The knowledge base"                    |
| `src/site.ts`                | Where everything is: the site's paths, the resource URI, the DuckDB extensions, and what a server result tells its view (`OpenedBy`)                                                                               |
| `src/files.ts`               | The files served beside the view (the docs, DuckDB's engine and pinned extensions), made in Node for the build, `vp dev` and the tests                                                                             |
| `src/test/`                  | The Node test harness every tool's tests use (`fixtures.ts`): the site served from the test, a Lake with the published lake attached, a ToolContext                                                                |
| `vite.config.ts`             | The build: the view, the files served beside it (docs, DuckDB), the function, and a refusal of any `dist/` Pages would refuse                                                                                      |
| `pages/`                     | Pages' own `_headers`, `_routes.json` and `404.html`, copied into `dist/`                                                                                                                                          |
| `wrangler.jsonc`             | The Pages project for every wrangler run, local or deploy: its name, `dist/`, and the Workers compatibility date the function runs on                                                                              |
| `tests/site/`                | A served site checked with the official MCP client and plain HTTP, no browser (`just mcp-site`)                                                                                                                    |
| `tests/e2e/`, `playwright.*` | The view framed as Claude frames it, driven by the official client and `AppBridge`. Run only by the build-chart stream (see "Testing")                                                                             |

## The server: static files and one function

A static host cannot be an MCP server on its own. MCP's HTTP transport is JSON-RPC over `POST` in
every revision, Cloudflare Pages answers a `POST` to a static file with 405, and a response must
repeat its request's `id` (POC README, measured 2026-12-11). Claude connects from Anthropic's
servers, not from the user's browser, so nothing in the page can stand in.

So `dist/_worker.js` answers `/mcp` and `/lake/*` (`pages/_routes.json`), and Pages serves every
other path as a file. The function keeps no state and is never edited by hand: the build bundles
it from `src/server/` with every `src/tools/*/tool.ts`, the built view's HTML and the site's
address, then imports what it made once. The function checks every tool definition as it starts
(`ToolDefinitionShape` in `src/tool.ts`), so a bad name or an over-long first description line
fails the build. It is bigger than the POC's shim (124 kB minified, mostly zod), for two reasons:

- it checks each call's arguments against the tool's own zod schema, so a bad argument comes back
  to the agent as an error result in the same turn, not a message later from the view
- it relays the lake (below), which a file cannot do

It speaks both eras of the protocol: `initialize` (2025-11-25, 2025-06-18, 2025-03-26) and the
stateless 2026-07-28 revision (`server/discover`, the revision in `_meta`, and the
`MCP-Protocol-Version`, `Mcp-Method` and `Mcp-Name` headers checked against the body, base64
sentinel included). It answers `initialize`, `server/discover`, `ping`, `tools/list`,
`tools/call`, `resources/list`, `resources/templates/list` and `resources/read`; a notification
gets 202 and no body, as does a response (a message with `result` or `error` and no `method`), and
anything else is a JSON-RPC error (404 in the stateless era). A body that is not JSON gets -32700,
and JSON that is not one request -32600. The envelope is read before the params, so params of the
wrong type get -32602 with the request's own id. A sentinel header that is not base64 is a header
mismatch (-32020), not a fault. Lists say they may be cached for an hour, as they change only with
a deployment. Nothing in the function throws past its handler: a lake that cannot be reached is a
502, with the CORS headers, so DuckDB in the view reports it rather than an opaque failure.

**A client that cannot show views.** Every tool needs a host that renders MCP App views; Claude
Code and the API's MCP connector do not. A client says it can with the
`io.modelcontextprotocol/ui` extension and `text/html;profile=mcp-app` among its MIME types (what
ext-apps' `getUiCapability` reads): a legacy client once, in `initialize`, and a stateless one in
every request's `_meta`. A client that does not declare it is told so, in `instructions` and in the
text of every call, and is never told an answer is on its way. It is not refused, because whether
Claude itself declares the extension has not been seen, and a refusal would break the one host
the app is for. A legacy `tools/call` cannot know (the function keeps no state), so its text adds
that if no view appeared, none will answer.

## How a call reaches the view, and its answer the agent

Every tool computes in the browser, so the server can never return an answer. The question is how
the answer reaches the agent, and how soon. What Claude offers, from its docs
(claude.com/docs/connectors/building/mcp-apps/, read 2026-12-13):

| Path                                               | When the agent has the answer                      | Limits                                                                                                                                                                            |
| -------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Server tool linked to the UI resource (`_meta.ui`) | Never: the server's result is all the call returns | Opens a new view (a new iframe) for every call (`instance-supersession.md`)                                                                                                       |
| App tool, offered by the view (`onlisttools`)      | In the call's own result, the same turn            | Only from the user's message after the first view opens; only remote connectors; not in every organization; 45 s to answer; 100,000 characters of text; 64 tools (`app-tools.md`) |
| `ui/update-model-context` from the view            | With the user's next message (unverified, below)   | Each update replaces the last; works wherever MCP Apps do                                                                                                                         |
| `ui/message` from the view                         | When the user approves and sends it                | 8,000 characters; only on a user's action (`send-messages.md`)                                                                                                                    |

So each of the six tools is offered both ways, under the same name and schema (one definition,
`src/tools/<slug>/tool.ts`, read by both sides so they cannot drift):

1. **As a server tool**, linked to the view. The function answers at once, saying the tool is
   running in the view and its answer comes with the user's next message. Its result's
   `structuredContent` (`OpenedBy` in `src/site.ts`) names the tool and carries an id minted for
   the call. The view learns which tool opened it from the host's `toolInfo`, or from that result
   for a host that sends none, takes the arguments from `ui/notifications/tool-input`, runs the
   tool, and sends the answer with `ui/update-model-context`. This is the fallback, and on a
   conversation's first message it is the only path.
2. **As an app tool**, offered by every open view. Its result is the answer: the same turn. The
   view lists the tools through `onlisttools`/`oncalltool` with the same JSON Schema the server
   lists (`z.toJSONSchema(input, { io: "input" })`), not through `app.registerTool`, because
   ext-apps 2.0.4's `registerTool` checks the arguments itself and throws before the tool runs.

**Names.** Both forms share the tool's one name. The server's form adds one clause to the
description: it opens the view, its answer comes with the next message, and an open view's tool of
the same name answers in its result. The rest is said once, in `instructions`, and in each call's
result, rather than in all six descriptions. The POC used two names (`lake_open`,
`lake_query`); one name per tool keeps the six tools the user asked for as six names, and the
descriptions tell the forms apart. If the first test in Claude shows the two forms colliding, the
app tools take a suffix in `src/view/main.ts` and nothing else changes.

**Failures are answers.** Claude's docs say an app tool's error result "might not contain your
message", and advise returning "a normal result that says what to change" when Claude can recover
(`app-tools.md`). A bad SQL query or regex is exactly that, so a view never sends `isError`: a tool
that throws, or is called with arguments its schema refuses, answers with text that starts
`<name> failed:` or `<name> did not run; fix its arguments:`. The server's own argument check
still returns `isError: true`, as the MCP specification asks for a tool execution error.

**A view mounted again.** Reopening a stored conversation mounts its views again, as they scroll
into view, and the host hands each its call again (`instance-supersession.md`). The view runs the
tool again to draw it, but sends model context only for a call it has not answered before: it
remembers answered calls in `localStorage`, by the server's call id (or the host's `toolInfo.id`).
Without this an old view would replace a newer view's context with a stale answer. Tools whose run
is expensive should keep their own result (OPFS) rather than recompute it on every mount.

**What is not settled.** That `ui/update-model-context` reaches the agent with the user's next
message is what the ext-apps docs describe, but nothing has shown it in Claude, and Claude's own
`instance-supersession.md` describes model-context updates as "the data a widget makes available
for Claude to read through a tool call, not with the user's message". ext-apps also says each
update overwrites the last; whether Claude keeps one per view or one per connector is not
documented. If it is one per connector, several server calls in one turn (`show_tables`, `ls_docs`
and `grep_docs` together) leave only the last view's answer. The remedy then is for each view to
gather its siblings' unsent answers (they share an origin, so `localStorage` or a
`BroadcastChannel`) and send them all. The first test in Claude should answer, in this order: does
the view's script load at all (below, "One origin"); does model context reach the agent on the next
message, and is it kept per view; do app tools appear from the second message.

Considered and rejected:

- A server that held the call open until the view posted its answer back (`app.callServerTool`):
  the answer would pass through a server, the function would need state (a Durable Object), and
  nothing documented says Claude renders the view before the server's result arrives.
- Answering some tools in the server's own result, which is same-turn on every message. `ls_docs`
  could be answered from `kb/index.json`, and netgrep runs in Workers, so `grep_docs` could too;
  `show_tables` and `show_columns` would need a schema file published with the lake. It would make
  the first message useful, but the app is meant to compute in the user's browser, the free plan
  gives a function 10 ms of CPU per request, and every such call would spend the shared request
  quota (below). Left to the final round, when the first test in Claude has shown what the
  fallback is worth.

## One origin: what the view loads, and from where

The resource declares one origin, the site's, as both `connectDomains` and `resourceDomains`.
Nothing is fetched from a third party at run time:

| Path under the site          | What                                                                                                                                |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `mcp`                        | The MCP endpoint, answered by the function                                                                                          |
| `lake/…`                     | The lake, relayed by the function from https://lake.mallard.fish (below)                                                            |
| `assets/…`                   | The view's scripts, styles and anything they import (netgrep's wasm, the Svelte compiler, Tailwind, LayerChart, d3), content-hashed |
| `duckdb/<version>/…`         | duckdb-wasm's engine, gzipped, and the extensions the lake needs, laid out as DuckDB asks a repository for them                     |
| `kb/docs/…`, `kb/index.json` | The knowledge base: the markdown docs.mallard.fish renders, byte for byte, and its index (below, "The knowledge base")              |

Every file is served with `Access-Control-Allow-Origin: *`, because the view runs on Claude's
sandbox origin, never the site's. `assets/` and `duckdb/` are immutable; the rest revalidates.

**No `ui.domain`.** Without one, Claude derives the view's sandbox origin from the conversation and
the connector (`instance-supersession.md`), so OPFS, `localStorage`, Web Locks and
`BroadcastChannel` are shared by one conversation's views and by nothing else. That is the scope a
file `run_sql` saves for a later `build_chart` should have. A fixed `ui.domain` would share them
across every conversation and tab of the connector, leak saved results between conversations, and
fail outright ("shows an error instead of rendering the app", `troubleshooting.md`) if the
connector URL was added in any other spelling than the one the domain was hashed from.

Every server call mounts a new iframe, so several views, each with its own data worker, run at
once in one origin and share its OPFS; "The data layer" says how they keep out of each other's way.

**Saved files.** `run_sql`'s `save_as` names a file (`name.parquet`, `.csv` or `.json`, checked by
the data layer's own `SaveName`), and later SQL, in `run_sql` or `build_chart`, reads it by that
name: `from 'name.parquet'`, or by its bare name alone, which `SqlOrFile` reads as
`from 'name.parquet'` (a saved file's name is never valid SQL, so there is nothing to guess). The
data layer registers every saved file with DuckDB under its name before each query.

**The view's own script comes from the site**, so the design depends on Claude applying
`resourceDomains` as well as `connectDomains`. The POC was one file with everything inline so that
it needed only `connectDomains`, because of reports that Claude has served the sandbox page with
its fixed policy and none of the declared origins ([claude-ai-mcp#40](https://github.com/anthropics/claude-ai-mcp/issues/40),
later comments; [ext-apps#761](https://github.com/modelcontextprotocol/ext-apps/issues/761)). If
that happens the view cannot start, and the inline script in `index.html` names what the policy
refused in the view; the agent hears nothing. Inlining the entry chunk would let the view at least
report it, but Rollup puts code the entry shares with lazy chunks (Svelte, later DuckDB's client)
in the entry chunk, which those chunks import by URL: an inlined copy would be a second instance.
So it is not done, and this is the first thing to check in Claude.

**Vite's `base` is the site's absolute URL**, set at build time from `VITE_SITE_URL` (or
`SITE_URL` in `src/site.ts`). This is the pattern for every module and asset a tool adds: a
dynamic `import()` becomes a chunk under `assets/`, and `new URL("x.wasm", import.meta.url)` an
asset there, both loaded from the site. A build is therefore for one address: the preview and
production builds differ.

One browser rule bends the pattern: a `Worker` runs only a script of the page's own origin or a
`blob:`, and Claude's policy (`worker-src 'self' blob:`, measured by the POC) also governs what a
worker imports. So a blob that imports the worker module from the site is refused too: measured
in headless Chromium under that policy with the site declared, the worker never ran. The data
layer instead fetches its worker's bundle as text (`connect-src`, for which the site is declared)
and starts it from a `blob:`. Vite builds that bundle as one classic script that imports nothing
(`worker.format: "iife"`), because Chromium will not run a module worker from a `blob:` in a frame
on an opaque origin (measured), and a classic one runs anywhere (see "The data layer").

The pattern covers what is known at build time. Code compiled at run time (build_chart's Svelte)
imports bare specifiers (`svelte`, three `svelte/internal/*`, `layerchart`, d3), which must
resolve to the same instances as the bundle's, and Vite has those only under hashed chunk names.
build_chart rewrites each to a `blob:` module that re-exports the bundle's own module, loaded by a
dynamic `import()` in `src/tools/build-chart/modules.ts`; no import map, and no change to the
build. Its README says why, and what holding the whole Svelte runtime for it costs every view (the
entry's static closure: 81 kB gzipped before, 114 kB after).

**The lake** comes through `lake/` so the view needs no second origin. The function passes only
the read and its conditions (`Range`, `If-Match`, `If-None-Match`, `If-Modified-Since`,
`If-Range`) to `https://lake.mallard.fish/<path>`, streams the answer back, and answers `OPTIONS`
itself. DuckLake stores data file paths relative to the catalog's data path, so an attach can point
both at the site:

```sql
ATTACH 'ducklake:<site>lake/catalog.duckdb' AS lake
  (READ_ONLY, DATA_PATH '<site>lake/duckdata/', OVERRIDE_DATA_PATH true)
```

as dd-console already does for its own lake URL. Checked with native DuckDB against the local
function (2026-12-13): the attach took 1.0 s, `count(*)` of `lake.data.bls.ces.annual` read 33,152,
and DuckDB's HTTP log shows no host but the site.

**The cost, and what it puts at risk.** Each range read is one invocation of the function, which
Cloudflare counts against the account's Workers requests (100,000 a day on the free plan, reset at
midnight UTC), where the POC's direct reads of lake.mallard.fish cost none. Measured through the
local relay (2026-12-13): the attach takes 8 requests, `describe` of `qcew.county_quarterly` 12, and
`select year, sum(total_wages) from lake.data.bls.qcew.county_quarterly where state_fips = '06'
and ownership_code = '0' group by all` 754 requests and 7 s, so about 130 such queries a day.
`/mcp` is the same function: once the quota is spent, Pages either fails closed (an error page) or
fails open (static files only, so `POST /mcp` gets 405), and the MCP endpoint is down until
midnight UTC either way. A separate Worker would not help, as the quota is the account's. The ways
out, for the user to choose, as the first two bend "every asset from the MCP domain":

- declare https://lake.mallard.fish as a second `connectDomains` origin (it already answers with
  `Access-Control-Allow-Origin: *`, and dd-console reads it cross-origin), and keep `lake/` only
  for hosts that honour one origin
- on the production host only, serve `/lake/*` without a Worker, if a zone rule (an origin rule to
  the lake's bucket) can do that for a path of a Pages custom domain; it cannot on `*.pages.dev`
- Workers Paid, which removes the daily limit

Which plan the account is on was not checked.

**Pages' limits**: no file over 25 MiB, at most 20,000 files. duckdb-wasm's engine is 32 MiB, so
the build gzips it (8.5 MB) and the view must inflate it (`DecompressionStream`). The build fails
on any file Pages would refuse. `dist/` is now 26 MB in 289 files (build_chart's LayerChart, d3
and compiler chunks are most of the files).

**DuckDB**: duckdb-wasm `1.33.1-dev115.0`, the extensions `httpfs`, `ducklake`, `parquet`, `json`
and `icu` from extensions.duckdb.org, downloaded once into `node_modules/.cache/dd-mcp`.
extensions.duckdb.org serves one DuckDB version's extensions under one path and republishes them
in place, so `src/files.ts` pins each file's sha256 and the build fails on any other bytes (a new
pin is a deliberate edit, after the tests pass on it). The build also starts the engine once to
read its version, and fails if `DUCKDB_EXTENSION_PATH` names another, which would otherwise only
show as a failed start-up in the user's browser. The engine is served as immutable, under its
package version; the extensions revalidate, so a new pin served at the same path is picked up.
SQL that needs another extension fails, and DuckDB's own advice (`INSTALL spatial; LOAD spatial;`)
gets a line saying which extensions the view has and that it reaches only its own site.

## The data layer

`src/data/` is what every tool that touches the lake runs on. A tool's `run` gets it as
`context.lake`; nothing else in a tool talks to DuckDB, OPFS or the worker.

```
 the view (page)                          data worker (one per view)
 ┌────────────────────────┐   ToWorker    ┌──────────────────────────────────────────────┐
 │ client.ts: openLake()  │ ────────────▶ │ worker/worker.ts: boot                       │
 │  query, save, rows     │  {id, request}│  duckdb-wasm blocking build, one connection  │
 │  status                │               │  LOAD httpfs ducklake parquet json icu       │
 │                        │ ◀──────────── │  ATTACH <site>lake/ READ_ONLY                │
 │  files, open, write,   │  FromWorker   │ worker/serve.ts: queue, results, save, drop  │
 │  remove: OPFS, on the  │ reply · step  │ engine.ts: execute, Kept, decode, copySql    │
 │  page itself           │ · progress    │  OPFS duckdata/workers/<id>/ for kept rows   │
 └────────────────────────┘               └──────────────────────────────────────────────┘
            └──────────── OPFS duckdata/files/<name>, shared by every view ───────┘
```

| File               | What it is                                                                                                                        |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------- |
| `protocol.ts`      | The zod schemas both sides parse every message with, the wire form of DuckDB's values, where saved files live, and `valueText`    |
| `engine.ts`        | The DuckDB work, written against duckdb-wasm's bindings interface only, so the Node tests run it on the same engine               |
| `worker/serve.ts`  | What the worker does with each request, given a booted engine and storage: the queue, kept results, saves, drops                  |
| `worker/worker.ts` | The Web Worker's entry: boot from the site, OPFS as storage. Its own `tsconfig.json`, for the worker's globals                    |
| `client.ts`        | What tools call: `openLake(site)`, one per page, its worker started by the first query; saved files handled on the page; `scoped` |

**Why a worker of its own, with the blocking build.** DuckDB runs on the worker's thread, so the
page never waits on a query, and the worker keeps a result's rows in OPFS through synchronous
access handles, which exist only in a worker. duckdb-wasm's async build would put DuckDB in a
worker of its own, behind its own protocol, with this layer's results on the other side of a
second hop; the blocking build in this worker is dd-console's arrangement, and it lets one module
own the engine and the results. Its HTTP reads are synchronous XHR, which a worker may make.

**Why saved files are handled on the page.** Listing, opening, writing and deleting a saved file
need no DuckDB, and the page has OPFS's async API and Web Locks itself. Done in the worker, they
would wait for the engine to start (an 8.5 MB download) and then behind any query on its one
connection. The worker only needs to know the files exist, which it reads from the directory
before each query.

### The protocol

Every request is `{id, request}` and is answered once by a reply with its id: `{ok: true, value}`
whose `value` is what that kind answers (`Replies`), or `{ok: false, failure}`. Two other messages
come unasked: `step` (how far start-up has got, for a view to show) and `progress` (DuckDB's own
estimate, 0 to 100, of how far a running query or save has got, at most four times a second).

| Request                       | Answer                 | What it is for                                                                 |
| ----------------------------- | ---------------------- | ------------------------------------------------------------------------------ |
| `start {site}`                | `{version}`            | The first message. Every other request waits for it                            |
| `query {sql}`                 | `{columns}`            | Run SQL. Answered once DuckDB has the columns; its rows go on being stored     |
| `read {query, offset, limit}` | `{rows, stored, done}` | A page of a query's rows, waiting until they are stored or the query has ended |
| `save {from, name}`           | `{file, rows}`         | Write `name.parquet`, `.csv` or `.json`: from SQL, or from a kept query's rows |
| `drop {request}`              | whether there was any  | Stop a query or save, waiting or running, and free a query's rows              |

The worker's handlers are one object typed by kind (`{[K in Kind]: (request: RequestOf<K>) =>
Promise<Replies[K]>}`), and the client looks a reply's schema up by the request's kind, so neither
end can answer or expect another kind's reply and still type-check.

What each field is there for, and what was left out:

- **SQL is text, with no parameters.** The agent's SQL is text, and duckdb-wasm binds parameters
  only for prepared statements, which run outside the pending-query loop where a cancel lands
  while DuckDB works. A tool that puts names into SQL uses the client's `sql` template, which
  quotes each value as a DuckDB literal:
  ``sql`from duckdb_tables() where schema_name = ${name}` ``.
- **Where a result goes is the kind, not a field.** `query` keeps the rows for paging; `save`
  writes them to a file. A `save` names its format by its extension, as DuckDB's `COPY` does,
  rather than by a second field that could disagree with the name.
- **A save's `from` is SQL or a query.** A string is one query, run straight into the file. A
  number is a kept query's id: its rows, stored already or still coming, go into the file without
  the SQL running again, so a tool that answered with a result's first page can save the rest of
  it without paying for the scan twice (the review's case: a 63 s lake scan, 1,306 relay
  requests). The save takes the query over: it waits for the last row, the query can no longer be
  read or dropped by its own id, and dropping the save stops both. The rows pass through a table in
  DuckDB's memory, chunk by chunk (`insertArrowFromIPCStream`), which `COPY` then writes; a result
  bigger than DuckDB's 2 GB fails with DuckDB's Out of Memory error, and SQL run into the file is
  the way round it. Measured in headless Chromium: the 33,152 rows of `ces.annual` kept, their
  first page read, then saved as Parquet and read back by name.
- **A query is answered with its columns, not its count.** The rows are stored as DuckDB streams
  them, and `read` waits only for the rows it asks for. So the first page of a big result comes
  back at once (measured: 11 ms for the first rows of a 300,000,000-row `range`), well inside an
  app tool's 45 s, instead of after every row is stored. A page is short only at the end, and
  `done` says whether the end has come; then `stored` is the whole count. `rows()` reads in pages
  of `ROWS_PAGE` (10,000) to the end, so no one message carries a whole result.
- **No result is ever cut short.** A query keeps every row: the Arrow IPC stream DuckDB produces,
  chunk by chunk, in an OPFS file of the worker's scratch, with the byte offset and first row of
  each chunk. `read` decodes only the chunks a page covers, so the last page of a million rows
  costs what the first does (measured: 1,000,000 rows of three columns kept in 0.2 s, any page
  read in milliseconds). A query's id is its request's id, so the page needs no other handle.
- **One `drop` for cancel and release.** Stopping a query and freeing its rows are the same act
  to the worker: a query still running is stopped, a finished one's rows are freed, and a query
  or save still waiting its turn never runs. The client sends it when a call's signal fires and
  from `Result.release()`.
- **Several statements** run in order and the last one's result is kept, as DuckDB returns it. A
  `save` takes one query, which goes into `COPY (…) TO`; its trailing semicolons and comments are
  dropped first, found with DuckDB's own tokenizer so that a `;` or `--` inside a string stays.
- **Failures** carry a kind and the cause's own words: `sql` (DuckDB's message verbatim, with its
  `Binder Error:` prefix and caret lines; a parser error, which duckdb-wasm reports as JSON from
  this call, is rewritten to read the same), `cancelled`, `storage`, `missing` (no such query or
  file), `engine` (DuckDB could not start, or trapped), `request` (a request the schemas refuse,
  such as a file name with a path in it) and `internal` (the layer's own fault: an Arrow layout it
  does not read, a bug). Only what a DuckDB call throws is `sql` (`duck` in `engine.ts` wraps each
  call), so the agent is never told to fix SQL that was not at fault. A query that fails after its
  columns came back fails every later `read` the same way.
- **Nothing is invented.** No field holds a sentinel for "none" or "unknown": a missing version
  or row count from DuckDB, or an Arrow layout the reader does not know, is a failure.
- **Messages are parsed on both sides.** Checking a page of rows costs about 0.4 µs a value
  (188 ms for 100,000 rows of five columns, in Node). duckdb-wasm's own progress messages are
  not posted: the worker takes its runtime's progress hook for `progress`.

### Values

A value crosses as something structured clone carries and nothing rounds (`Value` in
`protocol.ts`): `null`, `boolean`, `number` (TINYINT to INTEGER and their unsigned forms, FLOAT,
DOUBLE, NaN and the infinities included), `bigint` (BIGINT, UBIGINT, HUGEINT, any DECIMAL of scale
0), `string` (VARCHAR, UUID, JSON, ENUM; a DECIMAL with a scale as its exact digits, `"-123.45"`;
DATE as `2024-02-29`; every TIMESTAMP as ISO 8601 ending in `Z`, `2024-01-02T03:04:05.123456Z`;
TIME as `12:34:56.789`; INTERVAL as `1 year 2 months 3 days 04:05:06.7`), `Uint8Array` (BLOB,
copied out of Arrow's buffer so a clone carries only its bytes), arrays (LIST, ARRAY, and MAP as
`[key, value]` pairs) and objects (STRUCT). A UNION is its member's value.

Each choice keeps the value exact and leaves the conversion to whoever knows what it wants:
`valueText` writes values for an agent, and a chart turns `bigint` and decimal strings into
numbers with `Number()` and timestamps into dates with `new Date()`. Every timestamp ends in `Z`
because the engine runs with `TimeZone = 'UTC'`: a naive TIMESTAMP's wall time is the UTC instant
DuckDB itself computes for it, `new Date()` reads either kind the same, and DuckDB reads the text
back as the same TIMESTAMP (checked in `engine.test.ts`). Without the `Z`, `new Date()` would read
a naive timestamp in the browser's own time zone.

Dates are computed from the day number in integers (Hinnant's `civil_from_days`), not through a
JS `Date`, which holds only ±100,000,000 days: DuckDB's DATE reaches 5,881,580 AD and its
TIMESTAMP 294,247 AD. Years past 9999 or before 0 are written expanded, as ISO 8601 allows:
`+5881580-07-10`, `+294247-01-10T04:00:54.775806Z`. Year 1 BC is `0000`. Infinite dates and
timestamps are `infinity` and `-infinity`. `new Date()` returns Invalid Date for these and for
years past 275,760, which is JavaScript's limit, not the value's.

A column is `{name, type}`, the type named as DuckDB names it (`DECIMAL(18,2)`,
`TIMESTAMP WITH TIME ZONE`, `STRUCT(a INTEGER, b BOOLEAN[])`), read from the result's Arrow
schema. Arrow cannot carry all of DuckDB's types, so some arrive as another, as dd-console found
too: UUID, JSON and ENUM are named VARCHAR; DECIMAL(38,0) is named HUGEINT; a UHUGEINT of 2^127 or
more arrives negative (DuckDB exports it as a signed 128-bit decimal); TIMETZ arrives as TIME
without its offset; BIT and BIGNUM arrive as their bytes. A cast to VARCHAR in the SQL shows any of
these exactly. Column names may repeat (`select 1 a, 2 a`); `rows()`, which keys rows by name,
refuses such a result and asks for aliases rather than drop a column.

### Files, OPFS and several views

```
duckdata/files/<name>          what save and write made; SQL reads each by its name
duckdata/workers/<worker id>/  one live worker's scratch: kept rows, saves in progress
```

- **Reading needs no lock.** Before each query the worker lists `files/` and registers each file
  with DuckDB under its name as a `File` snapshot (read through `FileReaderSync`), re-registering
  one whose size or time changed and dropping one that is gone. So a file another view saved is
  readable at once, globs work (`from '*.parquet'`), and no reader holds a file against a writer.
- **A file replaced under a running query fails it plainly.** The browser stops reading a
  snapshot once the file is replaced or deleted. DuckDB then reports `NotReadableError`, which
  the layer turns into a `storage` failure: "a saved file this query read was replaced or deleted
  by another view while it ran; run it again". Measured: one view summing 30,000,000 rows of
  `x.parquet` while a second saved `x.parquet` again; the next query read the new file.
- **Changing is one at a time per name, and whole.** A `save`, `write` or `remove` holds the Web
  Lock `duckdata/file/<name>`. A save's `COPY` writes into a file of the worker's scratch through
  a sync access handle registered with DuckDB, then moves it over the old file; a `write` goes
  through `createWritable`, which replaces the file when closed. A reader never sees half a file.
  `files()` reports the names whose lock is held anywhere in the origin as `changing`. A save takes
  its file's lock before it queues for the connection, so a save waiting for another view's
  write holds up none of this view's queries; it stops waiting when it is dropped, and fails
  `cancelled` (both checked in `serve.test.ts` with a stand-in lock).
- **Names have no length set by the layer.** OPFS refuses a name too long for it, as a `storage`
  failure in its own words.
- **Only saved files are listed.** While a write is open, Chromium lists its swap file,
  `<name>.crswap`, beside the file, and the new file itself at 0 bytes. The swap file's name is
  not a file name the layer takes, so neither `files()` nor the worker's registration sees it; the
  new file shows under `changing` until the write closes. Measured during a 400 MB write.
- **Scratch dies with its worker.** Each worker holds the lock `duckdata/worker/<id>` for its
  life and, at start, removes the scratch of every worker whose lock is gone.
- **Without OPFS** (a frame on an opaque origin, a browser that refuses it) the worker still runs:
  kept rows stay in its memory, a save fails `storage` with the reason, and so do the page's file
  calls. Checked in a `sandbox="allow-scripts"` frame, where Chromium offers neither
  `navigator.storage` nor `navigator.locks` (nor `crypto.randomUUID`, so the worker's id is made
  from `crypto.getRandomValues`). Claude's frames are not opaque (`allow-same-origin`,
  `instance-supersession.md`).

Checked in headless Chromium with two views of one origin: a save in one showed in the other's
list of files being written while it ran; the other then read all 30,000,000 rows of it; a glob
saw both views' files; and a third view, started after the first had closed, removed the first's
scratch.

### Start-up, and a host that refuses it

The page fetches the worker's bundle (979 kB, a classic script) from the site and starts it from a
`blob:` (see "One origin"); under `vp dev`, where the page is the site, it starts the module by
URL. The worker then fetches the engine gzipped (8.5 MB, 32 MiB inflated) and hands those bytes
to duckdb-wasm in place of the module URL it fetches, rather than a `blob:` URL a host's
`connect-src` might refuse. It loads the five extensions from the site, sets `TimeZone = 'UTC'`,
DuckDB's memory to 2 GB with no spilling (dd-console's measured settings: without them a big sort
spills into the worker's memory until the browser kills the tab), turns on DuckDB's progress
estimates, attaches the lake and opens OPFS. Measured through the local relay: 2.4 to 2.9 s from
`start` to ready, 10 lake requests.

A worker that fails to start, or whose DuckDB traps later, fails every request waiting on it and
is ended; the client's next query starts a new one, so a tool call can be retried in the same
view. A bundle the site does not serve is named with its status.

A refusal by the host's policy is named in the failure, whichever side meets it. Measured in
headless Chromium, with the policy as a page's `<meta>`:

| Policy                                                      | What the tool hears                                                                                                                                    |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Claude's measured one, the site declared                    | It runs                                                                                                                                                |
| Claude's, the site not in `connect-src`                     | `The data worker did not start: this host's sandbox policy refused <site>assets/worker-….js (connect-src).`                                            |
| `worker-src` without `blob:` (the MCP Apps specification's) | `… this host's sandbox policy refused blob (worker-src).`                                                                                              |
| `script-src` without `'unsafe-eval'`                        | `DuckDB could not start (engine): WebAssembly.instantiateStreaming(): … This host's sandbox policy refused eval (script-src), wasm-eval (script-src).` |

duckdb-wasm drops a failed compile without rejecting, so the worker ends the wait on the first
unhandled rejection; without that the last case would hang.

### Time

An app tool call has 45 seconds (`app-tools.md`); a server call's view has no limit, as its answer
goes out as model context whenever it is ready. What a call spends, measured through the local
relay from headless Chromium on a cold cache:

| Step                                                                                                                      | Time   | Lake requests |
| ------------------------------------------------------------------------------------------------------------------------- | ------ | ------------- |
| Start-up, to the lake attached                                                                                            | 2.5 s  | 10            |
| `duckdb_tables()` of the lake, the first catalog read                                                                     | 1.3 s  | 13            |
| `duckdb_columns()` after it                                                                                               | 0.06 s | 0             |
| `select year, sum(total_wages) from …qcew.county_quarterly where state_fips = '06' and ownership_code = '0' group by all` | 63 s   | 1,306         |

The last is the one to design around. Native DuckDB ran it in 7 s (above); in the browser every
range read is a synchronous request, one at a time, so a scan of many files is slow and can pass
45 s. The layer gives a tool what it needs to stay inside the limit rather than a limit of its
own: a `query` or `save` takes an `AbortSignal`, and the view hands every run one
(`ToolContext.signal`). For an app-tool call it fires 40 s in (`APP_TOOL_MS` less
`APP_TOOL_MARGIN_MS` in `main.ts`: the margin is the 4.4 s DuckDB has been measured to take to let
go of a cancelled scan, and the answer's way back) or when the host cancels the call
(`oncalltool`'s request signal). For the server call that opened the view, which has no limit, it
fires when the host cancels the tool (`ui/notifications/tool-cancelled`) or tears the view down.
Its reason is a `Stopped` error, and a run that throws once it has fired answers
`<name> was stopped: <reason>.` When the reason is the app tool's time, it is an `OutOfTime` (a
`Stopped` too), so a run can tell time running out from a cancel: `run_sql` then leaves its query
or save going in the view, where it lands in a saved file, and answers with where (its README).

- **The call rejects when the signal fires**, with a `cancelled` LakeError, whether the request
  was running or still waiting its turn, and the client sends `drop`. Measured under `vp dev`: a
  `select 1` queued behind a long query, with a 500 ms signal, rejected at 501 ms; the QCEW scan
  above with a 5,000 ms signal rejected at 5,001 ms.
- **DuckDB stops at its next step.** It cannot stop in the middle of a synchronous range read, so
  the connection is busy a little longer: the next query ran 248 ms and 537 ms after the scan's
  signal in two runs, and the review measured 4.4 s once. A tool that must answer within 45 s should
  leave its signal a few seconds' margin.
- **A save the tool stops waiting for, but does not drop, keeps running** in its view and shows
  to every view under `changing` until the file appears. A tool can therefore answer "still saving
  x.parquet" before its time is up, and a later call reads the file.
- **`progress` is DuckDB's estimate.** It climbs smoothly on local work (0 to 100 in steps of
  2 or 3 on a billion-row sum) and slowly on lake scans: 0 to 33 over 40 s of a county-quarterly
  scan, and 0 or 1 after 5 s of the filtered one above.

### What each tool takes from it

Each tool's own `README.md` (`src/tools/<slug>/README.md`) holds its contract and what is known
about building it on this layer: the catalog queries and their pitfalls for `show_tables` and
`show_columns`, the paging and saving of `run_sql`, and the runtime `build_chart` has to build.
`ls_docs` and `grep_docs` use nothing from it: netgrep stays on the page, as its work is streaming
fetches with a small regex engine between them, and in the DuckDB worker it would wait behind any
query on the one connection.

A view lives as long as its iframe, and every app-tool call goes to a view already open, so a
worker, its saved files and anything a run leaves behind outlast the call. The view therefore
gives each run a scoped Lake (`scoped` in `client.ts`) that releases every query result the run
did not when the call ends: a run that returns or throws past a result does not leave DuckDB
storing rows nobody will read on the view's one connection (the review measured a next query
waiting behind 30,000,000 such rows). A result saved with `Result.save` belongs to its save,
which outlives the call.

## The knowledge base

`ls_docs` and `grep_docs` present docs.mallard.fish as the markdown files behind it, at the paths
the repo has them under: `docs/README.md`, `docs/knowledge-base/bls/README.md`. The build serves
each file at `kb/<path>` (so `kb/docs/README.md`) and an index at `kb/index.json`. The tools load
the index with `loadKb(site)` (`src/kb/kb.ts`), choose files with `globMatcher` or `kbSelect`, and
read or grep each from `kbFileUrl(site, path)`. `src/kb/build.ts` makes both at build time.

**The index** is `{ files: [{ path, bytes, title, url }] }`, one entry per file, sorted by path,
checked with the zod schema `KbIndex` when the build writes it and again when the view loads it.
Each field is there for a tool:

- `path`: what `ls` prints and `rg` prefixes a line with, and the glob's subject. It is `docs/`
  and a path with no empty, `.` or `..` segment, ending `.md`.
- `bytes`: `ls -l`'s size.
- `title`: the file's first `# ` heading outside fenced code, as written (inline markdown kept, so
  it reads as grep shows the line), or its route when it has none. The site's own title can
  differ: Astro drops the inline markdown, and takes a setext heading too.
- `url`: the docs.mallard.fish page the file renders to, for the agent to cite.

Directories are not stored: they are the paths' prefixes, and `loadKb` adds them (`dirs`: `docs`,
`docs/dev`, …) so a glob can be tested against them. There is no field for a file's lines or a
hash, as no tool needs one. `path` is a branded zod type, so `kbFileUrl` only takes a checked path
and cannot be walked out of `kb/` with `..`. `loadKb` loads the index once per site for the life
of the page (it changes only with a deployment, and a new deployment's view is a new page), keeps
no failed load, and throws with the index's URL and what went wrong, which the tool's answer then
carries: a fetch that failed (with a hint that the view may be blocked from the site, the likeliest
cause in Claude's sandbox), a status, a body that is not JSON, or zod's account of a bad shape.

**Globs** (`globMatcher`) read as ripgrep's `-g` reads them, which is gitignore's rules through
the globset crate, tested against a file's or a directory's path. A glob with no `/` (but a
trailing one) matches a name at any depth: `README.md` selects every README, `*.md` every file.
Any other glob is the whole path from the top (`docs/dev/*.md`; a leading `/` is dropped), and a
trailing `/` matches only directories. Paths are the repo's, so a leading `./` anchors at the top as
`/` does (`./docs/dev`), and `.` is `docs`, as an agent types `rg x .`. Within that, `*` and `?` stay within a directory, `**` as a
whole segment crosses any number of them (a trailing `/**` takes the directory before it too, as
bash's globstar does, so `ls docs/**` lists `docs/` as bash's would; rg selects the same files
either way), `[a-z]` and `[!a-z]` are classes, `{a,b}` alternatives,
and `\` makes the next character literal; case matters. As rg 13 does, it refuses an unclosed `[`
or `{` and a nested `{`, and it refuses a leading `!`, which excludes in rg and means nothing as
the one glob a tool takes. The tests check its choices against what `rg -l -g` selects in docs/.

Both tools take "a path or glob under docs/", and what a directory it matches means is each
tool's own. `kbSelect` is the grep reading, as rg reads its path arguments: every file the glob
matches and every file under a directory it matches, so `docs/dev` searches that directory and
`docs/*` everything, as `rg x docs/*` does after the shell expands it. (`rg -g docs/dev` alone
selects nothing, which is no use to an agent.) `ls docs/*` matches `docs/README.md` and the
directories `docs/dev`, `docs/knowledge-base` and `docs/sourcing`, and lists each one's contents,
from `globMatcher` and `dirs`. A path that selects nothing is an answer that says so and names the
directories, not an empty search. Each tool's flags, output and the differences from GNU ls and rg
are in its own README (`src/tools/ls-kb/`, `src/tools/netgrep-kb/`); both are checked line for
line against the real programs over the repo's `docs/`.

**Faithful to the repo.** The files are the repo's `docs/` as they are: a line `grep_docs` prints
is that line in the repo, and the site test checks every served file byte for byte against the
repo. The docs site rewrites links on the way to HTML; nothing is rewritten here, because the
relative links read correctly where the paths are files. Of the 799 relative links in the docs
(2026-12-13), 775 point at another doc and resolve to a path in the index; 21 point out of `docs/`
at repo source (`incubator/*.sql`, `packages/dd_clean/...`), which the site renders as plain text
and the knowledge base does not hold; 3 point at directories with no README (`../sourcing/`,
`../knowledge-base/`), which the site cannot link to but `ls_docs` can list. So `docs/` was not
changed for this.

**Shared with the docs site, not copied from it.** Which files are docs (`DOCS_GLOB`: every `.md`
but `CLAUDE.md`, which instructs agents), where they are (`docsPath`), and the route and URL of
each (`routeOf`, `urlOf`) come from `apps/dd-docs/src/routes.ts`, which the build imports. The
build lists the files with tinyglobby and the same options as Astro's glob loader, so a dotfile
or a new exclusion is left out of both, and a page's `url` cannot drift from where the site puts
it. Checked against the live site (2026-12-13): 77 of the 88 URLs answer 200; the other 11 (the
Fannie Mae, CFPB, FHFA, LAUS and Call Report docs) answer 404 because docs.mallard.fish was last
deployed before they were merged, not because the route is wrong. The two sites deploy
separately, so `just publish-mcp main` runs `publish-docs` first: production never cites a page
the docs site does not have yet.

Considered and rejected: having the Astro site publish `.md` beside its HTML and serving that
through the MCP site. Astro would publish the same bytes it reads, while dd-mcp's build would come
to depend on the docs site's build, and docs.mallard.fish is another origin, so its files would
have to be copied in anyway or relayed by the function, at one Workers request each (above, under
"The cost"). Serving one bundle of every file was also rejected: netgrep greps one URL per call,
streaming, and one URL per file keeps a grep of one directory to that directory's files.

**Cost and size.** 88 files, 2.9 MB in all, the largest 258 kB; the longest line is 3,395 bytes.
netgrep keeps at most 64 KiB of a line it has not seen the end of, and past that its line numbers
drift (measured: a 69,633-byte line served in 4 kB chunks moved every later line number by one, and
a 200,000-byte line by 32). So the build refuses a doc with a line over `KB_LINE_BYTES` (64 KiB),
naming the file and line, rather than let `grep_docs` print wrong numbers; this protects netgrep's
limit and caps nothing that exists. `kb/` is static, so its requests are
not function invocations and spend none of the daily quota. A view's first grep of `docs/` is 89
requests (the index and each file, revalidated, as `kb/` is `no-cache`); after that the view
reads each file it has checked from the browser's cache, so a repeat search fetches nothing
(`grep_docs`'s README has the measurements). Pages serves the files as
`text/markdown; charset=utf-8`.

## netgrep

[netgrep](https://github.com/dgopsq/netgrep) (`@netgrep/netgrep` 0.6.0) streams a URL's response
through ripgrep's own regex engine (the `regex` crate, compiled to WebAssembly) and yields each
matching line, with its line number, as soon as it arrives. Patterns are ripgrep's, with ripgrep's
smart case. It runs wherever `fetch` streams a body: the browser, Node and Workers. It searches one
URL per call and has no directory walk, so `grep_docs` loads `kb/index.json` and greps each file a
glob selects. It is the real thing, so it is used as is; the alternatives (ripgrep compiled to WASI,
or a JS regex) are either heavier to bundle or not ripgrep's syntax.

Its regex dialect is rg 14's, not rg 13's. Of 45 patterns compared over one doc (2026-12-13), 31
matched the same lines in netgrep, rg 13.0.0 and rg 14.1.1; the 6 that rg 13 refuses or reads
otherwise (`\<`, `\b{start}`, `\b{end}`, `(?<name>…)`, `\A`, `\z`) netgrep reads as rg 14 does;
and the 8 all three refuse, netgrep refuses with rg 14's message. So `grep_docs`'s tests compare
with rg 14 where `RG` names one, and under rg 13 skip only what rg 13 cannot read.

netgrep cuts each yielded line at `maxLineBytes`, 4096 by default, without saying so; `grep_docs`
passes `KB_LINE_BYTES`, which the build guarantees no line exceeds, so nothing is cut. Vite bundles
its wasm (1.17 MB, 500 kB gzipped) into `assets/`. Importing netgrep starts that download, so
`grep_docs` imports it on its first search, into a chunk of its own: the view of any other tool
never fetches it (checked in Chromium: `ls_docs`'s view loads no wasm). In Node it loads its wasm
from disk, so `src/tools/netgrep-kb/netgrep.test.ts` runs it without a browser. `grep_docs` runs it
on the page, not in a worker: a search of all 88 docs is 31 to 58 ms on an open view in Chromium,
in short synchronous passes between awaits, and the DuckDB worker would make a grep wait behind
queries. netgrep has no flags of its own beyond smart case; `grep_docs` builds rg's `-F`, `-w`, `-s` and
`-i` into the pattern, reads context lines from the file itself, and cannot offer `-U` (its engine
refuses a pattern that matches `\n`). netgrep searches whatever body a fetch returns and checks no
status, so `grep_docs` compares the bytes it read with the file's size in the index and refuses a
file that differs (a 404 page, or a file published again since the view loaded the index). netgrep 0.6.0 was
published naming its engine package as `workspace:*`, so `pnpm-workspace.yaml` overrides that to
0.6.0, which was released with it.

## For tool authors

### Adding a tool

A tool is one directory, `src/tools/<slug>/`, and nothing outside it is edited to add one: the
build finds `tool.ts` files by directory (`vite.config.ts`; plain files under `src/tools/` are
ignored), the view finds `view.ts` files with `import.meta.glob` (`src/view/tools.ts`), vitest runs
every `src/**/*.test.ts`, and the unit tests check that every directory has both files and that
names are unique. The directory holds:

- `tool.ts`: `export default defineTool({ name, title, description, input, annotations })`
  (`src/tool.ts`). Nothing in it may import the DOM or Svelte, as the function is built from it.
  - `name`: what the agent calls, `[a-z][a-z0-9_]*`, unique.
  - `title`: what Claude's approval prompt shows.
  - `description`: its first line stands alone in 200 characters (Claude lists a view's tools by
    that line); the build fails a longer one. The server's form adds one clause about the view.
  - `input`: a `z.strictObject`, the source of the JSON Schema both lists show and of the check of
    every call, on the server and in the view. Reuse the shared schemas where a field is theirs
    (`SqlOrFile`, `SaveName` from `src/data/protocol.ts`; `LakePath`, `ColumnGlob` from
    `src/catalog/path.ts`), so the checks cannot disagree, and keep to "The tools' contract". Describe each
    field (`.describe`), give defaults where there is an obvious one, and add no field the run
    does not read.
  - `annotations`: `{ readOnlyHint }`.
- `view.ts`: `export default implementTool(definition, { run, View })` (`src/view/tool.ts`).
  `run(input, context)` returns `{ text, shown }`: `text` is what the agent reads, `shown` what
  `View` draws. A run that throws answers `<name> failed:` and the error's message, never an error
  result (above); one that throws after its signal fired answers `<name> was stopped: <reason>.`
- `View.svelte`: takes `{ shown }`, and `input` and `openLink` (a link opened through the host)
  if it wants them. The Shell (`src/view/Shell.svelte`)
  frames it with the tool's title and arguments, and draws "Running…" with the data layer's
  start-up step and the run's progress until the answer comes.
- its tests, `*.test.ts`, run by `vp test` in Node (below).
- `README.md`: the tool's contract and what is known about building it. Each tool's stream keeps
  its own, so this file need not change for one tool's details.

What a run is given, `ToolContext`:

| Field      | What it is                                                                                                                                                         |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `site`     | The site's URL, ending in `/`: `kb/`, `duckdb/` and `lake/` are under it                                                                                           |
| `lake`     | The data layer, scoped to this call: query results the run leaves are released when it ends                                                                        |
| `signal`   | Fires with a `Stopped` reason when the run must stop (an app tool's 40 s, the host's cancel, teardown). Pass it to every query and save that answers this call     |
| `progress` | `(percent) => void`: how far the run has got, drawn by the Shell. Pass it as `Run.progress` and DuckDB's own estimate is drawn                                     |
| `host`     | The ext-apps `App` the view is connected to, for a tool that talks to the host beyond its answer; `undefined` where the page runs alone (`vp dev`, the Node tests) |

An answer's `text` reaches the agent only up to `ANSWER_CHARS` (100,000, `src/answer.ts`):
Claude drops the rest of an app tool's result without saying so. A tool whose answer can be
longer says where the rest is (a saved file and how to page it, or an offset to call again with)
rather than cutting it. A failure's text says what to change, as the agent fixes a query or a
pattern from it.

### What the data layer offers

`context.lake` (`src/data/client.ts`; the protocol and its reasons are in "The data layer"):

| Call                         | What it does                                                                                                                          |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `query(sql, run?)`           | Runs SQL against `lake` (attached read-only) and the saved files; resolves with `{columns}` as soon as DuckDB has them, as a `Result` |
| `Result.read(offset, limit)` | A page `{rows, stored, done}`, waiting for rows not stored yet; every row is kept (OPFS), none is cut                                 |
| `Result.save(name, run?)`    | Writes all of the result's rows into a saved file without running the SQL again; takes the query over                                 |
| `Result.release()`           | Stops the query and frees its rows (done for the run when the call ends)                                                              |
| `save(sql, name, run?)`      | Runs one query straight into `name.parquet`, `.csv` or `.json`, replacing any file of that name                                       |
| `rows(sql, zodRow, run?)`    | Every row as an object by column name, each parsed by the tool's own zod schema: for catalog reads and small results                  |
| `files()`                    | The saved files, and the names any view of the conversation is changing now                                                           |
| `open`, `write`, `remove`    | A saved file as a `File`; bytes the page made saved under a name (a chart's SVG); a delete                                            |
| `status`                     | A store of the worker's start-up, which the Shell draws                                                                               |
| ``sql`… ${value} …` ``       | SQL with values quoted as DuckDB literals (lists too), never identifiers                                                              |

`run` is `{ signal?, progress? }`. Failures are `LakeError`s with a `kind` (`sql`, `cancelled`,
`storage`, `missing`, `engine`, `request`, `internal`) and the cause's own words. Values arrive
exact (`bigint`, decimal strings, ISO timestamps ending in `Z`): `valueText` writes one for the
agent, and a chart converts by `result.columns`. Saved files live in OPFS and are shared by the
conversation's views; SQL reads one by name (`from 'name.parquet'`).

### What the knowledge base offers

`src/kb/kb.ts`, with no DOM or Node, so a view, the build and the tests share it (details in "The
knowledge base"): `loadKb(site)` loads `kb/index.json` once per page as `{ files, dirs }`, each file
`{ path, bytes, title, url }` with `path` as the repo has it (`docs/dev/ARCHITECTURE.md`) and `url`
the docs.mallard.fish page it renders to; `kbFileUrl(site, path)` is where its bytes are;
`globMatcher(glob)(path, "file" | "dir")` reads a glob as `rg -g` does; `kbSelect(kb, path)` is
grep's reading of a path or glob (every file under a directory it matches); `KB_LINE_BYTES` is the
longest line the build lets through, which netgrep must be told. None of it needs DuckDB.

### What the tests offer

Unit tests run in Node under `vp test` with no browser; `src/test/fixtures.ts` gives a tool's
tests what the view gives its run:

- `toolContext({ lake?, stop? })`: a whole `ToolContext`. `site` is `servedSite()`; `lake` a
  `nodeLake` with the published lake attached (unless `lake: false`, which needs no network);
  `signal` fires if the test aborts `stop`; `progress` records into `percents`; no host. A tool's
  test is then `await tool.call(args, await toolContext())` with `view.ts`'s default export.
- `nextCalls(text)`: every `Next:` line of an answer as `{ tool, args }`, each checked as the agent
  would send it (its own line, a real tool, arguments that tool's input takes). Pass every answer
  a tool's tests get through it.
- `servedSite()`: the site served from the test's own process on a free port: the real function
  (`/mcp`, the `lake/` relay) in front of the files a build serves (`src/files.ts`: `kb/`, DuckDB's
  engine and pinned extensions). For readers that wait asynchronously: `fetch`, netgrep, the MCP
  client.
- `nodeLake(boot?)`: a Lake as the view makes one, whose worker is the real request handling
  (`serve.ts`) on the Node build of the same duckdb-wasm, each message structured-cloned as
  `postMessage` would. `nodeBoot({ lake, files })` boots it as the browser worker does (UTC,
  progress on, the five pinned extensions, the lake attached as `lake`), with saved files in a
  temporary directory that SQL reads by name; Lakes given one directory share it, as a
  conversation's views do. It reads the catalog from a copy kept in
  `node_modules/.cache/dd-mcp/lake` by its ETag: it cannot attach the catalog read-only, from a
  URL or a file ("database does not exist"), and attaches a writable copy. **It cannot read the
  lake's data files.** duckdb-wasm's Node runtime reads only local files, and answers every HTTP
  URL as a failed HEAD, "HTTP 404 Not Found", whether the lake, the site's `lake/` relay or any
  other host (measured 2026-12-13 against files that answer 200 to curl). So the unit tests reach
  what DuckLake answers from its catalog (tables, columns, comments, `count(*)`) and SQL that reads
  no lake data; a query that scans a lake table is checked only in a browser (build_chart's specs
  read `ces.annual`) or with native DuckDB through the relay. The page's own file calls (`files`,
  `open`, `write`, `remove`) need OPFS and fail `storage` in Node.

A first test against the lake takes about 3 s (the catalog cached); `src/test/fixtures.test.ts`
checks the fixtures themselves.

The tools by directory; each one's details are in its own `README.md`:

| Slug           | Name           |
| -------------- | -------------- |
| `show-tables`  | `show_tables`  |
| `show-columns` | `show_columns` |
| `ls-kb`        | `ls_docs`      |
| `netgrep-kb`   | `grep_docs`    |
| `run-sql`      | `run_sql`      |
| `build-chart`  | `build_chart`  |

## Running and testing

From the repo root:

```sh
just mcp-dev [port]           # build for http://localhost:<port>/ (8788) and serve it under wrangler; /mcp is the endpoint
just mcp-test                 # unit tests in Node: the function's protocol over every tool, the tool directories, the knowledge base, netgrep, the data layer
just mcp-site [url]           # a served site, with the official MCP client (both eras) and plain HTTP; no URL builds and serves one
just mcp-e2e                  # Playwright: the view in Claude's frame (build-chart's stream only)
just publish-mcp [branch]     # build for the branch's Pages URL and deploy it there; main is production
pnpm exec vp run dd-mcp#dev   # the view alone, with reload and the lake relayed: ?tool=<name>&args=<JSON> runs a tool with no host
pnpm exec vp run dd-mcp#check # svelte-check, eslint, oxfmt
```

`just mcp-site` takes its port from `DD_MCP_PORT` (8790), and Playwright from `DD_MCP_E2E_PORT`
(8845), each with wrangler's inspector on the next port, so worktrees side by side do not collide.
Every wrangler run starts in `apps/dd-mcp`, so it reads `wrangler.jsonc` and the function runs on
the same compatibility date (2026-12-01) in dev, in the tests and deployed. `grep_docs`'s tests
compare with the rg that `RG` names (default `rg` on the PATH); netgrep reads patterns as rg 14
does, so with rg 13 the comparisons in rg-14-only syntax are skipped.

Playwright is slow, so only the build-chart stream writes and runs it. Its harness
(`tests/e2e/claude.ts`) serves `dist/` behind the real function in wrangler, answers Claude's
host page and the view's sandbox page itself (three origins, all loopback), frames the view in an
iframe sandboxed as Claude's under Claude's measured policy (or, for a test, that policy without
the declared origins, or the MCP Apps specification's), and drives it with the official MCP client
and `AppBridge`. `playwright.config.ts` runs `tests/e2e/*.spec.ts` and
`src/tools/build-chart/*.e2e.ts` only. Chromium runs with Local Network Access checks off
(`playwright.config.ts`): the host and view pages are answered by Playwright, so Chromium gives
them no address and treats them as public, and would refuse every request they make to the
loopback site; in Claude both ends are public. A view the host's policy keeps from starting never
initializes, so `open()` waits for either its initialization or its inline refusal note. Its host
offers `downloadFile`, as Claude does, and records what a view asks it to download. All specs
pass: `tests/e2e/view.spec.ts` (3) and build_chart's (13), on 2026-12-13. On the tree with all
five tool streams merged, build_chart's 13 pass again. The specs have not been run since the
tools were given one contract, so their pinned wording (the model-context heading, build_chart's
failure and SVG lines) is unverified. On the tree as deployed to the preview, the 265 unit tests
pass (252, and 13 of grep_docs's comparisons skipped under rg 13; all 91 of grep_docs's pass with
`RG` naming rg 14.1.1), as do the 4 site tests, locally and against the preview.

**Testing the data layer.** Two suites run in Node, on the Node build of the same duckdb-wasm:

- `src/data/engine.test.ts`: every type's wire value and name (dates checked against DuckDB's own
  text for every 997th day of years 1 to 9999, and the extremes), pages across chunks and pages
  that wait for rows still coming, cancelling while DuckDB runs and while rows stream, DuckDB's
  messages verbatim and which failures are DuckDB's, the `COPY` a save runs, and the protocol's
  checks.
- `src/data/serve.test.ts`: the client and the worker's request handling together, through
  `nodeLake` (above). It covers paging to the end, `rows()` over several pages, failures, the first
  page of a still-running query, a queued request whose signal fires, a signal after the columns
  came back, DuckDB's progress, saves of SQL and of a kept result (and of one with no rows), a
  call's results released at its end, a save waiting for its file's lock while the view's queries
  run (and dropped as `cancelled`), and a worker that failed to start being replaced.

**What needs a browser** (the worker's boot from a `blob:`, OPFS, Web Locks across views, the lake
through the relay, a host's policy) had no test in the repository, as Playwright is left to the
build-chart stream. It was checked by hand in headless Chromium driven over the DevTools protocol,
through `vp dev` with the lake through the dev relay: on 2026-12-13 by the data layer's implementer
and reviewer (the measurements in "Time" and "Start-up"), and again here (a kept `ces.annual`
result saved as Parquet and read back by name, `files()`, the extension hint, the Shell drawn).
build_chart's specs (`src/tools/build-chart/chart.e2e.ts`) now cover part of this in the framed
view: the worker started from a `blob:` under Claude's measured policy (every spec with SQL), a
query of the lake through `lake/` (`ces.annual`), a page `write` to OPFS (an SVG too long for an
answer) and that file read back by name from SQL, and a host's cancel stopping a chart's own
running query so the next call is not held behind it (a local scan, not the lake). The checks
still to write as specs of the view
framed as Claude frames it:

1. The view names what a policy narrower than Claude's refuses (the table in "Start-up").
2. A signal stops a long scan of the lake within a second.
3. A save, a `Result.save` and a `remove` change OPFS; `files()` lists only saved files during a
   write (no `.crswap`), with the name under `changing`.
4. Two views of one origin: one sees the other's save in `changing`, then reads it by name; a
   third, started after the first closed, removes the first's scratch.
5. A saved file replaced under a running query fails it as `storage`, and the next query reads
   the new file.
6. Memory: one booted, attached worker's footprint after a catalog read and after a scan, and how
   many views Claude keeps mounted in a turn. Each view that touches the lake boots its own
   engine (32 MiB of wasm, a 2 GB memory limit); this has not been measured.

## Deploying

The Pages project is `duckdata-mcp` with `mcp.mallard.fish` as its hostname (`module "mcp"` in
`infra/main.tf`, ported from `dd-mcp-poc`). `just publish-mcp` deploys the checked-out branch: a
branch other than `main` is a preview at `https://<branch>.duckdata-mcp.pages.dev/`, and the
connector URL is that plus `mcp` (the recipe prints it). Each build is for one URL, because `base`
and the declared origin come from it.

**The preview is deployed; production is not (2026-12-13).** The project was created on its own,
without the custom domain or its DNS record, so nothing answers at `mcp.mallard.fish` yet and
`duckdata-mcp.pages.dev` has no production deployment:

```sh
pnpm exec tsc -p infra && tofu -chdir=infra apply -target=module.mcp.cloudflare_pages_project.this
just publish-mcp mcp-app                         # https://mcp-app.duckdata-mcp.pages.dev/
just mcp-site https://mcp-app.duckdata-mcp.pages.dev/
```

The connector URL to add in Claude is https://mcp-app.duckdata-mcp.pages.dev/mcp. Against the
deployed preview the site tests pass (4 of 4), and the official MCP client, with and without the
MCP Apps extension declared, initializes, lists the six tools, reads the resource (its CSP
declares the preview's origin alone), gets each tool's "running in the view" answer and a refusal
for an argument a tool does not take. The page names only files of the site; the built files'
other URLs are error-message links (svelte.dev, tailwindcss.com) and duckdb-wasm's
`getJsDelivrBundles`, which is bundled but never called. Production is `tofu -chdir=infra apply
-target=module.mcp` (the domain and DNS record) and then `just publish-mcp main`, for the user to
decide.

`just publish-mcp <branch>` refuses a branch other than the checked-out one, as it builds the
checked-out tree; production (`main`) also refuses a tree with uncommitted or untracked files.
Every deployment records the commit it was built from (`--commit-hash`); a preview may be dirty.

What could stop Claude reaching it: a `*.pages.dev` preview is outside the `mallard.fish` zone, so
the zone's WAF and bot rules do not apply to it, but Cloudflare Access on preview deployments is a
per-project setting to leave off. On `mcp.mallard.fish`, a bot or WAF rule of the zone could answer
Anthropic's servers with 403 before the function runs.

## What it does not do yet

- Show anything in Claude itself: neither this branch nor the POC has been seen in a conversation
- Elect one live view among several (`instance-supersession.md`), or gather sibling views'
  answers into one context update: see "What is not settled"
- Know what several mounted views cost: each that touches the lake boots its own engine, and
  neither one engine's memory nor how many views Claude keeps mounted has been measured
- Answer with anything but text: an image result would need `main.ts` to send other content
  blocks. build_chart's SVG is text; Claude gives the agent a text stand-in for an image block in
  an app tool's result (`app-tools.md`), so an image would not let it see its chart
