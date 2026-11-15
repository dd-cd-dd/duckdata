// The whole console in a real browser against the worktree lake, through the UI only: one serial
// suite on one shared page, so the engine, its result cache and OPFS carry from test to test as
// they would for a person using it. A new browser context starts with an empty OPFS.
//
// Then one more test boots the console against tests/e2e/strict-server.ts, which enforces If-Match
// the way nginx, Caddy, S3 and R2 do (duckdb-wasm#2306).

import { type BrowserContext, expect, type Locator, type Page, test } from "@playwright/test";
import * as v from "valibot";
import { runFile, RunManifestSchema } from "../../src/shared/protocol";

declare global {
  interface Window {
    /** Every distinct text the ENGINE and RUN lines have shown, oldest first (see watchLines). */
    e2eLines: { engine: string[]; run: string[] };
  }
}

/** tests/e2e/strict-server.ts, started by playwright.config.ts: it answers 412 to a bad If-Match. */
const STRICT_LAKE = "http://127.0.0.1:8841/";
const COUNT_SERIES = "select count(*) n from lake.raw.bls.oews.series";
/** RUN line texts of a run that has not finished yet. */
const BUSY = /^(Submitting|Running|Stopping|Reading stored result)/;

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
    firstCell: result.locator("tbody tr").first().locator("td:not(.rownum)").first(),
    footer: page.locator("#results-footer"),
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
async function runSql(page: Page, sql: string): Promise<string> {
  await setSql(page, sql);
  return settled(page, await start(page, () => page.keyboard.press("ControlOrMeta+Enter")));
}

/** Every run in OPFS, checked against the storage invariants of spec section 6. */
async function opfsReport(page: Page): Promise<{ problems: string[]; notReusable: string[] }> {
  const files = await page.evaluate(async () => {
    let dir = await navigator.storage.getDirectory();
    for (const name of ["lake-console", "v1", "queries"]) {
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
  });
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
    await setSql(page, "");
    await tree.locator('button[title="Insert lake.data"]').click();
    await expect(editor).toHaveText("lake.data");

    expect(await runSql(page, COUNT_SERIES)).toMatch(/^Done · 1 row · /);
    await expect(run).toHaveText(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    seriesCount = await firstCell.innerText();
    expect(Number(seriesCount)).toBeGreaterThan(0);
  });

  test("3. the same SQL comes from the cache; [Run fresh] re-runs it", async () => {
    const { run, badge, firstCell } = ui(page);
    expect(await runSql(page, COUNT_SERIES)).toMatch(/^CACHED \(not re-run\) · stored /);
    await expect(badge).toHaveText("CACHED");
    await expect(firstCell).toHaveText(seriesCount);

    const from = await start(page, () => page.getByRole("button", { name: "Run fresh" }).click());
    expect(await settled(page, from)).toMatch(/^Done · 1 row · /);
    await expect(run).toHaveText(/^Done · /);
    await expect(badge).toHaveText("FRESH");
    await expect(firstCell).toHaveText(seriesCount);
  });

  test("4. a DuckDB error is shown verbatim, caret and all", async () => {
    const { run, runError } = ui(page);
    expect(await runSql(page, "select * from nope")).toBe("Failed: Catalog Error");
    await expect(run).toHaveText("Failed: Catalog Error");
    await expect(runError).toContainText("LINE 1:");
    await expect(runError).toContainText("^");
  });

  test("5. a big result is truncated and paged, and the connection is drained", async () => {
    const { footer, badge } = ui(page);
    expect(await runSql(page, "select * from range(250000)")).toContain(
      "TRUNCATED at 100,352 rows (row limit)",
    );
    await expect(footer).toContainText("TRUNCATED");
    await expect(footer).toContainText("of 100,352 stored");
    await expect(footer).toHaveText(/^Rows 1–1,000 of 100,352 stored/);
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(footer).toHaveText(/^Rows 1,001–2,000 of 100,352 stored/);

    expect(await runSql(page, "select 7 after_truncation")).toMatch(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    expect(await runSql(page, "select 7 after_truncation")).toMatch(/^CACHED \(not re-run\)/);
    await expect(badge).toHaveText("CACHED");
  });

  test("6. a volatile SELECT is never cached and leaves the cache on", async () => {
    const { engine, badge } = ui(page);
    expect(await runSql(page, "select random() r")).toMatch(/^Done · 1 row · /);
    const second = await runSql(page, "select random() r");
    expect(second).toMatch(/^Done · 1 row · /);
    expect(second).toContain("· not cached (uses random)");
    await expect(badge).toHaveText("FRESH");
    await expect(engine).not.toContainText("cache off");
  });

  test("7. a remote scan can be cancelled while it executes", async () => {
    const { run } = ui(page);
    await setSql(page, "select count(*) from (select distinct * from lake.raw.ffiec.hmda.lar)");
    const from = await start(page, () => page.keyboard.press("ControlOrMeta+Enter"));
    await expect(run).toHaveText(/^Running · executing · /, { timeout: 30_000 });
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    expect(await settled(page, from, 10_000)).toBe("Cancelled while executing (no result kept)");

    expect(await runSql(page, "select 42")).toMatch(/^Done · 1 row · /);
  });

  test("8. a statement that is not a SELECT turns the cache off", async () => {
    const { engine, badge, firstCell } = ui(page);
    const created = await runSql(page, "create temp table t as select 1 x");
    expect(created).toMatch(/^Done · /);
    expect(created).toContain(
      "· not cached (statement may change session state; cache is now off for this engine)",
    );
    await expect(engine).toContainText("cache off");

    expect(await runSql(page, "select * from t")).toMatch(/^Done · 1 row · /);
    const again = await runSql(page, "select * from t");
    expect(again).toMatch(/^Done · 1 row · /);
    expect(again).toContain("· not cached (cache off for this engine)");
    await expect(badge).toHaveText("FRESH");

    const count = await runSql(page, COUNT_SERIES);
    expect(count).toMatch(/^Done · 1 row · /);
    expect(count).toContain("· not cached (cache off for this engine)");
    await expect(badge).toHaveText("FRESH");
    await expect(firstCell).toHaveText(seriesCount);
  });

  test("9. OPFS holds only finished, consistent runs", async () => {
    const { problems, notReusable } = await opfsReport(page);
    expect(problems).toEqual([]);
    // Only this worker's latest run may be kept without being reusable.
    expect(notReusable.length).toBeLessThanOrEqual(1);
  });

  test("10. after a reload the sweep tidies OPFS and the cache still answers", async () => {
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
    await expect(cacheBar).toContainText(/Cleared \d+ results? \(/);
    await expect(cacheBar).toContainText("Cache: 0 reusable results");
  });
});

test("attaches and runs through a server that enforces If-Match (duckdb-wasm#2306)", async ({
  browser,
}) => {
  const context = await browser.newContext();
  await watchLines(context);
  const page = await context.newPage();
  const { engine, badge, firstCell } = ui(page);
  const ServedSchema = v.array(
    v.object({
      method: v.string(),
      path: v.string(),
      ifMatch: v.array(v.string()),
      status: v.number(),
    }),
  );
  const served = async () =>
    v.parse(ServedSchema, await (await page.request.get(`${STRICT_LAKE}__requests`)).json());
  const before = (await served()).length;

  await page.goto(`/?lake=${encodeURIComponent(STRICT_LAKE)}`);
  await expect(engine).toHaveText(/^Ready in [\d.]+ s · lake http:\/\/127\.0\.0\.1:8841\/ · /, {
    timeout: 60_000,
  });
  expect(await runSql(page, COUNT_SERIES)).toMatch(/^Done · 1 row · /);
  await expect(badge).toHaveText("FRESH");
  expect(Number(await firstCell.innerText())).toBeGreaterThan(0);

  const requests = (await served()).slice(before);
  const conditional = requests.filter((r) => r.path === "/catalog.duckdb" && r.ifMatch.length > 0);
  // httpfs really sent If-Match, unencoded, and the strict server accepted every request.
  expect(conditional.length).toBeGreaterThan(0);
  expect(
    conditional.flatMap((r) => r.ifMatch).filter((tag) => !/^"[0-9a-f]+-[0-9a-f]+"$/.test(tag)),
  ).toEqual([]);
  expect(requests.filter((r) => r.status === 412)).toEqual([]);
  await context.close();
});
