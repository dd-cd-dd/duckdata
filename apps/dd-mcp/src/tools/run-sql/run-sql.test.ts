// run_sql's run in Node, as the view runs it (implementTool's call, a scoped Lake on the Node
// build of the same duckdb-wasm, saved files in a temporary directory that SQL reads by name):
// what the agent reads of a small result, and of one too long for an answer.

import { describe, expect, test } from "vite-plus/test";
import { ANSWER_CHARS } from "../../answer";
import { nextCalls, toolContext } from "../../test/fixtures";
import tool from "./view";

/** Local work only: no lake, so these need no network. */
const local = await toolContext();

/** The answer's text, failing the test if the call did not succeed. */
const text = async (args: object): Promise<string> => {
  const outcome = await tool.call(args, local);
  if (outcome.kind !== "answered") throw new Error(outcome.text);
  nextCalls(outcome.text);
  return outcome.text;
};

describe("rows in the answer", () => {
  test("a small result is a markdown table headed by names and types", async () => {
    expect(await text({ sql: "select i, i * 1.5 half, 'n' || i s from range(3) t(i)" })).toBe(
      [
        "| i (BIGINT) | half (DECIMAL(21,1)) | s (VARCHAR) |",
        "| --- | --- | --- |",
        "| 0 | 0.0 | n0 |",
        "| 1 | 1.5 | n1 |",
        "| 2 | 3.0 | n2 |",
      ].join("\n"),
    );
  });
});

describe("a result longer than one answer", () => {
  const sql = "select i, md5(i::varchar) h from range(200000) t(i)";

  test("shows its first rows, saves every row, and says how to page on", async () => {
    const said = await text({ sql });
    expect(said.length).toBeLessThanOrEqual(ANSWER_CHARS);
    const [note = "", hint = ""] = said.split("\n");
    const [, shown = "", file = ""] =
      /the first ([\d,]+) rows .*saved in (result-[0-9a-f]{8}\.parquet) /.exec(note) ?? [];
    expect(note).toMatch(
      /^The result is longer than one answer \(100,000 characters\): the first [\d,]+ rows are below, of 200,000 rows\. Every row is saved in result-[0-9a-f]{8}\.parquet \([\d,]+ bytes\)\.$/,
    );
    const [, limit = "", offset = ""] =
      /^Next: run_sql \{"sql":"from '[^']+' limit (\d+) offset (\d+)"\}$/.exec(hint) ?? [];
    const first = Number(shown.replaceAll(",", ""));
    expect(first).toBeGreaterThan(1000);
    expect([Number(limit), Number(offset)]).toEqual([Math.floor(first * 0.9), first]);
    // The table holds exactly the rows the note says, the last of them whole.
    const rows = said.split("\n").filter((line) => /^\| \d/.test(line));
    expect(rows.length).toBe(first);
    expect(rows.at(-1)).toMatch(new RegExp(`^\\| ${String(first - 1)} \\| [0-9a-f]{32} \\|$`));
    // The next page comes from the file, starting where the answer stopped.
    const next = await text({ sql: `from '${file}' limit ${limit} offset ${offset}` });
    expect(next.split("\n")[2]).toMatch(new RegExp(`^\\| ${String(first)} \\| [0-9a-f]{32} \\|$`));
    expect(await text({ sql: `select count(*) n, count(distinct h) d from '${file}'` })).toMatch(
      /\| 200000 \| 200000 \|$/,
    );
  });
});
