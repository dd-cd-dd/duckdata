// run_sql's answer from rows as the engine sends them: the values as JSON, the cell text, and what
// a cut says. (Here, not in tools/: that folder is the tools.)

import { expect, test } from "vite-plus/test";
import { DEFINITIONS } from "./definitions";
import type { Result } from "./protocol";
import { answer as typed, cells, markdown as print } from "./tools/run_sql";

const column = (name: string, type = "VARCHAR") => ({ name, type });

/** The answer as the host gets it (checked against its schema), and its markdown. */
const answer = (result: Result) => {
  const output = DEFINITIONS.run_sql.output.parse(typed(result));
  return { ...output, markdown: print(output), texts: cells(output) };
};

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
  const { markdown, rows, texts, note, complete } = answer(result);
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
  expect(complete).toBe(true);
  expect(texts[1]).toEqual(["NULL", "'NULL'", String.raw`{'k': 'it\'s'}`, "-inf"]);
  expect(rows).toEqual([
    [42, "a|b\nc", [1, null], "nan"],
    [null, "NULL", { k: "it's" }, "-inf"],
    [1, "", [], 1.5],
  ]);
});

test("rows past the engine's limit, or past an answer, are left out and said so first", () => {
  const read: Result = {
    columns: [column("i", "INTEGER")],
    rows: Array.from({ length: 1000 }, (_, i) => [i]),
    truncated: true,
  };
  expect(answer(read).complete).toBe(false);
  expect(answer(read).note).toBe(
    "The first 1,000 rows of more than 1,000: the rest were not read. Aggregate, or page with LIMIT and OFFSET.",
  );
  const wide: Result = {
    columns: [column("s")],
    rows: Array.from({ length: 1000 }, () => ["x".repeat(500)]),
    truncated: false,
  };
  const { markdown, rows, note } = answer(wide);
  expect(markdown.length).toBeLessThanOrEqual(90_000 + note.length + 1);
  expect(JSON.stringify(rows).length).toBeLessThanOrEqual(90_000);
  expect(note).toMatch(/^The first 178 rows of 1,000: the rest would not fit in one answer\./);
  expect(markdown.split("\n")).toHaveLength(rows.length + 3);
});
