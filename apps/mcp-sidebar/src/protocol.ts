// What the page and its engine worker say to each other. No DOM or worker globals here: both
// sides import it.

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
