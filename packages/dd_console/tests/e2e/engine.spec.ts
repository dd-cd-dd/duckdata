// The query worker on its own, in a real browser, against the worktree lake: no UI, just
// tests/e2e/engine-harness.html driving src/worker/engine.ts and reading OPFS back.

import { mkdtempSync, rmSync, symlinkSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, type Page, test } from "@playwright/test";
import * as v from "valibot";
import { buildLake, serveLake } from "./lakes";

/** tests/e2e/strict-server.ts, started by playwright.config.ts: it answers 412 to a bad If-Match. */
const STRICT_LAKE = "http://127.0.0.1:8841/";

async function harness(page: Page, params: [string, string][]): Promise<string[]> {
  await page.goto(`/tests/e2e/engine-harness.html?${new URLSearchParams(params).toString()}`);
  await expect(page.locator("body")).toHaveAttribute("data-done", "yes", { timeout: 90_000 });
  return (await page.locator("#result").innerText()).trimEnd().split("\n");
}

const COUNT_SERIES = "select count(*) n from lake.raw.bls.oews.series";

test("boots, runs, caches, stores whole results and classifies against the dev server", async ({
  page,
}) => {
  const lines = await harness(page, [
    ["sql", COUNT_SERIES],
    ["sql", COUNT_SERIES],
    ["sql", "select * from nope"],
    ["sql", "select * from range(250000)"],
    ["sql", "select 7 x"],
    ["sql", "selec 1"],
    ["sql", "select 7 x"],
    ["sql", "select random() r"],
    ["sql", ""],
    ["sql", "create temp table t as select 1 x"],
    ["sql", "select * from t"],
    ["sql", "select * from t"],
  ]);
  const text = lines.join("\n");
  // R12: Vite's dev server sends ETag (weak) and Last-Modified, so the republish check is on.
  expect(lines[0]).toMatch(/^ready snapshot=\d+ republishCheck=on schemas=data,main,raw cache=0$/);
  expect(lines[1]).toMatch(/^fresh done rows=1 stored=1 .* cacheability=cacheable first=[1-9]/);
  expect(lines[2]).toMatch(/^cache done rows=1 /);
  expect(lines[2]?.split(" first=")[1]).toBe(lines[1]?.split(" first=")[1]);
  expect(text).toContain("fresh failed waiting engine: Catalog Error: Table with name nope");
  expect(text).toMatch(
    /fresh done rows=250000 stored=250000 bytes=(\d+)\/\1 cacheability=cacheable first=0/,
  );
  // Every row was stored and the stream ended cleanly, so the connection still works.
  const sevens = lines.filter((line) => line.endsWith("first=7"));
  expect(sevens.map((line) => line.split(" ")[0])).toEqual(["fresh", "cache"]);
  // A parser error ran nothing: its message is DuckDB's text form, and the cache stays on.
  expect(text).toContain(
    'fresh failed waiting engine: Parser Error: syntax error at or near "selec"\n\nLINE 1: selec 1',
  );
  expect(text).toMatch(
    /fresh done rows=1 .* cacheability=uncacheable-select\(volatile=random;outside=\) first=0\.\d+/,
  );
  expect(text).toContain("rejected empty-sql");
  expect(text).toMatch(/fresh done rows=1 .* cacheability=not-select first=1\n/);
  expect(lines.slice(-3)).toEqual([
    expect.stringMatching(/^fresh done rows=1 .* cacheability=cache-off first=1$/),
    expect.stringMatching(/^fresh done rows=1 .* cacheability=cache-off first=1$/),
    'end cache-off=1 "create temp table t as select 1 x"',
  ]);
});

test("TIMESTAMPTZ casts and arithmetic work as the first query of a fresh engine", async ({
  page,
}) => {
  // Every lake table has TIMESTAMPTZ columns; without ICU loaded at boot these fail with
  // "Unimplemented type for cast" or "No function matches" until some other query autoloads it.
  const lines = await harness(page, [
    [
      "sql",
      "select concat_ws(' | ', (max(dd_as_at_date) - min(dd_sourced_at)) is not null, " +
        "min(dd_sourced_at)::date is not null, date_trunc('day', min(dd_sourced_at)) is not null, " +
        "current_setting('TimeZone')) r from lake.raw.bls.oews.area",
    ],
  ]);
  expect(lines.slice(1)).toEqual([
    expect.stringMatching(/^fresh done rows=1 .* first=true \| true \| true \| UTC$/),
    "end cache-off=0",
  ]);
});

test("a GROUP BY too big for the memory limit fails with DuckDB's error, and the engine goes on", async ({
  page,
}) => {
  // 40M distinct 100-byte keys need well over 2 GB. With spilling on, the wasm build spilled to JS
  // memory with no cap and the tab grew to ~5 GB.
  const lines = await harness(page, [
    [
      "sql",
      "select count(*) from (select k, count(*) from (select i::varchar || repeat('x', 90) k " +
        "from range(40000000) t(i)) group by k having count(*) > 1)",
    ],
    ["sql", "select 42"],
  ]);
  // DuckDB's message runs over several lines, with its advice.
  expect(lines[1]).toMatch(/^fresh failed waiting engine: Out of Memory Error: /);
  expect(lines.join("\n")).toContain("max_temp_directory_size");
  expect(lines.slice(-2)).toEqual([
    expect.stringMatching(/^fresh done rows=1 .* first=42$/),
    "end cache-off=0",
  ]);
});

test("a Parser Error raised after earlier statements ran still turns the cache off", async ({
  page,
}) => {
  // The classifier's parser accepts this text, so `create` runs before query() raises a Parser
  // Error at run time: t9 exists in this engine only, so nothing may be cached after it.
  const lines = await harness(page, [
    ["sql", "create temp table t9 as select 99 x; select * from query('selec 1')"],
    ["sql", "select * from t9"],
  ]);
  expect(lines[1]).toMatch(/^fresh failed \w+ engine: Parser Error: /);
  // The error's own lines (LINE 1 and the caret) come before the next run's line.
  expect(lines.slice(-2)).toEqual([
    expect.stringMatching(/^fresh done rows=1 .* cacheability=cache-off first=99$/),
    'end cache-off=1 "create temp table t9 as select 99 x"',
  ]);
});

test("cancels a remote scan while it executes, and the engine keeps working", async ({ page }) => {
  const lines = await harness(page, [
    ["cancelFirstAfterMs", "2000"],
    ["sql", "select count(*) from (select distinct * from lake.raw.ffiec.hmda.lar)"],
    ["sql", "select 42"],
  ]);
  expect(lines.slice(1)).toEqual([
    "fresh cancelled waiting",
    expect.stringMatching(/^fresh done rows=1 .* first=42$/),
    "end cache-off=0",
  ]);
});

test("attaches and reads through a server that enforces If-Match (duckdb-wasm#2306)", async ({
  page,
}) => {
  const lines = await harness(page, [
    ["lake", STRICT_LAKE],
    ["sql", COUNT_SERIES],
  ]);
  expect(lines[0]).toMatch(/^ready snapshot=\d+ republishCheck=on /);
  expect(lines[1]).toMatch(/^fresh done rows=1 .* first=[1-9]/);
  const served = v.parse(
    v.array(
      v.object({
        method: v.string(),
        path: v.string(),
        ifMatch: v.array(v.string()),
        status: v.number(),
      }),
    ),
    await (await page.request.get(`${STRICT_LAKE}__requests`)).json(),
  );
  const conditional = served.filter((r) => r.path === "/catalog.duckdb" && r.ifMatch.length > 0);
  // httpfs really did send If-Match, unencoded, and the server accepted every request.
  expect(conditional.length).toBeGreaterThan(0);
  expect(
    conditional.flatMap((r) => r.ifMatch).filter((tag) => !/^"[0-9a-f]+-[0-9a-f]+"$/.test(tag)),
  ).toEqual([]);
  expect(served.filter((r) => r.status === 412)).toEqual([]);
});

test("classifies clock functions, generating functions, samples, EXPLAIN and comments in the browser", async ({
  page,
}) => {
  const lines = await harness(page, [
    ["sql", "select current_date d"],
    ["sql", "select current_date d"],
    ["sql", "select current_localtimestamp() t"],
    ["sql", "select upper('a') u, repeat('ab', 2) r"],
    ["sql", "select upper('a') u, repeat('ab', 2) r"],
    ["sql", "-- just a comment"],
    ["sql", "select count(*) n from range(1000000) t(i) using sample 10%"],
    ["sql", "select count(*) n from range(1000000) t(i) using sample 10%"],
    ["sql", "select count(*) n from range(1000) tablesample 50% (bernoulli, 42)"],
    ["sql", "select count(*) n from range(1000) tablesample 50% (bernoulli, 42)"],
    ["sql", "explain select 1"],
    ["sql", "-- why\nexplain analyze select count(*) from range(10)"],
  ]);
  // The clock is read on every run: never served from the cache.
  expect(lines.slice(1)).toEqual([
    expect.stringMatching(
      /^fresh done rows=1 .* cacheability=uncacheable-select\(volatile=current_date;outside=\) /,
    ),
    expect.stringMatching(
      /^fresh done rows=1 .* cacheability=uncacheable-select\(volatile=current_date;outside=\) /,
    ),
    expect.stringMatching(
      /^fresh done rows=1 .* cacheability=uncacheable-select\(volatile=current_localtimestamp;outside=\) /,
    ),
    // repeat() here is the string function, not the table function of the same name.
    expect.stringMatching(/^fresh done rows=1 .* cacheability=cacheable first=A$/),
    expect.stringMatching(/^cache done rows=1 .* cacheability=cacheable first=A$/),
    "rejected empty-sql",
    // A sample with no seed is drawn afresh every run; one with a seed is cached.
    expect.stringMatching(
      /^fresh done rows=1 .* cacheability=uncacheable-select\(volatile=sample \(no seed\);outside=\) /,
    ),
    expect.stringMatching(
      /^fresh done rows=1 .* cacheability=uncacheable-select\(volatile=sample \(no seed\);outside=\) /,
    ),
    expect.stringMatching(/^fresh done rows=1 .* cacheability=cacheable /),
    expect.stringMatching(/^cache done rows=1 .* cacheability=cacheable /),
    // EXPLAIN changes no session state: not cached, and the cache stays on.
    expect.stringMatching(/^fresh done rows=1 .* cacheability=explain /),
    expect.stringMatching(/^fresh done rows=1 .* cacheability=explain /),
    "end cache-off=0",
  ]);
});

test("names the statement that turned the cache off, not the editor's first line", async ({
  page,
}) => {
  const lines = await harness(page, [
    ["sql", "-- my notes about this query\nselect 1;\nset threads = 1;\nselect 2"],
  ]);
  expect(lines.slice(1)).toEqual([
    expect.stringMatching(/^fresh done rows=1 .* cacheability=not-select first=2$/),
    'end cache-off=1 "set threads = 1"',
  ]);
});

test("a lake rebuilt with the same snapshot ids never answers from the old lake's results", async ({
  page,
}) => {
  const root = mkdtempSync(join(tmpdir(), "dd-console-rebuilt-"));
  // Built one after the other by the same steps: snapshot ids 0 to 2 in both, but s.t holds 1 in
  // one and 2 in the other.
  buildLake(join(root, "a"), 1);
  buildLake(join(root, "b"), 2);
  const live = join(root, "live");
  symlinkSync("a", live);
  const server = await serveLake(live, 8842);
  try {
    const run: [string, string][] = [
      ["lake", server.url],
      ["sql", "select v from lake.s.t"],
    ];
    const first = await harness(page, run);
    expect(first[0]).toMatch(/^ready snapshot=2 /);
    expect(first[1]).toMatch(/^fresh done rows=1 .* first=1$/);
    unlinkSync(live);
    symlinkSync("b", live);
    // Same URL, same snapshot id, and lake A's result is still in this browser's cache.
    const second = await harness(page, run);
    expect(second[0]).toMatch(/^ready snapshot=2 .* cache=1$/);
    expect(second[1]).toMatch(/^fresh done rows=1 .* first=2$/);
  } finally {
    server.close();
    rmSync(root, { recursive: true, force: true });
  }
});
