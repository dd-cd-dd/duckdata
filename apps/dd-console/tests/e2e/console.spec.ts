// The whole console in a real browser against the worktree lake, through the UI only: one serial
// suite on one shared page, so the engine, its result cache and OPFS carry from test to test as
// they would for a person using it. A new browser context starts with an empty OPFS.
//
// Then tests that need a context of their own: failures a user hits at boot or mid-run, a
// multi-million-row lake query stored whole and paged, a republish, a restart and a second tab.

import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  mkdtempSync,
  rmSync,
  statSync,
  symlinkSync,
  unlinkSync,
  utimesSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { type BrowserContext, expect, type Locator, type Page, test } from "@playwright/test";
import * as v from "valibot";
import { QUERIES_PATH, runFile, RunManifestSchema } from "../../src/shared/protocol";
import { buildLake, REPO_ROOT, servedBy, serveLake } from "./lakes";

declare global {
  interface Window {
    /** Every distinct text the ENGINE and RUN lines have shown, oldest first (see watchLines). */
    e2eLines: { engine: string[]; run: string[] };
  }
}

const COUNT_SERIES = "select count(*) n from lake.raw.bls.oews.series";
/** RUN line texts of a run that has not finished yet. */
const BUSY = /^(Submitting|Running|Stopping)/;

/**
 * Record every text the ENGINE and RUN lines show, from before the app starts. A cached run can go
 * from "Submitting…" to "CACHED" faster than any poll, so waiting on the line alone could mistake
 * the previous run's result for this one's; the record shows that this run really happened.
 */
async function watchLines(context: BrowserContext): Promise<void> {
  await context.addInitScript(() => {
    const engine: string[] = [];
    const run: string[] = [];
    window.e2eLines = { engine, run };
    const lines: [string, string[]][] = [
      ["#engine-status > .text", engine],
      ["#run-status > .text", run],
    ];
    new MutationObserver(() => {
      for (const [selector, seen] of lines) {
        const text = document.querySelector(selector)?.textContent;
        if (text !== undefined && seen.at(-1) !== text) {
          seen.push(text);
        }
      }
    }).observe(document, { subtree: true, childList: true, characterData: true });
  });
}

/** The page's parts, by the ids and labels the app gives them. */
function ui(page: Page) {
  const tree = page.getByRole("navigation", { name: "Lake catalog" });
  const result = page.getByRole("region", { name: "Result" });
  return {
    engine: page.locator("#engine-status > .text"),
    run: page.locator("#run-status > .text"),
    runError: page.locator("#run-status > pre"),
    editor: page.getByRole("textbox", { name: "SQL editor" }),
    tree,
    /** A tree row by the fully qualified name its name button inserts, e.g. lake.raw.bls. */
    treeRow: (qualified: string): Locator =>
      tree.locator(".row").filter({ has: page.locator(`button[title="Insert ${qualified}"]`) }),
    badge: result.locator(".badge"),
    resultSql: result.locator(".head .sql"),
    firstCell: result.locator("tbody tr").first().locator("td:not(.rownum)").first(),
    footer: page.locator("#results-footer"),
    pageOf: page.locator("#results-page"),
    button: (name: string): Locator => page.getByRole("button", { name, exact: true }),
    cacheBar: page.locator("footer"),
  };
}

/**
 * Replace the editor's text the way a person would: select all, then type over it. Escape closes
 * the completion popup that typing opens, so it never covers the next click.
 */
async function setSql(page: Page, text: string): Promise<void> {
  await ui(page).editor.focus();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.press("Backspace");
  if (text !== "") {
    await page.keyboard.insertText(text);
  }
  await page.keyboard.press("Escape");
  await expect(ui(page).editor).toHaveText(text);
}

/** Start a run with `act` and return where its RUN line texts begin in the record. */
async function start(page: Page, act: () => Promise<void>): Promise<number> {
  const from = await page.evaluate(() => window.e2eLines.run.length);
  await act();
  return from;
}

/** Wait until the run started at `from` has shown "Submitting…" and then a final line; return it. */
async function settled(page: Page, from: number, timeout = 60_000): Promise<string> {
  let last = "";
  await expect
    .poll(
      async () => {
        const seen = await page.evaluate((n) => window.e2eLines.run.slice(n), from);
        last = seen.at(-1) ?? "";
        return seen.some((text) => text.startsWith("Submitting…")) && !BUSY.test(last);
      },
      { timeout, message: "the run never reached a final RUN line" },
    )
    .toBe(true);
  return last;
}

/** Type `sql` and press Ctrl/Cmd+Enter; return the final RUN line. */
async function runSql(page: Page, sql: string, timeout = 60_000): Promise<string> {
  await setSql(page, sql);
  return settled(
    page,
    await start(page, () => page.keyboard.press("ControlOrMeta+Enter")),
    timeout,
  );
}

/** Every run in OPFS, checked against the storage invariants of spec section 6. */
async function opfsReport(page: Page): Promise<{ problems: string[]; notReusable: string[] }> {
  const files = await page.evaluate(async (path) => {
    let dir = await navigator.storage.getDirectory();
    for (const name of path) {
      dir = await dir.getDirectoryHandle(name);
    }
    const found: { key: string; name: string; size: number; text: string }[] = [];
    for await (const keyDir of dir.values()) {
      if (keyDir instanceof FileSystemDirectoryHandle) {
        for await (const handle of keyDir.values()) {
          if (handle instanceof FileSystemFileHandle) {
            const file = await handle.getFile();
            const text = handle.name.endsWith(".json") ? await file.text() : "";
            found.push({ key: keyDir.name, name: handle.name, size: file.size, text });
          }
        }
      }
    }
    return found;
  }, QUERIES_PATH);
  const problems: string[] = [];
  const notReusable: string[] = [];
  const arrows = new Map<string, number>();
  const manifests = new Map<string, v.InferOutput<typeof RunManifestSchema>>();
  for (const file of files) {
    const kind = runFile(file.name);
    const id = `${file.key.slice(0, 12)}/${file.name}`;
    switch (kind.kind) {
      case "other":
        problems.push(`${id}: not a run file`);
        break;
      case "arrows":
        arrows.set(kind.runId, file.size);
        break;
      case "manifest": {
        const raw: unknown = JSON.parse(file.text);
        const parsed = v.safeParse(RunManifestSchema, raw);
        if (parsed.success) {
          manifests.set(kind.runId, parsed.output);
        } else {
          problems.push(`${id}: invalid manifest (${v.summarize(parsed.issues)})`);
        }
        break;
      }
    }
  }
  for (const [runId, size] of arrows) {
    const m = manifests.get(runId);
    if (m?.state !== "done") {
      problems.push(`${runId}.arrows: manifest is ${m === undefined ? "missing" : m.state}`);
    } else if (m.bytesStored !== size) {
      problems.push(
        `${runId}.arrows: ${String(size)} bytes, manifest says ${String(m.bytesStored)}`,
      );
    }
  }
  for (const [runId, m] of manifests) {
    if (m.state === "running") {
      problems.push(`${runId}: still running`);
    }
    if (m.state === "cancelled" && arrows.has(runId)) {
      problems.push(`${runId}: cancelled but kept its .arrows`);
    }
    if (m.state !== "done" || m.cacheability.kind !== "cacheable") {
      notReusable.push(`${runId}: ${m.state} ${m.state === "done" ? m.cacheability.kind : ""}`);
    }
  }
  // A cache hit only takes the newest copy; [Run fresh] removes the older ones.
  const reusableByKey = new Map<string, number>();
  for (const m of manifests.values()) {
    if (m.state === "done" && m.cacheability.kind === "cacheable") {
      reusableByKey.set(m.key, (reusableByKey.get(m.key) ?? 0) + 1);
    }
  }
  for (const [key, count] of reusableByKey) {
    if (count > 1) {
      problems.push(`${key.slice(0, 12)}: ${String(count)} reusable copies of one result`);
    }
  }
  return { problems, notReusable };
}

test.describe.serial("lake console", () => {
  let context: BrowserContext;
  let page: Page;
  /** Test 2's count, which later runs must reproduce. */
  let seriesCount = "";

  test.beforeAll(async ({ browser }) => {
    context = await browser.newContext();
    await watchLines(context);
    page = await context.newPage();
    await page.goto("/");
  });

  test.afterAll(async () => {
    await context.close();
  });

  test("1. boots and shows the lake's tree", async () => {
    const { engine, tree, treeRow } = ui(page);
    await expect(engine).toHaveText(
      /^Ready in [\d.]+ s · lake http:\/\/localhost:5173\/ · snapshot \d+ /,
      { timeout: 60_000 },
    );
    const engineSeen = await page.evaluate(() => window.e2eLines.engine);
    expect(engineSeen.some((text) => text.startsWith("Loading DuckDB engine"))).toBe(true);
    await expect(tree.locator('button[title="Insert lake.data"]')).toHaveText("data");
    await expect(tree.locator('button[title="Insert lake.raw"]')).toHaveText("raw");
    for (const name of ["lake.raw.bls", "lake.raw.bls.oews", "lake.raw.bls.oews.series"]) {
      await treeRow(name).getByRole("button", { expanded: false }).click();
    }
    await expect(tree.getByRole("button", { name: "series_id", exact: true })).toBeVisible();
  });

  test("2. tree clicks insert names; Ctrl+Enter runs the editor", async () => {
    const { editor, tree, run, badge, firstCell } = ui(page);
    await setSql(page, "");
    await tree.locator('button[title="Insert lake.raw.bls.oews.series"]').click();
    await expect(editor).toHaveText("lake.raw.bls.oews.series");
    // Inserted right after a token, a name gets a space instead of joining it.
    await setSql(page, "select * from t where i > 10");
    await tree.locator('button[title="Insert lake.raw"]').click();
    await expect(editor).toHaveText("select * from t where i > 10 lake.raw");

    expect(await runSql(page, COUNT_SERIES)).toMatch(/^Done · 1 row · /);
    await expect(run).toHaveText(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    seriesCount = await firstCell.innerText();
    expect(Number(seriesCount)).toBeGreaterThan(0);
  });

  test("3. the same SQL comes from the cache; [Run fresh] re-runs it", async () => {
    const { run, badge, firstCell, resultSql } = ui(page);
    expect(await runSql(page, COUNT_SERIES)).toMatch(/^CACHED \(not re-run\) · stored /);
    await expect(badge).toHaveText("CACHED");
    await expect(firstCell).toHaveText(seriesCount);

    // [Run fresh] sits on the cached result's line, so it re-runs that result's SQL, even after
    // the editor changed.
    await setSql(page, "select 'second' as which");
    await expect(page.getByText("· editor changed since this run")).toBeVisible();
    const from = await start(page, () => page.getByRole("button", { name: "Run fresh" }).click());
    expect(await settled(page, from)).toMatch(/^Done · 1 row · /);
    await expect(run).toHaveText(/^Done · /);
    await expect(badge).toHaveText("FRESH");
    await expect(resultSql).toHaveText(`· SQL: ${COUNT_SERIES}`);
    await expect(firstCell).toHaveText(seriesCount);
  });

  test("4. a DuckDB error is shown verbatim, caret and all", async () => {
    const { run, runError } = ui(page);
    expect(await runSql(page, "select * from nope")).toBe("Failed: Catalog Error");
    await expect(run).toHaveText("Failed: Catalog Error");
    await expect(runError).toContainText("LINE 1:");
    await expect(runError).toContainText("^");
    // DuckDB gives no LINE for a later statement, so the RUN line says there were several.
    expect(await runSql(page, "select 1; select * from nope; select 3")).toBe(
      "Failed: Catalog Error (in a run of 3 statements; any before the failing one may already " +
        "have run)",
    );
  });

  test("5. a big result is stored whole and paged a page at a time", async () => {
    const { footer, pageOf, button, firstCell } = ui(page);
    expect(await runSql(page, "select * from range(250000)")).toMatch(/^Done · 250,000 rows · /);
    await expect(footer).toHaveText(/^Rows 1–1,000 of 250,000 · read in [\d.]+ s$/);
    await expect(pageOf).toHaveText("page 1 of 250");
    // Which rows are shown, and the pager, are on screen without scrolling (1280x720).
    await expect(footer).toBeInViewport();
    await expect(button("Last")).toBeInViewport();
    await expect(firstCell).toHaveText("0");
    await button("Next").click();
    await expect(footer).toHaveText(/^Rows 1,001–2,000 of 250,000 · read in /);
    await expect(firstCell).toHaveText("1000");
    await button("Last").click();
    await expect(footer).toHaveText(/^Rows 249,001–250,000 of 250,000 · read in /);
    await expect(pageOf).toHaveText("page 250 of 250");
    await expect(firstCell).toHaveText("249000");
    await expect(button("Next")).toBeDisabled();
    await button("Prev").click();
    await expect(footer).toHaveText(/^Rows 248,001–249,000 of 250,000 · read in /);
    await button("First").click();
    await expect(footer).toHaveText(/^Rows 1–1,000 of 250,000 · read in /);
    await expect(button("Prev")).toBeDisabled();
  });

  test("6. a remote scan can be cancelled while it executes", async () => {
    const { run } = ui(page);
    await setSql(page, "select count(*) from (select distinct * from lake.raw.ffiec.hmda.lar)");
    const from = await start(page, () => page.keyboard.press("ControlOrMeta+Enter"));
    await expect(run).toHaveText(/^Running · waiting for the first rows · /, { timeout: 30_000 });
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    expect(await settled(page, from, 10_000)).toBe(
      "Cancelled while waiting for the first rows (no result kept)",
    );

    expect(await runSql(page, "select 42")).toMatch(/^Done · 1 row · /);
  });

  test("7. a statement that is not a SELECT turns the cache off", async () => {
    const { engine, badge, firstCell, run } = ui(page);
    const created = await runSql(page, "create temp table t as select 1 x");
    expect(created).toMatch(/^Done · /);
    expect(created).toContain(
      "· not cached (statement may change session state, so it turned the cache off for the engine that ran it)",
    );
    await expect(engine).toContainText("cache off");

    expect(await runSql(page, "select * from t")).toMatch(/^Done · 1 row · /);
    const again = await runSql(page, "select * from t");
    expect(again).toMatch(/^Done · 1 row · /);
    expect(again).toContain("· not cached (the cache was off for the engine that ran it)");
    await expect(badge).toHaveText("FRESH");

    // Only the last statement's result is shown, and the header names that statement.
    expect(await runSql(page, "create temp table t2 as select 42 y; select * from t2")).toMatch(
      /^Done · 1 row · /,
    );
    await expect(ui(page).resultSql).toHaveText(
      "· SQL (last of 2 statements, whose result is shown): select * from t2",
    );
    await expect(firstCell).toHaveText("42");
    // A comment before the statement is not what the header previews.
    expect(await runSql(page, "/* the answer */ select 42 y")).toMatch(/^Done · 1 row · /);
    await expect(ui(page).resultSql).toHaveText("· SQL: select 42 y");

    // Restarting deletes this uncached result with its engine, and says so instead of leaving a
    // table whose pages are gone; the temp table goes too.
    await page
      .getByRole("button", { name: "Restart engine — temp tables & settings are lost" })
      .click();
    await expect(run).toHaveText(/^Result discarded: the engine was restarted, /);
    await expect(page.getByRole("region", { name: "Result" })).toHaveCount(0);
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    await expect(engine).not.toContainText("cache off");
    expect(await runSql(page, "select * from t")).toBe("Failed: Catalog Error");
  });

  test("8. OPFS holds only finished, consistent runs", async () => {
    const { problems, notReusable } = await opfsReport(page);
    expect(problems).toEqual([]);
    // Only this worker's latest run may be kept without being reusable.
    expect(notReusable.length).toBeLessThanOrEqual(1);
  });

  test("9. after a reload the sweep tidies OPFS and the cache still answers", async () => {
    const { engine, badge, firstCell, cacheBar } = ui(page);
    await page.reload();
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    await expect(engine).not.toContainText("cache off");

    const { problems, notReusable } = await opfsReport(page);
    expect(problems).toEqual([]);
    expect(notReusable).toEqual([]);

    expect(await runSql(page, COUNT_SERIES)).toMatch(/^CACHED \(not re-run\)/);
    await expect(badge).toHaveText("CACHED");
    await expect(firstCell).toHaveText(seriesCount);

    await page.getByRole("button", { name: "Clear cache" }).click();
    await expect(cacheBar).toContainText(/Cleared \d+ cached results? \(/);
    await expect(cacheBar).toContainText("Cache: 0 reusable results");
    // The result on screen was one of them: the table goes, and the RUN line says why.
    await expect(ui(page).run).toHaveText(
      "Result discarded: Clear cache deleted it (1 row) — run again to see it",
    );
    await expect(page.getByRole("region", { name: "Result" })).toHaveCount(0);
  });

  test("10. cells keep every space, mark control characters and show any cut value whole", async () => {
    const result = page.getByRole("region", { name: "Result" });
    expect(
      await runSql(
        page,
        "select 'a  b' sp, 'line1' || chr(10) || 'line2' nl, 'tab' || chr(9) || 'x' tb, " +
          "'   ' blank, ' lead' lead, '' empty, repeat('東', 25) cjk",
      ),
    ).toMatch(/^Done · 1 row · /);
    const cells = result.locator("tbody tr").first().locator("td:not(.rownum)");
    // What a person sees: the rendered text, not just the DOM's.
    expect(await cells.allInnerTexts()).toEqual([
      "a  b",
      "line1\\nline2",
      "tab\\tx",
      "   ",
      " lead",
      "",
      "東".repeat(25),
    ]);
    await expect(cells.nth(1).locator(".escape")).toHaveText("\\n");
    // 25 wide characters overflow the column and are cut with "…": the tooltip has them all.
    await expect(cells.nth(6)).toHaveAttribute("title", "東".repeat(25));
  });
});

test("a failed engine download names the wasm URL and stops the cache bar waiting", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await context.route("https://cdn.jsdelivr.net/**", (route) => route.abort());
  const page = await context.newPage();
  const { engine, cacheBar } = ui(page);
  await page.goto("/");
  await expect(engine).toHaveText("Engine FAILED while loading the DuckDB engine:", {
    timeout: 30_000,
  });
  await expect(page.locator("#engine-status > pre")).toContainText(
    "could not load https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@",
  );
  await expect(cacheBar).toContainText("Cache: not checked (the engine failed before checking it)");
  await context.close();
});

test("a lake URL that answers with an HTML page says to check the URL", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  const { engine } = ui(page);
  // Vite, like any SPA host, answers a wrong path with index.html and status 200.
  await page.goto(`/?lake=${encodeURIComponent("http://localhost:5173/nothere/")}`);
  await expect(engine).toHaveText("Engine FAILED while attaching the lake:", { timeout: 60_000 });
  await expect(page.locator("#engine-status > pre")).toHaveText(
    "catalog not reachable: http://localhost:5173/nothere/catalog.duckdb: " +
      "returned an HTML page, not a DuckDB file. Check the lake URL.",
  );
  await context.close();
});

test("a result bigger than the browser's storage quota says how far it got", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send("Storage.overrideQuotaForOrigin", {
    origin: "http://localhost:5173",
    quotaSize: 3_000_000,
  });
  const { engine, runError } = ui(page);
  await page.goto("/");
  await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
  const line = await runSql(page, "select * from range(3000000)");
  // Nothing is cached in this fresh context, so clearing the cache is not the advice.
  expect(line).toMatch(
    /^Failed: browser storage full after storing [\d,]+ rows · [\d.]+ MB \(site storage used [\d.]+ [KMGT]?B(?: of the [\d.]+ [KMGT]?B this browser allows|: the browser refused more well before the [\d.]+ [KMGT]?B it says this site may use, as private windows do)\) — nothing is cached to clear: add a LIMIT or aggregate so the result is smaller$/,
  );
  // Fewer rows than asked for: storing stopped part-way, where the quota ran out. (The CDP
  // override does not change navigator.storage.estimate(), so the quota shown is the real one.)
  expect(Number(/storing ([\d,]+) rows/.exec(line)?.[1]?.replace(/,/g, ""))).toBeLessThan(
    3_000_000,
  );
  await expect(runError).toContainText("QuotaExceededError");
  expect(await runSql(page, "select 42")).toMatch(/^Done · 1 row · /);
  await context.close();
});

const LAKE_DIR = fileURLToPath(new URL("../../.lake/", import.meta.url));
const BIG_TABLE = "lake.raw.bls.oews.series";

/** One text column of a native DuckDB query on the same .lake files the dev server serves. */
function nativeColumn(sql: string): string[] {
  const script = [
    "import sys, duckdb",
    "c = duckdb.connect()",
    "c.sql('load ducklake')",
    "c.sql(f\"attach 'ducklake:{sys.argv[1]}catalog.duckdb' as lake \" +",
    "      f\"(read_only, data_path '{sys.argv[1]}duckdata/', override_data_path true)\")",
    "print('\\n'.join(str(r[0]) for r in c.sql(sys.argv[2]).fetchall()))",
  ].join("\n");
  const out = execFileSync("uv", ["run", "--quiet", "python", "-c", script, LAKE_DIR, sql], {
    cwd: REPO_ROOT,
    encoding: "utf8",
  });
  return out.trimEnd().split("\n");
}

/** CDP Runtime.getHeapUsage: backingStorageSize counts ArrayBuffer contents, outside the JS heap. */
const HeapUsageSchema = v.object({ usedSize: v.number(), backingStorageSize: v.number() });

test("stores a multi-million-row lake query whole and pages it without loading it", async ({
  browser,
}) => {
  test.setTimeout(1_200_000);
  const expected = Number(nativeColumn(`select count(*) from ${BIG_TABLE}`)[0]);
  const nativeDates = nativeColumn(
    `select distinct dd_effective_date::varchar from ${BIG_TABLE} order by 1`,
  );
  expect(expected).toBeGreaterThan(1_000_000);
  const total = expected.toLocaleString("en-US");

  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  const { engine, footer, pageOf, button, cacheBar } = ui(page);
  const result = page.getByRole("region", { name: "Result" });
  /** The distinct texts of one column on the page shown, by its name in the header. */
  const shownColumn = async (name: string): Promise<string[]> => {
    const names = await result.locator("thead th .colname").allInnerTexts();
    // nth-child is 1-based, and the row-number column comes first.
    const cells = result.locator(`tbody tr td:nth-child(${String(names.indexOf(name) + 2)})`);
    return [...new Set(await cells.allInnerTexts())].sort();
  };
  /** The main thread's memory (JS heap + ArrayBuffer contents) in MB, after a full GC. */
  const memoryMb = async (): Promise<number> => {
    await cdp.send("HeapProfiler.collectGarbage");
    const usage = v.parse(HeapUsageSchema, await cdp.send("Runtime.getHeapUsage"));
    return Math.round((usage.usedSize + usage.backingStorageSize) / 1e6);
  };
  const move = async (name: string, rows: string): Promise<void> => {
    await button(name).click();
    await expect(footer).toHaveText(new RegExp(`^Rows ${rows} of ${total} · read in [\\d.]+ s$`), {
      timeout: 300_000,
    });
  };

  await page.goto("/");
  await expect(engine).toHaveText(/^Ready in [\d.]+ s · .* · memory limit 2 GB, no spilling/, {
    timeout: 60_000,
  });
  const memoryBefore = await memoryMb();
  expect(await runSql(page, `select * from ${BIG_TABLE}`, 900_000)).toMatch(
    new RegExp(`^Done · ${total} rows · `),
  );
  await expect(footer).toHaveText(new RegExp(`^Rows 1–1,000 of ${total} · read in `), {
    timeout: 60_000,
  });
  const pages = Math.ceil(expected / 1000);
  const lastSkip = (pages - 1) * 1000;
  await move("Last", `${(lastSkip + 1).toLocaleString("en-US")}–${total}`);
  await expect(pageOf).toHaveText(
    `page ${pages.toLocaleString("en-US")} of ${pages.toLocaleString("en-US")}`,
  );
  await expect(result.locator("tbody tr")).toHaveCount(expected - lastSkip);
  // A DATE column far into the file reads as native DuckDB prints it, not another row's value.
  expect(await shownColumn("dd_effective_date")).toEqual(nativeDates);
  await move("First", "1–1,000");
  // The stored result is far bigger than anything the main thread ever holds: one page, and the
  // record batch being read.
  expect(await memoryMb()).toBeLessThan(memoryBefore + 100);

  await button("Clear cache").click();
  await expect(cacheBar).toContainText(/Cleared \d+ cached results? \(/);
  await context.close();
});

test("Reattach after a republish leaves no stale 'reattach first' behind", async ({ browser }) => {
  // A copy of the lake's catalog, served by its own server, so touching it republishes nothing
  // that other tests use.
  const root = mkdtempSync(join(tmpdir(), "dd-console-republish-"));
  copyFileSync(join(LAKE_DIR, "catalog.duckdb"), join(root, "catalog.duckdb"));
  symlinkSync(join(LAKE_DIR, "duckdata"), join(root, "duckdata"));
  const server = await serveLake(root, 8843, "exposing");
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const { engine, run } = ui(page);
  try {
    await page.goto(`/?lake=${encodeURIComponent(server.url)}`);
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    const later = new Date(Date.now() + 60_000);
    utimesSync(join(root, "catalog.duckdb"), later, later);

    expect(await runSql(page, "select 1")).toBe(
      "Not run: the lake was republished — reattach first",
    );
    await expect(engine).toHaveText(/^Lake was republished since this engine attached/);
    // Both disabled buttons say what the ENGINE line says, not "not ready".
    await expect(page.locator(".runbar .hint")).toHaveText("lake was republished — Reattach first");
    await expect(page.locator("footer .hint")).toHaveText("lake was republished — Reattach first");

    await page.getByRole("button", { name: "Reattach", exact: true }).click();
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    await expect(run).toHaveText(/^Nothing running\. /);
    expect(await runSql(page, "select 1")).toMatch(/^Done · 1 row · /);
  } finally {
    await context.close();
    await server.close();
    rmSync(root, { recursive: true, force: true });
  }
});

// Production: the console on https://console.mallard.fish/ reads https://lake.mallard.fish/. The
// two tests below serve a lake from another origin than the page's with the headers that lake
// sends (strict-server.ts "production"): no ETag or Last-Modified the page can read.

test("reads a lake on another origin through production's CORS headers, with no preflight", async ({
  browser,
}) => {
  const server = await serveLake(LAKE_DIR, 8843, "production");
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const { engine, firstCell } = ui(page);
  try {
    await page.goto(`/?lake=${encodeURIComponent(server.url)}`);
    await expect(engine).toHaveText(
      new RegExp(`^Ready in [\\d.]+ s · lake ${server.url} · snapshot \\d+ `),
      { timeout: 60_000 },
    );
    // Not a count(*), which DuckLake answers from the catalog: this scans parquet by range.
    const sql = "select count(distinct area_code)::varchar n from lake.raw.bls.oews.area";
    expect(await runSql(page, sql)).toMatch(/^Done · 1 row · /);
    await expect(firstCell).toHaveText(nativeColumn(sql)[0] ?? "no native count");

    const served = await servedBy(server.url);
    const ranged = (prefix: string): number =>
      served.filter((r) => r.status === 206 && r.path.startsWith(prefix)).length;
    expect(ranged("/catalog.duckdb")).toBeGreaterThan(0);
    expect(ranged("/duckdata/")).toBeGreaterThan(0);
    // Nothing the console sends is preflighted, httpfs sent no If-Match (it could read no ETag),
    // and the lake refused nothing but DuckDB's look for a write-ahead log beside the catalog.
    expect(served.filter((r) => r.method === "OPTIONS")).toEqual([]);
    expect(served.filter((r) => r.ifMatch.length > 0)).toEqual([]);
    expect([
      ...new Set(
        served
          .filter((r) => r.status >= 400)
          .map((r) => `${r.method} ${r.path} ${String(r.status)}`),
      ),
    ]).toEqual(["HEAD /catalog.duckdb.wal 404"]);
  } finally {
    await context.close();
    await server.close();
  }
});

test("sees a republish on another origin that no header the page can read shows", async ({
  browser,
}) => {
  const root = mkdtempSync(join(tmpdir(), "dd-console-cross-origin-"));
  // Built one after the other by the same steps: s.t holds 1 in one and 2 in the other, and the
  // two catalogs are the same size, so even Content-Length is the same.
  buildLake(join(root, "a"), 1);
  buildLake(join(root, "b"), 2);
  expect(statSync(join(root, "b", "catalog.duckdb")).size).toBe(
    statSync(join(root, "a", "catalog.duckdb")).size,
  );
  const live = join(root, "live");
  symlinkSync("a", live);
  const server = await serveLake(live, 8843, "production");
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const { engine, badge, firstCell } = ui(page);
  const sql = "select v from lake.s.t";
  try {
    await page.goto(`/?lake=${encodeURIComponent(server.url)}`);
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    expect(await runSql(page, sql)).toMatch(/^Done · 1 row · /);
    await expect(firstCell).toHaveText("1");

    unlinkSync(live);
    symlinkSync("b", live);
    expect(await runSql(page, sql)).toBe("Not run: the lake was republished — reattach first");
    await expect(engine).toHaveText(/^Lake was republished since this engine attached/);

    await page.getByRole("button", { name: "Reattach", exact: true }).click();
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    // Lake A's result is still in this browser's cache, under lake A's fingerprint.
    expect(await runSql(page, sql)).toMatch(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    await expect(firstCell).toHaveText("2");

    const served = await servedBy(server.url);
    expect(served.filter((r) => r.method === "OPTIONS")).toEqual([]);
    expect(served.filter((r) => r.ifMatch.length > 0)).toEqual([]);
  } finally {
    await context.close();
    await server.close();
    rmSync(root, { recursive: true, force: true });
  }
});

test("a lake on another origin that cannot be read says the origin may not be allowed", async ({
  browser,
}) => {
  const context = await browser.newContext();
  const page = await context.newPage();
  const { engine } = ui(page);
  // Nothing listens here. A lake that sends no Access-Control-Allow-Origin fails the same way:
  // the browser tells a script nothing more than "Failed to fetch".
  await page.goto(`/?lake=${encodeURIComponent("http://127.0.0.1:8843/")}`);
  await expect(engine).toHaveText("Engine FAILED while attaching the lake:", { timeout: 60_000 });
  await expect(page.locator("#engine-status > pre")).toHaveText(
    "catalog not reachable: http://127.0.0.1:8843/catalog.duckdb: TypeError: Failed to fetch " +
      "(the lake is on another origin than this page, http://localhost:5173: either the request " +
      "failed, or the lake does not send Access-Control-Allow-Origin for it)",
  );
  await context.close();
});

test("Restart engine during a run says the run was cancelled by the restart", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const { engine, run } = ui(page);
  try {
    await page.goto("/");
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    // A SET turns the cache off, which puts [Restart engine] on the ENGINE line.
    expect(await runSql(page, "set threads = 1")).toMatch(/^Done · /);
    await expect(engine).toContainText('cache off: "set threads = 1" may have changed');
    await setSql(page, "select count(*) from (select distinct * from lake.raw.ffiec.hmda.lar)");
    await page.keyboard.press("ControlOrMeta+Enter");
    await expect(run).toHaveText(/^Running · /, { timeout: 30_000 });
    await page
      .getByRole("button", { name: "Restart engine — temp tables & settings are lost" })
      .click();
    await expect(run).toHaveText(
      "Cancelled — engine was restarted; in-memory tables and settings were lost",
    );
    await expect(page.locator("#run-status > pre")).toHaveCount(0);
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
  } finally {
    await context.close();
  }
});

test("a result another tab's Clear cache deleted is discarded on the next page read", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await watchLines(context);
  const first = await context.newPage();
  const second = await context.newPage();
  try {
    await first.goto("/");
    await second.goto("/");
    await expect(ui(first).engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    await expect(ui(second).engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    expect(await runSql(first, "select * from range(5000)")).toMatch(/^Done · 5,000 rows · /);
    await ui(second).button("Clear cache").click();
    await expect(ui(second).cacheBar).toContainText("Cleared 1 cached result");
    await ui(first).button("Next").click();
    // The RUN line, the header and the pager all stop saying the result is there.
    await expect(ui(first).run).toHaveText(
      "Result discarded: another tab deleted it (5,000 rows) by clearing the cache, in its " +
        "startup sweep, or by running the same SQL fresh — run again to see it",
    );
    await expect(first.getByRole("region", { name: "Result" })).toHaveCount(0);
  } finally {
    await context.close();
  }
});
