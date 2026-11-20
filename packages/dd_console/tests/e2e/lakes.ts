// Lakes that a test makes and serves itself, for what the shared .lake cannot show: a lake swapped
// for another at the same URL, or a catalog that changes while the console is attached.

import { type ChildProcess, execFileSync, spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

/** The worktree root, where `uv run` finds the project's native DuckDB. */
export const REPO_ROOT = fileURLToPath(new URL("../../../../", import.meta.url));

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
 * Serve `dir` with tests/e2e/strict-server.ts on `port` until close() is called. The server looks
 * every file up again on each request, so `dir` may be a symlink that is swapped meanwhile.
 */
export async function serveLake(
  dir: string,
  port: number,
): Promise<{ url: string; close: () => void }> {
  const server: ChildProcess = spawn(
    process.execPath,
    [fileURLToPath(new URL("strict-server.ts", import.meta.url)), dir, String(port)],
    { stdio: "inherit" },
  );
  const url = `http://127.0.0.1:${String(port)}/`;
  const close = (): void => {
    server.kill();
  };
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const up = await fetch(`${url}__requests`).then(
      (response) => response.ok,
      () => false,
    );
    if (up) {
      return { url, close };
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  close();
  throw new Error(`strict-server did not start on port ${String(port)}`);
}
