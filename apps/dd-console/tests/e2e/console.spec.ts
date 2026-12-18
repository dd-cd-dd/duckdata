// The whole console in a real browser, through the UI only, as production runs it: the page on
// one origin and a lake on another, served with the headers https://lake.mallard.fish/ sends
// (lake-server.ts). The lake is two tiny ones built here, swapped at one URL to
// republish it.

import { type ChildProcess, execFileSync, spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { type BrowserContext, expect, type Page, test } from "@playwright/test";

declare global {
  interface Window {
    /** Every distinct text the RUN line has shown, oldest first (see watchRun). */
    e2eRun: string[];
  }
}

/** The worktree root, where `uv run` finds the project's native DuckDB. */
const REPO_ROOT = fileURLToPath(new URL("../../../../", import.meta.url));

/**
 * A new DuckLake in `dir` with one table, s.t, holding the single value `value`. Every lake built
 * this way has the same snapshot ids (0 to 2), whatever `value` is.
 */
export function buildLake(dir: string, value: number): void {
  mkdirSync(dir, { recursive: true });
  const script = [
    "import sys, duckdb",
    "c = duckdb.connect()",
    "c.sql(f\"attach 'ducklake:{sys.argv[1]}/catalog.duckdb' as l (data_path '{sys.argv[1]}/duckdata/')\")",
    "c.sql('create schema l.s')",
    "c.sql(f'create table l.s.t as select {int(sys.argv[2])} v')",
  ].join("\n");
  execFileSync("uv", ["run", "--quiet", "python", "-c", script, dir, String(value)], {
    cwd: REPO_ROOT,
  });
}

/**
 * Serve `dir` with tests/e2e/lake-server.ts on `port` until close() is called; close() resolves
 * once the server has exited, so the port is free again.
 */
export async function serveLake(
  dir: string,
  port: number,
): Promise<{ url: string; close: () => Promise<void> }> {
  const server: ChildProcess = spawn(
    process.execPath,
    [fileURLToPath(new URL("lake-server.ts", import.meta.url)), dir, String(port)],
    { stdio: "inherit" },
  );
  const exited = new Promise<void>((resolve) => {
    server.once("exit", () => {
      resolve();
    });
  });
  const url = `http://127.0.0.1:${String(port)}/`;
  const close = (): Promise<void> => {
    server.kill();
    return exited;
  };
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const up = await fetch(`${url}catalog.duckdb`, { method: "HEAD" }).then(
      (response) => response.ok,
      () => false,
    );
    if (up) {
      return { url, close };
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  await close();
  throw new Error(`lake-server did not start on port ${String(port)}`);
}

/** RUN line texts of a run that has not finished yet. */
const BUSY = /^(Submitting|Running|Stopping)/;

/**
 * Record every text the RUN line shows, from before the app starts. A cached run can go from
 * "Submitting…" to "CACHED" faster than any poll, so waiting on the line alone could mistake the
 * previous run's result for this one's; the record shows that this run really happened.
 */
async function watchRun(context: BrowserContext): Promise<void> {
  await context.addInitScript(() => {
    const seen: string[] = [];
    window.e2eRun = seen;
    new MutationObserver(() => {
      const text = document.querySelector("#run-status > .text")?.textContent;
      if (text !== undefined && seen.at(-1) !== text) {
        seen.push(text);
      }
    }).observe(document, { subtree: true, childList: true, characterData: true });
  });
}

/** Type `sql` over the editor's text and press Ctrl/Cmd+Enter; return the final RUN line. */
async function runSql(page: Page, sql: string): Promise<string> {
  const editor = page.getByRole("textbox", { name: "SQL editor" });
  await editor.focus();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.press("Backspace");
  await page.keyboard.insertText(sql);
  // Escape closes the completion popup that typing opens.
  await page.keyboard.press("Escape");
  await expect(editor).toHaveText(sql);
  const from = await page.evaluate(() => window.e2eRun.length);
  await page.keyboard.press("ControlOrMeta+Enter");
  let last = "";
  await expect
    .poll(
      async () => {
        const seen = await page.evaluate((n) => window.e2eRun.slice(n), from);
        last = seen.at(-1) ?? "";
        return seen.some((text) => text.startsWith("Submitting…")) && !BUSY.test(last);
      },
      { timeout: 60_000, message: "the run never reached a final RUN line" },
    )
    .toBe(true);
  return last;
}

test("boots on a lake, runs and caches a query, and sees the lake republished", async ({
  browser,
}) => {
  const root = mkdtempSync(join(tmpdir(), "dd-console-e2e-"));
  // Built one after the other by the same steps: s.t holds 1 in one and 2 in the other.
  buildLake(join(root, "a"), 1);
  buildLake(join(root, "b"), 2);
  const live = join(root, "live");
  symlinkSync("a", live);
  const server = await serveLake(live, 8843);
  const context = await browser.newContext();
  await watchRun(context);
  const page = await context.newPage();
  const engine = page.locator("#engine-status > .text");
  const tree = page.getByRole("navigation", { name: "Lake catalog" });
  const result = page.getByRole("region", { name: "Result" });
  const badge = result.locator(".badge");
  const firstCell = result.locator("tbody tr").first().locator("td:not(.rownum)").first();
  const sql = "select v from lake.s.t";
  try {
    await page.goto(`/?lake=${encodeURIComponent(server.url)}`);
    await expect(engine).toHaveText(
      new RegExp(`^Ready in [\\d.]+ s · lake ${server.url} · snapshot \\d+ `),
      { timeout: 60_000 },
    );
    // Each schema opens on its tables; a table opens on its columns.
    await tree.getByRole("button", { name: "Expand t", exact: true }).click();
    await expect(tree.getByRole("button", { name: "v", exact: true })).toBeVisible();

    expect(await runSql(page, sql)).toMatch(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    await expect(firstCell).toHaveText("1");
    expect(await runSql(page, sql)).toMatch(/^CACHED \(not re-run\) · stored /);
    await expect(badge).toHaveText("CACHED");
    await expect(firstCell).toHaveText("1");

    // The same URL now serves the other lake: nothing runs on it until the engine reattaches,
    // and then nothing comes from the first lake's cache.
    unlinkSync(live);
    symlinkSync("b", live);
    expect(await runSql(page, sql)).toBe("Not run: the lake was republished — reattach first");
    await page.getByRole("button", { name: "Reattach", exact: true }).click();
    await expect(engine).toHaveText(/^Ready in /, { timeout: 60_000 });
    expect(await runSql(page, sql)).toMatch(/^Done · 1 row · /);
    await expect(badge).toHaveText("FRESH");
    await expect(firstCell).toHaveText("2");
  } finally {
    await server.close();
    rmSync(root, { recursive: true, force: true });
    await context.close();
  }
});
