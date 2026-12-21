// run_sql: the rows of DuckDB SQL as typed values (DEFINITIONS.run_sql.output), and one markdown
// table printed from them, which the View draws as it is. The model and the user see the same
// rows, the same cell text and the same note saying what was left out. Bounded at every step: the
// engine reads at most MAX_ROWS rows, the rows stop at the one whose markdown or JSON would pass
// MAX_CHARS, and a cell stops at MAX_CELL: a string at that many characters, a LIST, STRUCT or MAP
// at its first items within that much JSON (`cut` says how much was left out, as the text does).

import type { z } from "zod";
import type { Cell, Result } from "../protocol";
import { DEFINITIONS, type Json } from "../definitions";
import { fit } from "../sandbox";
import { defineTool } from "../tool";
import View from "./RunSql.svelte";

/** Rows the engine reads; past these the query is not read on. */
const MAX_ROWS = 1000;
/** The rows' room in an answer: Claude takes 100,000 characters of an app tool's text. */
const MAX_CHARS = 90_000;
/** A cell is cut here, so one huge value cannot take the whole answer. */
const MAX_CELL = 1000;

export type Table = z.output<typeof DEFINITIONS.run_sql.output>;

/** A cell as JSON carries it: an integer while exact, else its digits; DuckDB's nan and inf. */
const json = (value: Cell): Json => {
  if (typeof value === "bigint") {
    const near = Number(value);
    return Number.isSafeInteger(near) ? near : String(value);
  }
  if (typeof value === "number" && !Number.isFinite(value)) {
    return Number.isNaN(value) ? "nan" : value > 0 ? "inf" : "-inf";
  }
  if (Array.isArray(value)) return value.map(json);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, json(item)]));
  }
  return value;
};

/** A value inside a list or struct, as DuckDB casts one to VARCHAR: strings quoted. */
const inner = (value: Json): string =>
  typeof value === "string" ? `'${value.replaceAll("'", String.raw`\'`)}'` : text(value);

/** A cell's text as DuckDB spells it: NULL, and nan or inf as json() wrote them. */
function text(value: Json): string {
  if (value === null) return "NULL";
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return `[${value.map(inner).join(", ")}]`;
  return `{${Object.entries(value)
    .map(([key, item]) => `'${key}': ${inner(item)}`)
    .join(", ")}}`;
}

/** A cell's text: one line, then how many more characters it had (`more`, as `cut` has it). */
function cellText(value: Json, more: number): string {
  const whole = text(value)
    .replaceAll("\n", String.raw`\n`)
    .replaceAll("\r", String.raw`\r`);
  // A string that would read as NULL, as nothing, or with its edge spaces lost, as a SQL literal.
  const literal =
    typeof value === "string" && (whole === "NULL" || whole === "" || whole.trim() !== whole);
  const shown = literal ? `'${whole}'` : whole;
  return more === 0 ? shown : `${shown}…(+${String(more)} chars)`;
}

const line = (cells: readonly string[]): string =>
  `| ${cells.map((cell) => cell.replaceAll("|", String.raw`\|`)).join(" | ")} |`;
const count = (n: number, one: string): string =>
  `${n.toLocaleString("en-US")} ${one}${n === 1 ? "" : "s"}`;
const header = (columns: Table["columns"]): string[] => [
  line(columns.map(({ name, type }) => `${name} (${type})`)),
  line(columns.map(() => "---")),
];

/** Each kept row's cells as text: what the markdown holds and the View draws. */
export const cells = ({ rows, cut }: Table): string[][] => {
  const more = new Map(
    cut.map(({ row, column, chars }) => [`${String(row)},${String(column)}`, chars]),
  );
  return rows.map((row, r) =>
    row.map((value, c) => cellText(value, more.get(`${String(r)},${String(c)}`) ?? 0)),
  );
};

/** The answer as the model reads it: the note, then the table. */
export const markdown = (table: Table): string =>
  [
    table.note,
    ...(table.columns.length === 0 ? [] : header(table.columns)),
    ...cells(table).map(line),
  ].join("\n");

/** The answer from what the engine read: each row kept while its markdown and JSON fit. */
export function answer({ columns, rows, truncated }: Result): Table {
  let room = MAX_CHARS - header(columns).join("\n").length;
  let jsonRoom = MAX_CHARS;
  const kept: Json[][] = [];
  const cut: Table["cut"] = [];
  for (const row of rows) {
    const cuts: Table["cut"] = [];
    const values = row.map((value, column): Json => {
      const typed = json(value);
      if (typeof typed === "string") {
        if (typed.length <= MAX_CELL) return typed;
        cuts.push({ row: kept.length, column, chars: typed.length - MAX_CELL });
        return typed.slice(0, MAX_CELL);
      }
      if (typed === null || typeof typed !== "object") return typed;
      const size = JSON.stringify(typed).length;
      if (size <= MAX_CELL) return typed;
      // Its first items, a string among them cut; always at least [] or {}, which fit.
      const start = fit(typed, MAX_CELL).value ?? (Array.isArray(typed) ? [] : {});
      cuts.push({ row: kept.length, column, chars: size - JSON.stringify(start).length });
      return start;
    });
    const more = new Map(cuts.map(({ column, chars }) => [column, chars]));
    const texts = values.map((value, column) => cellText(value, more.get(column) ?? 0));
    room -= line(texts).length + 1;
    jsonRoom -= JSON.stringify(values).length + 1;
    if (room < 0 || jsonRoom < 0) break;
    kept.push(values);
    cut.push(...cuts);
  }
  const complete = kept.length === rows.length && !truncated;
  const note =
    columns.length === 0
      ? "The SQL ran; its last statement returns no columns."
      : rows.length === 0
        ? `No rows; ${count(columns.length, "column")}.`
        : complete
          ? `${count(kept.length, "row")}.`
          : `The first ${count(kept.length, "row")} of ${truncated ? "more than " : ""}${rows.length.toLocaleString("en-US")}: ` +
            `the rest ${kept.length < rows.length ? "would not fit in one answer" : "were not read"}. ` +
            "Aggregate, or page with LIMIT and OFFSET.";
  const values =
    cut.length > 0
      ? ` Values over ${count(MAX_CELL, "character")} end in …(+N chars): read the rest with substr or list_slice.`
      : "";
  return {
    note: note + values,
    complete,
    columns: columns.map(({ name, type }) => ({ name, type })),
    rows: kept,
    cut,
  };
}

export default defineTool({
  name: "run_sql",
  input: DEFINITIONS.run_sql.input,
  output: DEFINITIONS.run_sql.output,
  run: async ({ sql }, { query, signal }) => {
    const output = answer(await query(sql, { limit: MAX_ROWS, signal }));
    return { output, shown: output };
  },
  text: markdown,
  View,
});
