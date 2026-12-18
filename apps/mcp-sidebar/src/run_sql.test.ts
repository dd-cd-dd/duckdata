// run_sql's answer from rows as the engine sends them: the cell text, what a cut says, and that the
// markdown and the View's table hold the same rows. (Here, not in tools/: that folder is the tools.)

import { expect, test } from "vite-plus/test";
import type { Result } from "./protocol";
import { answer } from "./tools/run_sql";

const column = (name: string, type = "VARCHAR") => ({ name, type });

test("a small result is the whole table, NULL apart from 'NULL'", () => {
  const result: Result = {
    columns: [column("n", "BIGINT"), column("s"), column("l", "INTEGER[]"), column("x", "DOUBLE")],
    rows: [
      [42n, "a|b\nc", [1, null], Number.NaN],
      [null, "NULL", { k: "it's" }, Number.NEGATIVE_INFINITY],
      [1n, "", [], 1.5],
    ],
    truncated: false,
  };
  const { markdown, rows, note } = answer("select …", result);
  expect(markdown).toBe(
    [
      "3 rows.",
      "| n (BIGINT) | s (VARCHAR) | l (INTEGER[]) | x (DOUBLE) |",
      "| --- | --- | --- | --- |",
      String.raw`| 42 | a\|b\nc | [1, NULL] | nan |`,
      String.raw`| NULL | 'NULL' | {'k': 'it\'s'} | -inf |`,
      "| 1 | '' | [] | 1.5 |",
    ].join("\n"),
  );
  expect(note).toBe("3 rows.");
  expect(rows[1]).toEqual(["NULL", "'NULL'", String.raw`{'k': 'it\'s'}`, "-inf"]);
});

test("no rows keeps the header, and no columns says the SQL ran", () => {
  expect(answer("", { columns: [column("a")], rows: [], truncated: false }).markdown).toBe(
    "No rows; 1 column.\n| a (VARCHAR) |\n| --- |",
  );
  expect(answer("", { columns: [], rows: [], truncated: false }).markdown).toBe(
    "The SQL ran; its last statement returns no columns.",
  );
});

test("rows past the engine's limit, or past an answer, are left out and said so first", () => {
  const read: Result = {
    columns: [column("i", "INTEGER")],
    rows: Array.from({ length: 1000 }, (_, i) => [i]),
    truncated: true,
  };
  expect(answer("", read).note).toBe(
    "The first 1,000 rows of more than 1,000: the rest were not read. Aggregate, or page with LIMIT and OFFSET.",
  );
  const wide: Result = {
    columns: [column("s")],
    rows: Array.from({ length: 1000 }, () => ["x".repeat(500)]),
    truncated: false,
  };
  const { markdown, rows, note } = answer("", wide);
  expect(markdown.length).toBeLessThanOrEqual(90_000 + note.length + 1);
  expect(note).toMatch(/^The first 178 rows of 1,000: the rest would not fit in one answer\./);
  expect(markdown.split("\n")).toHaveLength(rows.length + 3);
});

test("a huge value is cut, and the note says how to read the rest", () => {
  const { rows, note } = answer("", {
    columns: [column("s")],
    rows: [["y".repeat(5000)]],
    truncated: false,
  });
  expect(rows[0]?.[0]).toBe(`${"y".repeat(1000)}…(+4000 chars)`);
  expect(note).toBe(
    "1 row. Values over 1,000 characters end in …(+N chars): read the rest with substr.",
  );
});
