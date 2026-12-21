// What the page and its workers say to each other: the engine worker (engine.ts) and execute's
// code worker (tools/execute.ts). No DOM or worker globals here: both sides import it.

import type { Json, Level } from "./definitions";

/** The docs' markdown, as kb/index.json (every file, its title and page URL) and kb/docs/**.md. */
export const KB = "https://mcp.mallard.fish/kb/";

/** A value of a result's cell, as plain data structured clone and JSON (bar bigint) both carry. */
export type Cell = null | boolean | number | bigint | string | Cell[] | { [field: string]: Cell };

export interface Column {
  readonly name: string;
  /** DuckDB's name for the type (BIGINT, STRUCT(a INTEGER)). */
  readonly type: string;
}

/** Run `sql`, keeping its first `limit` rows (1,000 if unsaid). */
export interface Request {
  readonly id: number;
  readonly sql: string;
  readonly limit?: number;
}

export interface Result {
  readonly columns: Column[];
  readonly rows: Cell[][];
  /** Whether the query had rows past `limit`, which were never read. */
  readonly truncated: boolean;
}

/** One per Request: the rows, or what DuckDB (or its start) said went wrong. */
export type Reply =
  | ({ readonly id: number; readonly ok: true } & Result)
  | { readonly id: number; readonly ok: false; readonly error: string };

/** How execute's code ended, and how many console entries were past its room. */
export type Done =
  | { readonly ok: true; readonly dropped: number; readonly result?: Json }
  | { readonly ok: false; readonly dropped: number; readonly error: string };

/** The page to a code worker: the code to run and the tools it may call, then each call's answer. */
export type ToCode =
  | { readonly kind: "run"; readonly js: string; readonly names: readonly string[] }
  | { readonly kind: "answer"; readonly id: number; readonly ok: true; readonly output: unknown }
  | { readonly kind: "answer"; readonly id: number; readonly ok: false; readonly text: string };

/**
 * A code worker to the page: a tool call to make, a console entry, at most once that the console
 * is full (later entries are dropped), and once, how it ended.
 */
export type FromCode =
  | { readonly kind: "call"; readonly id: number; readonly name: string; readonly args: unknown }
  | { readonly kind: "log"; readonly level: Level; readonly text: string }
  | { readonly kind: "full" }
  | ({ readonly kind: "done" } & Done);
