#!/usr/bin/env node
// Headless Chromium for agents: `node scripts/browser.ts --help`. Node runs this .ts as is (type
// stripping); Playwright and its browser are the ones apps/dd-console already pins and installs.
// Type-check: tsc --strict with "@playwright/test" mapped (compilerOptions.paths) to
// apps/dd-console/node_modules/@playwright/test; at run time that import is erased.

import { createHash } from "node:crypto";
import { existsSync, mkdirSync, unlinkSync } from "node:fs";
import { createServer, request as httpRequest } from "node:http";
import { createRequire } from "node:module";
import { tmpdir, userInfo } from "node:os";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { format } from "node:util";
import type {
  Browser,
  BrowserContext,
  Locator,
  Page,
  Request,
} from "@playwright/test";

type Playwright = typeof import("@playwright/test");

const SCRIPT = fileURLToPath(import.meta.url);
const REPO = resolve(dirname(SCRIPT), "..");
const STATE_DIR = resolve(tmpdir(), `dd-browser-${userInfo().username}`);
// Sessions are per checkout: two worktrees serving "lake" get two browsers.
const REPO_KEY = createHash("sha256").update(REPO).digest("hex").slice(0, 8);

const HELP = `Headless Chromium for agents: load a page once, run steps on it, print JSON.
Uses apps/dd-console's @playwright/test and the Chromium it installed; runs from any cwd.

  node scripts/browser.ts [URL] [OPTIONS] [STEPS...]   fresh browser: load URL, run STEPS in order
  node scripts/browser.ts serve NAME [--scale N]       keep one browser+page alive (run it in the background)
  node scripts/browser.ts [URL] --session NAME ...     same as the first form, in the served page
  node scripts/browser.ts stop NAME                    stop a served session

URL: http(s)://, file://, about:, data: as given; a path to an existing file becomes file://;
anything else gets http:// (so 127.0.0.1:5180/#/lake works). URL is the same as a first --goto
step; omit it to start at about:blank. A load waits for the "load" event only: add a wait step
for anything rendered later (duckdb-wasm reads take seconds to over a minute when cold).

STEPS run in the order written; the first failure stops the run (exit 1, message on stderr,
full-page PNG of the failed state). SEL is a Playwright selector: CSS, text=..., role=button[name="x"],
chains with >>, >> nth=N to pick a match. Actions and --shot-el use the first VISIBLE match;
--text/--html/--attr/--count read every match (the first three wait for one to exist).

 Wait (each fails after --timeout, saying what it waited for):
  --wait-for SEL          a match is visible
  --wait-gone SEL         no match is visible
  --wait-text TEXT        visible text contains TEXT (case-insensitive; /regex/flags allowed)
  --wait-text-gone TEXT   no visible element contains TEXT
  --wait-fn JS            page-side expression (or "() => ...") is truthy; polled every frame
  --wait-idle             no request in flight for --idle-ms (worker fetches included)
  --wait-ms N             sleep N ms (settling animations; prefer the waits above)
 Navigate and interact:
  --goto URL              navigate (in a session: skipped if the page is already at URL)
  --reload                reload (forces a fresh load in a session)
  --click SEL   --hover SEL   --focus SEL   --check SEL   --uncheck SEL   --scroll SEL (into view)
  --fill SEL VALUE        replace an input's value       --select SEL VALUE  <select> option value or label
  --press KEY             Enter, Escape, ArrowDown, Control+a ...   --type TEXT  type into the focused element
  --mouse X Y             move the mouse to page px      --wheel DX DY       mouse wheel
  --viewport W H          resize the viewport from here on
 Output (stdout, one JSON line per step; paths are printed absolute, parent dirs created):
  --shot PATH             full-page PNG                  --shot-view PATH    viewport-only PNG
  --shot-el SEL PATH      PNG of the first visible match
  --text SEL              innerText of every match       --html SEL          outerHTML of every match
  --attr SEL NAME         attribute of every match (null where absent)   --count SEL  number of matches
  --eval JS               page-side expression or function; prints its JSON value
 Full access (Node side, the whole Playwright API):
  --js CODE               async code with page, context, browser, playwright, expect, repo in scope;
                          an expression's value, or a statement body's return value, prints as JSON
  --script FILE           .mjs/.js/.ts module: export default async ({ page, context, browser,
                          playwright, expect, repo }) => value. Re-imported fresh on every run.
                          console.log/warn there go to this command's stdout/stderr, and process.cwd()
                          and process.env are this command's, also in a session.

OPTIONS (anywhere):
  --width N  --height N   viewport, default 1280 x 900   --scale N   device scale factor, default 1
  --dark                  prefers-color-scheme: dark     --timeout MS  per step, default 120000
  --idle-ms MS            quiet window of --wait-idle, default 500
  --console               also print console.log/info/debug (errors and warnings always print)
  --strict                exit 3 if there was any page error, console error or failed request
  --ignore REGEX          a diagnostic line matching REGEX is printed "(ignored)" and not counted
                          (repeatable), e.g. --ignore '\\.wal$' for duckdb-wasm's 404 probe of catalog.duckdb.wal
  --session NAME          run in the page kept by "serve NAME" (no browser start, no reload if the
                          page is already at URL); diagnostics since the previous run are included

Diagnostics go to stderr as they happen: [pageerror] uncaught errors with stack, [console.error],
[console.warning], [request failed] network failures, [http] NNN responses >= 400, and
[request aborted] (net::ERR_ABORTED; printed, not counted by --strict). The last stdout line is a
summary: {"ok", "url", "title", "seconds", "pageerrors", "console_errors", "console_warnings",
"failed_requests"} plus "failed_step", "error", "screenshot" when a step failed. Diagnostics are
collected until the last step ends: end on a wait step to catch errors that come later.
Exit: 0 ok, 1 a step failed or timed out, 2 usage error, 3 --strict found errors.

Sessions: "serve NAME" runs until "stop NAME" (or SIGINT/SIGTERM); one page, runs queue up. The
viewport and color scheme are set per run; --scale is fixed at serve time. Sessions are per checkout.

Examples (the lake dashboard is ready once the network has been quiet for 1.5 s):
  node scripts/browser.ts 127.0.0.1:5180/#/lake --wait-idle --idle-ms 1500 --shot /tmp/lake.png
  node scripts/browser.ts 127.0.0.1:5180/#/lake --wait-idle --idle-ms 1500 --strict --ignore '\\.wal$' \\
      --shot-el 'main section >> nth=0' /tmp/treemap.png --hover 'main section >> nth=1 >> svg circle >> nth=40' \\
      --shot-view /tmp/hover.png --click 'main section >> nth=3 >> [tabindex] >> nth=2' --wait-ms 800 \\
      --shot-el 'main section >> nth=3' /tmp/zoomed.png --text 'main h2' --count 'main svg circle'
  node scripts/browser.ts 127.0.0.1:5180/#/lake --eval '() => [...document.querySelectorAll("h2")].map(h => h.textContent)'
  node scripts/browser.ts 127.0.0.1:5180 --js 'await page.getByRole("link").count()'
  node scripts/browser.ts serve lake &   # then each run reuses the loaded page:
  node scripts/browser.ts 127.0.0.1:5180/#/lake --session lake --wait-idle --shot /tmp/a.png
`;

// ---------------------------------------------------------------------------------------- parse

type Step =
  | { op: "--goto"; url: string }
  | { op: "--reload" | "--wait-idle" }
  | {
      op:
        | "--wait-for"
        | "--wait-gone"
        | "--click"
        | "--hover"
        | "--focus"
        | "--check"
        | "--uncheck"
        | "--scroll"
        | "--text"
        | "--html"
        | "--count";
      selector: string;
    }
  | { op: "--wait-text" | "--wait-text-gone"; text: string | RegExp }
  | { op: "--wait-fn" | "--eval" | "--js"; code: string }
  | { op: "--wait-ms"; ms: number }
  | { op: "--fill" | "--select"; selector: string; value: string }
  | { op: "--attr"; selector: string; name: string }
  | { op: "--press" | "--type"; keys: string }
  | { op: "--mouse" | "--wheel"; x: number; y: number }
  | { op: "--viewport"; width: number; height: number }
  | { op: "--shot" | "--shot-view" | "--script"; path: string }
  | { op: "--shot-el"; selector: string; path: string };

/** A step with the words it was written as, for messages. */
type Written = { step: Step; src: string };

type RunOptions = {
  width: number;
  height: number;
  scale: number;
  dark: boolean;
  timeout: number;
  idleMs: number;
  console: boolean;
  ignore: RegExp[];
  strict: boolean;
};

type Command =
  | { kind: "help" }
  | { kind: "run"; steps: Written[]; opts: RunOptions; session: string | false }
  | { kind: "serve"; name: string; scale: number }
  | { kind: "stop"; name: string };

class UsageError extends Error {}

function toUrl(arg: string, cwd: string): string {
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(arg) || /^(about|data|blob):/i.test(arg)) return arg;
  const path = resolve(cwd, arg);
  return existsSync(path) ? pathToFileURL(path).href : `http://${arg}`;
}

function toText(arg: string): string | RegExp {
  const m = /^\/(.*)\/([dgimsuyv]*)$/s.exec(arg);
  return m?.[1] === undefined ? arg : new RegExp(m[1], m[2]);
}

function sessionName(arg: string): string {
  if (!/^[\w.-]+$/.test(arg)) throw new UsageError(`session name must be [A-Za-z0-9_.-]+, got ${JSON.stringify(arg)}`);
  return arg;
}

function parse(argv: readonly string[], cwd: string): Command {
  const head = argv[0];
  if (head === undefined || head === "-h" || head === "--help" || head === "help") return { kind: "help" };
  let i = 0;
  const next = (flag: string, what: string): string => {
    const value = argv[i];
    i += 1;
    if (value === undefined) throw new UsageError(`${flag} needs ${what}`);
    return value;
  };
  const num = (flag: string, what: string): number => {
    const raw = next(flag, what);
    const value = Number(raw);
    if (raw.trim() === "" || !Number.isFinite(value)) throw new UsageError(`${flag}: ${what} must be a number, got ${JSON.stringify(raw)}`);
    return value;
  };
  const opts: RunOptions = { width: 1280, height: 900, scale: 1, dark: false, timeout: 120_000, idleMs: 500, console: false, ignore: [], strict: false };
  if (head === "serve" || head === "stop") {
    i = 1;
    const name = sessionName(next(head, "a session NAME"));
    while (i < argv.length) {
      const flag = next(head, "");
      if (head === "serve" && flag === "--scale") opts.scale = num(flag, "N");
      else throw new UsageError(`${head} takes ${head === "serve" ? "NAME [--scale N]" : "NAME"}; unexpected ${JSON.stringify(flag)}`);
    }
    return head === "serve" ? { kind: "serve", name, scale: opts.scale } : { kind: "stop", name };
  }
  const steps: Written[] = [];
  let session: string | false = false;
  if (!head.startsWith("-")) {
    i = 1;
    steps.push({ step: { op: "--goto", url: toUrl(head, cwd) }, src: head });
  }
  while (i < argv.length) {
    const start = i;
    const flag = next("", "");
    let step: Step | "option";
    switch (flag) {
      case "--goto":
        step = { op: flag, url: toUrl(next(flag, "a URL"), cwd) };
        break;
      case "--reload":
      case "--wait-idle":
        step = { op: flag };
        break;
      case "--wait-for":
      case "--wait-gone":
      case "--click":
      case "--hover":
      case "--focus":
      case "--check":
      case "--uncheck":
      case "--scroll":
      case "--text":
      case "--html":
      case "--count":
        step = { op: flag, selector: next(flag, "a SELECTOR") };
        break;
      case "--wait-text":
      case "--wait-text-gone":
        step = { op: flag, text: toText(next(flag, "TEXT")) };
        break;
      case "--wait-fn":
      case "--eval":
      case "--js":
        step = { op: flag, code: next(flag, "JS code") };
        break;
      case "--wait-ms":
        step = { op: flag, ms: num(flag, "N") };
        break;
      case "--fill":
      case "--select":
        step = { op: flag, selector: next(flag, "SELECTOR VALUE"), value: next(flag, "SELECTOR VALUE") };
        break;
      case "--attr":
        step = { op: flag, selector: next(flag, "SELECTOR NAME"), name: next(flag, "SELECTOR NAME") };
        break;
      case "--press":
      case "--type":
        step = { op: flag, keys: next(flag, flag === "--press" ? "a KEY" : "TEXT") };
        break;
      case "--mouse":
      case "--wheel":
        step = { op: flag, x: num(flag, "X Y"), y: num(flag, "X Y") };
        break;
      case "--viewport":
        step = { op: flag, width: num(flag, "W H"), height: num(flag, "W H") };
        break;
      case "--shot":
      case "--shot-view":
      case "--script":
        step = { op: flag, path: resolve(cwd, next(flag, flag === "--script" ? "a FILE" : "a PATH")) };
        break;
      case "--shot-el":
        step = { op: flag, selector: next(flag, "SELECTOR PATH"), path: resolve(cwd, next(flag, "SELECTOR PATH")) };
        break;
      case "--width":
        opts.width = num(flag, "N");
        step = "option";
        break;
      case "--height":
        opts.height = num(flag, "N");
        step = "option";
        break;
      case "--scale":
        opts.scale = num(flag, "N");
        step = "option";
        break;
      case "--timeout":
        opts.timeout = num(flag, "MS");
        step = "option";
        break;
      case "--idle-ms":
        opts.idleMs = num(flag, "MS");
        step = "option";
        break;
      case "--dark":
        opts.dark = true;
        step = "option";
        break;
      case "--console":
        opts.console = true;
        step = "option";
        break;
      case "--ignore": {
        const pattern = next(flag, "a REGEX");
        try {
          opts.ignore.push(new RegExp(pattern));
        } catch (e) {
          throw new UsageError(`--ignore: ${e instanceof Error ? e.message : String(e)}`);
        }
        step = "option";
        break;
      }
      case "--strict":
        opts.strict = true;
        step = "option";
        break;
      case "--session":
        session = sessionName(next(flag, "a session NAME"));
        step = "option";
        break;
      default:
        throw new UsageError(
          flag.startsWith("-")
            ? `unknown flag ${JSON.stringify(flag)} (see --help)`
            : `unexpected ${JSON.stringify(flag)}: the URL goes first, every other word belongs to a flag (see --help)`,
        );
    }
    if (step !== "option") steps.push({ step, src: argv.slice(start, i).map((w) => (/^[\w./:#=-]+$/.test(w) ? w : JSON.stringify(w))).join(" ") });
  }
  return { kind: "run", steps, opts, session };
}

// ---------------------------------------------------------------------------------- diagnostics

type Io = { out: (line: string) => void; err: (line: string) => void };
type Counts = { pageerrors: number; console_errors: number; console_warnings: number; failed_requests: number };
type Kind = "pageerror" | "console.error" | "console.warning" | "console.log" | "request failed" | "request aborted" | "http";
type Entry = { kind: Kind; text: string };
type Watch = {
  /** Print what was buffered since the last run, then print live until detach. */
  attach: (io: Io, showLog: boolean, ignore: readonly RegExp[]) => void;
  detach: () => Counts;
  idle: (quietMs: number, timeoutMs: number) => Promise<void>;
};

const STDIO: Io = { out: (line) => process.stdout.write(`${line}\n`), err: (line) => process.stderr.write(`${line}\n`) };

function watch(context: BrowserContext): Watch {
  const pending: Entry[] = [];
  const inflight = new Set<Request>();
  let lastChange = Date.now();
  let live: { io: Io; showLog: boolean; ignore: readonly RegExp[]; counts: Counts } | "buffering" = "buffering";
  const emit = (entry: Entry): void => {
    if (live === "buffering") {
      pending.push(entry);
      return;
    }
    const line = `[${entry.kind}] ${entry.text}`;
    if (live.ignore.some((pattern) => pattern.test(line))) {
      live.io.err(`${line}  (ignored)`);
      return;
    }
    const counts = live.counts;
    if (entry.kind === "pageerror") counts.pageerrors += 1;
    else if (entry.kind === "console.error") counts.console_errors += 1;
    else if (entry.kind === "console.warning") counts.console_warnings += 1;
    else if (entry.kind === "request failed" || entry.kind === "http") counts.failed_requests += 1;
    if (entry.kind !== "console.log" || live.showLog) live.io.err(line);
  };
  context.on("weberror", (error) => {
    const e = error.error();
    emit({ kind: "pageerror", text: e.stack ?? e.message });
  });
  context.on("console", (msg) => {
    const type = msg.type();
    const where = msg.location();
    const text = where.url === "" ? msg.text() : `${msg.text()}  (${where.url}:${String(where.lineNumber)}:${String(where.columnNumber)})`;
    emit({ kind: type === "error" || type === "assert" ? "console.error" : type === "warning" ? "console.warning" : "console.log", text });
  });
  context.on("request", (req) => {
    inflight.add(req);
    lastChange = Date.now();
  });
  context.on("requestfinished", (req) => {
    inflight.delete(req);
    lastChange = Date.now();
  });
  context.on("requestfailed", (req) => {
    inflight.delete(req);
    lastChange = Date.now();
    const why = req.failure()?.errorText ?? "failed";
    emit({ kind: why.includes("ERR_ABORTED") ? "request aborted" : "request failed", text: `${req.method()} ${req.url()}: ${why}` });
  });
  context.on("response", (res) => {
    if (res.status() >= 400) emit({ kind: "http", text: `${String(res.status())} ${res.request().method()} ${res.url()}` });
  });
  return {
    attach: (io, showLog, ignore) => {
      live = { io, showLog, ignore, counts: { pageerrors: 0, console_errors: 0, console_warnings: 0, failed_requests: 0 } };
      for (const entry of pending.splice(0)) emit(entry);
    },
    detach: () => {
      const counts = live === "buffering" ? { pageerrors: 0, console_errors: 0, console_warnings: 0, failed_requests: 0 } : live.counts;
      live = "buffering";
      return counts;
    },
    idle: async (quietMs, timeoutMs) => {
      const deadline = Date.now() + timeoutMs;
      while (inflight.size > 0 || Date.now() - lastChange < quietMs) {
        if (Date.now() > deadline) {
          const urls = [...inflight].map((r) => `  ${r.method()} ${r.url()}`).join("\n");
          throw new Error(`timed out after ${String(timeoutMs)} ms waiting for the network to be idle for ${String(quietMs)} ms; ${String(inflight.size)} request(s) in flight:\n${urls}`);
        }
        await new Promise((done) => setTimeout(done, 50));
      }
    },
  };
}

// ------------------------------------------------------------------------------------------ run

type Live = { playwright: Playwright; browser: Browser; context: BrowserContext; page: Page; watch: Watch; session: boolean };

function loadPlaywright(): Playwright {
  const require = createRequire(resolve(REPO, "apps/dd-console/package.json"));
  try {
    return require("@playwright/test");
  } catch (e) {
    throw new UsageError(`cannot load @playwright/test from ${REPO}/apps/dd-console (run pnpm install there): ${e instanceof Error ? e.message : String(e)}`);
  }
}

/** Visible first match: what a person would act on. */
const target = (page: Page, selector: string): Locator => page.locator(selector).filter({ visible: true }).first();

async function userCode(fn: unknown, live: Live, io: Io, what: string): Promise<unknown> {
  if (typeof fn !== "function") throw new Error(`${what} is not a function`);
  const saved = { log: console.log, info: console.info, debug: console.debug, warn: console.warn, error: console.error };
  const out = (...a: unknown[]): void => io.out(format(...a));
  const err = (...a: unknown[]): void => io.err(format(...a));
  console.log = out;
  console.info = out;
  console.debug = out;
  console.warn = err;
  console.error = err;
  try {
    const value: unknown = await fn({ page: live.page, context: live.context, browser: live.browser, playwright: live.playwright, expect: live.playwright.expect, repo: REPO });
    return value;
  } finally {
    Object.assign(console, saved);
  }
}

function compile(code: string): unknown {
  const params = "{ page, context, browser, playwright, expect, repo }";
  const indirect = eval;
  try {
    const fn: unknown = indirect(`(async (${params}) => (\n${code}\n))`);
    return fn;
  } catch (e) {
    if (!(e instanceof SyntaxError)) throw e;
    const fn: unknown = indirect(`(async (${params}) => {\n${code}\n})`);
    return fn;
  }
}

/** Page-side JS that is an expression or a function to call: its value (awaited when `wait`). */
const pageSide = (code: string, wait: boolean): string =>
  `(${wait ? "async " : ""}() => { const value = (\n${code}\n); return typeof value === "function" ? ${wait ? "await " : ""}value() : value; })()`;

async function runStep(step: Step, live: Live, opts: RunOptions, io: Io, n: number): Promise<void> {
  const page = live.page;
  const print = (fields: Record<string, unknown>): void => io.out(JSON.stringify({ step: n, op: step.op, ...fields }));
  const shot = (path: string): string => {
    mkdirSync(dirname(path), { recursive: true });
    return path;
  };
  switch (step.op) {
    case "--goto":
      if (live.session && page.url() === step.url) io.err(`step ${String(n)}: session page is already at ${step.url}; not reloading (add --reload to force)`);
      else await page.goto(step.url, { waitUntil: "load" });
      return;
    case "--reload":
      await page.reload({ waitUntil: "load" });
      return;
    case "--wait-idle":
      await live.watch.idle(opts.idleMs, opts.timeout);
      return;
    case "--wait-for":
      await page.locator(step.selector).filter({ visible: true }).first().waitFor({ state: "visible" });
      return;
    case "--wait-gone":
      await page.locator(step.selector).filter({ visible: true }).first().waitFor({ state: "detached" });
      return;
    case "--wait-text":
      await page.getByText(step.text).filter({ visible: true }).first().waitFor({ state: "visible" });
      return;
    case "--wait-text-gone":
      await page.getByText(step.text).filter({ visible: true }).first().waitFor({ state: "detached" });
      return;
    case "--wait-fn":
      await page.waitForFunction(pageSide(step.code, false), undefined, { polling: "raf" });
      return;
    case "--wait-ms":
      await page.waitForTimeout(step.ms);
      return;
    case "--click":
      await target(page, step.selector).click();
      return;
    case "--hover":
      await target(page, step.selector).hover();
      return;
    case "--focus":
      await target(page, step.selector).focus();
      return;
    case "--check":
      await target(page, step.selector).check();
      return;
    case "--uncheck":
      await target(page, step.selector).uncheck();
      return;
    case "--scroll":
      await target(page, step.selector).scrollIntoViewIfNeeded();
      return;
    case "--fill":
      await target(page, step.selector).fill(step.value);
      return;
    case "--select":
      await target(page, step.selector).selectOption(step.value);
      return;
    case "--press":
      await page.keyboard.press(step.keys);
      return;
    case "--type":
      await page.keyboard.type(step.keys);
      return;
    case "--mouse":
      await page.mouse.move(step.x, step.y);
      return;
    case "--wheel":
      await page.mouse.wheel(step.x, step.y);
      return;
    case "--viewport":
      await page.setViewportSize({ width: step.width, height: step.height });
      return;
    case "--shot":
      await page.screenshot({ path: shot(step.path), fullPage: true });
      print({ path: step.path });
      return;
    case "--shot-view":
      await page.screenshot({ path: shot(step.path) });
      print({ path: step.path });
      return;
    case "--shot-el":
      await target(page, step.selector).screenshot({ path: shot(step.path) });
      print({ selector: step.selector, path: step.path });
      return;
    case "--text": {
      const all = page.locator(step.selector);
      await all.first().waitFor({ state: "attached" });
      print({ selector: step.selector, result: await all.allInnerTexts() });
      return;
    }
    case "--html": {
      const all = page.locator(step.selector);
      await all.first().waitFor({ state: "attached" });
      print({ selector: step.selector, result: await all.evaluateAll((els) => els.map((el) => el.outerHTML)) });
      return;
    }
    case "--attr": {
      const all = page.locator(step.selector);
      await all.first().waitFor({ state: "attached" });
      print({ selector: step.selector, name: step.name, result: await all.evaluateAll((els, name) => els.map((el) => el.getAttribute(name)), step.name) });
      return;
    }
    case "--count":
      print({ selector: step.selector, result: await page.locator(step.selector).count() });
      return;
    case "--eval": {
      const value: unknown = await page.evaluate(pageSide(step.code, true));
      print({ result: value === undefined ? null : value });
      return;
    }
    case "--js": {
      const value = await userCode(compile(step.code), live, io, "--js code");
      print({ result: value === undefined ? null : value });
      return;
    }
    case "--script": {
      // The query makes every run import the file as it is now, also in a long-lived session.
      const mod: unknown = await import(`${pathToFileURL(step.path).href}?run=${String(Date.now())}`);
      const fn: unknown = typeof mod === "object" && mod !== null && "default" in mod ? mod.default : "missing";
      const value = await userCode(fn, live, io, `the default export of ${step.path}`);
      print({ path: step.path, result: value === undefined ? null : value });
      return;
    }
  }
}

async function execute(steps: readonly Written[], opts: RunOptions, live: Live, io: Io): Promise<number> {
  const started = performance.now();
  if (live.page.isClosed()) live.page = await live.context.newPage();
  live.page.setDefaultTimeout(opts.timeout);
  await live.page.setViewportSize({ width: opts.width, height: opts.height });
  await live.page.emulateMedia({ colorScheme: opts.dark ? "dark" : "light" });
  live.watch.attach(io, opts.console, opts.ignore);
  let failure: Record<string, unknown> = {};
  for (const [index, { step, src }] of steps.entries()) {
    try {
      await runStep(step, live, opts, io, index + 1);
    } catch (e) {
      // Playwright colors its call log even off a terminal.
      const message = (e instanceof Error ? e.message : String(e)).replaceAll(/\x1b\[[\d;]*m/g, "");
      io.err(`step ${String(index + 1)} failed: ${src}\n${message}`);
      failure = { failed_step: index + 1, op: step.op, error: `${src}: ${message.split("\n")[0] ?? message}` };
      try {
        const path = resolve(STATE_DIR, "failures", `${new Date().toISOString().replaceAll(":", "-")}.png`);
        mkdirSync(dirname(path), { recursive: true });
        await live.page.screenshot({ path, fullPage: true, timeout: 30_000 });
        io.err(`page at failure: ${path}`);
        failure["screenshot"] = path;
      } catch (shotError) {
        io.err(`(no failure screenshot: ${shotError instanceof Error ? shotError.message : String(shotError)})`);
      }
      break;
    }
  }
  const counts = live.watch.detach();
  const page = live.page;
  const title = page.isClosed() ? "" : await page.title().catch(() => "");
  const ok = !("failed_step" in failure);
  io.out(JSON.stringify({ ok, url: page.isClosed() ? "" : page.url(), title, seconds: Math.round(performance.now() - started) / 1000, ...counts, ...failure }));
  if (!ok) return 1;
  const bad = counts.pageerrors + counts.console_errors + counts.failed_requests;
  if (opts.strict && bad > 0) {
    io.err(`--strict: ${String(counts.pageerrors)} page error(s), ${String(counts.console_errors)} console error(s), ${String(counts.failed_requests)} failed request(s)`);
    return 3;
  }
  return 0;
}

async function runLocal(steps: readonly Written[], opts: RunOptions): Promise<number> {
  const playwright = loadPlaywright();
  const browser = await playwright.chromium.launch();
  try {
    const context = await browser.newContext({ deviceScaleFactor: opts.scale });
    const live: Live = { playwright, browser, context, page: await context.newPage(), watch: watch(context), session: false };
    return await execute(steps, opts, live, STDIO);
  } finally {
    await browser.close();
  }
}

// ------------------------------------------------------------------------------------- sessions

const socketPath = (name: string): string => resolve(STATE_DIR, `${REPO_KEY}-${name}.sock`);

function call(name: string, path: string, body: string, onLine: (line: string) => void): Promise<number> {
  return new Promise((done, fail) => {
    const req = httpRequest({ socketPath: socketPath(name), path, method: "POST" }, (res) => {
      res.setEncoding("utf8");
      let buffer = "";
      res.on("data", (chunk: string) => {
        buffer += chunk;
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) onLine(line);
      });
      res.on("end", () => {
        if (buffer !== "") onLine(buffer);
        done(res.statusCode ?? 0);
      });
      res.on("error", fail);
    });
    req.on("error", (e) => {
      fail(
        "code" in e && (e.code === "ENOENT" || e.code === "ECONNREFUSED")
          ? new UsageError(`no session "${name}" in this checkout: start one with node ${SCRIPT} serve ${name} (in the background)`)
          : e,
      );
    });
    req.end(body);
  });
}

/** Relay a session's NDJSON reply to this process's stdout/stderr; resolve to its exit code. */
async function relay(name: string, path: string, body: string): Promise<number> {
  let exit = 1;
  await call(name, path, body, (line) => {
    const msg: unknown = JSON.parse(line);
    if (typeof msg !== "object" || msg === null) return;
    if ("out" in msg && typeof msg.out === "string") STDIO.out(msg.out);
    else if ("err" in msg && typeof msg.err === "string") STDIO.err(msg.err);
    else if ("exit" in msg && typeof msg.exit === "number") exit = msg.exit;
  });
  return exit;
}

async function serve(name: string, scale: number): Promise<number> {
  mkdirSync(STATE_DIR, { recursive: true });
  const sock = socketPath(name);
  if (existsSync(sock)) {
    const alive = await call(name, "/ping", "", () => undefined).then(
      () => true,
      () => false,
    );
    if (alive) throw new UsageError(`session "${name}" is already served at ${sock}`);
    unlinkSync(sock);
  }
  const playwright = loadPlaywright();
  const browser = await playwright.chromium.launch();
  const context = await browser.newContext({ deviceScaleFactor: scale });
  const live: Live = { playwright, browser, context, page: await context.newPage(), watch: watch(context), session: true };
  let queue: Promise<void> = Promise.resolve();
  let closing = false;
  // The first reason to stop wins: closing the browser fires "disconnected" too.
  const shutdown = async (code: number): Promise<void> => {
    if (closing) return;
    closing = true;
    server.close();
    if (existsSync(sock)) unlinkSync(sock);
    await browser.close().catch(() => undefined);
    process.exit(code);
  };
  const server = createServer({ requestTimeout: 0 }, (req, res) => {
    let body = "";
    req.setEncoding("utf8");
    req.on("data", (chunk: string) => (body += chunk));
    req.on("end", () => {
      if (req.url === "/ping") {
        res.end("ok\n");
        return;
      }
      if (req.url === "/stop") {
        res.end(`${JSON.stringify({ err: `stopped session "${name}"` })}\n${JSON.stringify({ exit: 0 })}\n`, () => void shutdown(0));
        return;
      }
      res.setHeader("content-type", "application/x-ndjson");
      const io: Io = { out: (line) => res.write(`${JSON.stringify({ out: line })}\n`), err: (line) => res.write(`${JSON.stringify({ err: line })}\n`) };
      const finish = (code: number): void => {
        res.end(`${JSON.stringify({ exit: code })}\n`);
      };
      queue = queue.then(async () => {
        try {
          const request: unknown = JSON.parse(body);
          if (typeof request !== "object" || request === null || !("argv" in request) || !("cwd" in request)) throw new UsageError("bad request");
          const { argv, cwd } = request;
          if (!Array.isArray(argv) || typeof cwd !== "string" || !("env" in request) || typeof request.env !== "object" || request.env === null) throw new UsageError("bad request");
          const words = argv.filter((w): w is string => typeof w === "string");
          const cmd = parse(words, cwd);
          if (cmd.kind !== "run") throw new UsageError("a session only runs steps");
          if (cmd.opts.scale !== scale) throw new UsageError(`session "${name}" was served with --scale ${String(scale)}; restart it with --scale ${String(cmd.opts.scale)}`);
          // Runs are one at a time, so --js and --script code can see the caller's cwd and env, as
          // they would without a session.
          const strings = (from: object): Record<string, string> =>
            Object.fromEntries(Object.entries(from).filter((entry): entry is [string, string] => typeof entry[1] === "string"));
          const env = strings(request.env);
          const own = { cwd: process.cwd(), env: strings(process.env) };
          const adopt = (to: { cwd: string; env: Record<string, string> }): void => {
            for (const key of Object.keys(process.env)) if (!(key in to.env)) Reflect.deleteProperty(process.env, key);
            Object.assign(process.env, to.env);
            process.chdir(to.cwd);
          };
          adopt({ cwd, env });
          try {
            finish(await execute(cmd.steps, cmd.opts, live, io));
          } finally {
            adopt(own);
          }
        } catch (e) {
          io.err(e instanceof Error ? e.message : String(e));
          finish(e instanceof UsageError ? 2 : 1);
        }
      });
    });
  });
  browser.on("disconnected", () => {
    if (closing) return;
    STDIO.err(`session "${name}": the browser went away`);
    void shutdown(1);
  });
  process.on("SIGINT", () => void shutdown(0));
  process.on("SIGTERM", () => void shutdown(0));
  await new Promise<void>((done) => server.listen(sock, done));
  STDIO.out(JSON.stringify({ session: name, socket: sock, pid: process.pid }));
  STDIO.err(`serving session "${name}"; use --session ${name}, stop with: node ${SCRIPT} stop ${name}`);
  return await new Promise<number>(() => undefined);
}

// ----------------------------------------------------------------------------------------- main

async function main(argv: readonly string[]): Promise<number> {
  const cmd = parse(argv, process.cwd());
  switch (cmd.kind) {
    case "help":
      STDIO.out(HELP);
      return 0;
    case "serve":
      return await serve(cmd.name, cmd.scale);
    case "stop":
      return await relay(cmd.name, "/stop", "");
    case "run":
      return cmd.session === false ? await runLocal(cmd.steps, cmd.opts) : await relay(cmd.session, "/run", JSON.stringify({ argv, cwd: process.cwd(), env: process.env }));
  }
}

main(process.argv.slice(2)).then(
  (code) => {
    process.exitCode = code;
  },
  (e: unknown) => {
    STDIO.err(e instanceof UsageError ? `browser.ts: ${e.message}` : e instanceof Error ? (e.stack ?? e.message) : String(e));
    process.exitCode = e instanceof UsageError ? 2 : 1;
  },
);
