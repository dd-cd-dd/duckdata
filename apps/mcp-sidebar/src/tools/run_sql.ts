// run_sql: the rows of DuckDB SQL as one markdown table, which the View draws as it is. The model
// and the user see the same rows, the same cell text and the same note saying what was left out.
// Bounded at every step: the engine reads at most MAX_ROWS rows, the table stops at the row that
// would pass MAX_CHARS, and a cell stops at MAX_CELL characters.

import type { Cell, Result } from "../protocol";
import { DEFINITIONS } from "../definitions";
import { defineTool } from "../tool";
import View from "./RunSql.svelte";

/** Rows the engine reads; past these the query is not read on. */
const MAX_ROWS = 1000;
/** The table's room in an answer: Claude takes 100,000 characters of an app tool's text. */
const MAX_CHARS = 90_000;
/** A cell's text is cut here, so one huge value cannot take the whole answer. */
const MAX_CELL = 1000;

/** The answer: the note, then the table, both as the model reads them and the View draws them. */
export interface Table {
  readonly sql: string;
  /** What the answer leaves out, or how many rows it holds. */
  readonly note: string;
  readonly columns: readonly { readonly name: string; readonly type: string }[];
  /** Each kept row's cells as text: NULL is the text NULL, a string that reads as one is 'NULL'. */
  readonly rows: readonly (readonly string[])[];
}

/** A value inside a list or struct, as DuckDB casts one to VARCHAR: strings quoted. */
const inner = (value: Cell): string =>
  typeof value === "string" ? `'${value.replaceAll("'", String.raw`\'`)}'` : text(value);

/** A cell's text: DuckDB's spellings (NULL, nan, inf), one line, at most MAX_CELL characters. */
function text(value: Cell): string {
  if (value === null) return "NULL";
  if (typeof value === "number") {
    if (Number.isNaN(value)) return "nan";
    if (!Number.isFinite(value)) return value > 0 ? "inf" : "-inf";
    return String(value);
  }
  if (typeof value === "boolean" || typeof value === "bigint") return String(value);
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return `[${value.map(inner).join(", ")}]`;
  return `{${Object.entries(value)
    .map(([key, item]) => `'${key}': ${inner(item)}`)
    .join(", ")}}`;
}

function cellText(value: Cell): string {
  const whole = text(value)
    .replaceAll("\n", String.raw`\n`)
    .replaceAll("\r", String.raw`\r`);
  // A string that would read as NULL, as nothing, or with its edge spaces lost, as a SQL literal.
  const literal =
    typeof value === "string" && (whole === "NULL" || whole === "" || whole.trim() !== whole);
  const shown = literal ? `'${whole}'` : whole;
  if (shown.length <= MAX_CELL) return shown;
  return `${shown.slice(0, MAX_CELL)}…(+${String(shown.length - MAX_CELL)} chars)`;
}

const line = (cells: readonly string[]): string =>
  `| ${cells.map((cell) => cell.replaceAll("|", String.raw`\|`)).join(" | ")} |`;
const count = (n: number, one: string): string =>
  `${n.toLocaleString("en-US")} ${one}${n === 1 ? "" : "s"}`;

/** The answer to `sql` from what the engine read, and its markdown. */
export function answer(
  sql: string,
  { columns, rows, truncated }: Result,
): Table & { markdown: string } {
  const header = [
    line(columns.map(({ name, type }) => `${name} (${type})`)),
    line(columns.map(() => "---")),
  ];
  let room = MAX_CHARS - header.join("\n").length;
  const kept: string[][] = [];
  const lines: string[] = [];
  let cut = false;
  for (const row of rows) {
    const cells = row.map(cellText);
    const written = line(cells);
    room -= written.length + 1;
    if (room < 0) break;
    cut ||= cells.some((cell) => cell.length > MAX_CELL);
    kept.push(cells);
    lines.push(written);
  }
  const all = kept.length === rows.length && !truncated;
  const note =
    columns.length === 0
      ? "The SQL ran; its last statement returns no columns."
      : rows.length === 0
        ? `No rows; ${count(columns.length, "column")}.`
        : all
          ? `${count(kept.length, "row")}.`
          : `The first ${count(kept.length, "row")} of ${truncated ? "more than " : ""}${rows.length.toLocaleString("en-US")}: ` +
            `the rest ${kept.length < rows.length ? "would not fit in one answer" : "were not read"}. ` +
            "Aggregate, or page with LIMIT and OFFSET.";
  const cells = cut
    ? ` Values over ${count(MAX_CELL, "character")} end in …(+N chars): read the rest with substr.`
    : "";
  const markdown = [note + cells, ...(columns.length === 0 ? [] : header), ...lines].join("\n");
  return {
    sql,
    note: note + cells,
    columns: columns.map(({ name, type }) => ({ name, type })),
    rows: kept,
    markdown,
  };
}

export default defineTool({
  name: "run_sql",
  input: DEFINITIONS.run_sql.input,
  run: async ({ sql }, { query, signal }) => {
    const { markdown, ...shown } = answer(sql, await query(sql, { limit: MAX_ROWS, signal }));
    return { text: markdown, shown };
  },
  View,
});
