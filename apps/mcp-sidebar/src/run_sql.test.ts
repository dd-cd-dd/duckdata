// run_sql's answer from rows as the engine sends them: the values as JSON, the cell text, what a
// cut says, and that the markdown and the View's table hold the same rows. (Here, not in tools/:
// that folder is the tools.)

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

test("an integer past 2^53 is its digits, as JSON carries it exactly", () => {
  const { rows, markdown } = answer({
    columns: [column("h", "HUGEINT"), column("l", "BIGINT[]")],
    rows: [[2n ** 70n, [2n ** 53n - 1n, -(2n ** 53n)]]],
    truncated: false,
  });
  expect(rows).toEqual([["1180591620717411303424", [9007199254740991, "-9007199254740992"]]]);
  expect(JSON.parse(JSON.stringify(rows))).toEqual(rows);
  expect(markdown.split("\n")[3]).toBe(
    "| 1180591620717411303424 | [9007199254740991, '-9007199254740992'] |",
  );
});

test("no rows keeps the header, and no columns says the SQL ran", () => {
  expect(answer({ columns: [column("a")], rows: [], truncated: false }).markdown).toBe(
    "No rows; 1 column.\n| a (VARCHAR) |\n| --- |",
  );
  expect(answer({ columns: [], rows: [], truncated: false }).markdown).toBe(
    "The SQL ran; its last statement returns no columns.",
  );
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

test("a huge value is cut, and the note says how to read the rest", () => {
  const { rows, texts, cut, note } = answer({
    columns: [column("s")],
    rows: [["y".repeat(5000)]],
    truncated: false,
  });
  expect(texts[0]?.[0]).toBe(`${"y".repeat(1000)}…(+4000 chars)`);
  expect(rows[0]?.[0]).toBe("y".repeat(1000));
  expect(cut).toEqual([{ row: 0, column: 0, chars: 4000 }]);
  expect(note).toBe(
    "1 row. Values over 1,000 characters end in …(+N chars): read the rest with substr or list_slice.",
  );
  // The text counts what `cut` counts, its quotes and escapes aside, and shows every character kept.
  const edged = answer({
    columns: [column("s")],
    rows: [[` ${"y".repeat(1500)}`], ["\n".repeat(1200)]],
    truncated: false,
  });
  expect(edged.cut).toEqual([
    { row: 0, column: 0, chars: 501 },
    { row: 1, column: 0, chars: 200 },
  ]);
  expect(edged.texts.map(([text]) => text)).toEqual([
    `' ${"y".repeat(999)}'…(+501 chars)`,
    `${String.raw`\n`.repeat(1000)}…(+200 chars)`,
  ]);
});

test("a long LIST, STRUCT or MAP keeps its first items, and its row", () => {
  const ids = Array.from({ length: 20_000 }, (_, i) => `series_${String(i)}`);
  const struct = { a: "z".repeat(5000) };
  const { rows, cut, texts, complete, note } = answer({
    columns: [column("i", "INTEGER"), column("ids", "VARCHAR[]"), column("s", "STRUCT(a VARCHAR)")],
    rows: [[1, ids, struct]],
    truncated: false,
  });
  const [kept, start] = [rows[0]?.[1], rows[0]?.[2]];
  expect(Array.isArray(kept) && kept.length > 50 && kept.length < 200).toBe(true);
  expect(JSON.stringify(kept).length).toBeLessThanOrEqual(1000);
  expect(JSON.stringify(start).length).toBeLessThanOrEqual(1000);
  expect(cut).toEqual([
    { row: 0, column: 1, chars: JSON.stringify(ids).length - JSON.stringify(kept).length },
    { row: 0, column: 2, chars: JSON.stringify(struct).length - JSON.stringify(start).length },
  ]);
  expect(texts[0]?.[1]).toMatch(/^\['series_0', 'series_1', .*'\]…\(\+\d+ chars\)$/);
  expect(complete).toBe(true);
  expect(note).toBe(
    "1 row. Values over 1,000 characters end in …(+N chars): read the rest with substr or list_slice.",
  );
});
