// run_sql's run in Node, as the view runs it (implementTool's call, a scoped Lake on the Node
// build of the same duckdb-wasm, saved files in a temporary directory that SQL reads by name):
// what the agent reads of small, empty, odd, large and failing results, of a save, and of a call
// whose time runs out or that is cancelled.

import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { told } from "../../answer";
import { nextCalls, toolContext } from "../../test/fixtures";
import { ownName } from "../../data/protocol";
import { OutOfTime, Stopped, type ToolContext } from "../../view/tool";
import { ANSWER_CHARS } from "../../answer";
import tool from "./view";

/** Local work only: no lake, so these need no network. */
const local = await toolContext({ lake: false });

/** The answer's text, failing the test if the call did not succeed. */
const text = async (args: object, context: ToolContext = local): Promise<string> => {
  const outcome = await tool.call(args, context);
  if (outcome.kind !== "answered") throw new Error(outcome.text);
  nextCalls(outcome.text);
  return outcome.text;
};

/** What the agent reads of a call, answered or not. */
const read = async (args: object, context: ToolContext = local): Promise<string> => {
  const { kind, text: said } = await tool.call(args, context);
  nextCalls(said);
  return told("run_sql", kind, said);
};

/** The arguments of each `Next: run_sql {…}` in an answer, in order. */
const nexts = (said: string): Readonly<Record<string, unknown>>[] =>
  nextCalls(said).flatMap(({ tool: name, args }) => (name === "run_sql" ? [args] : []));

/** A context whose signal fires with `reason` after `ms`, sharing `local`'s Lake. */
const stopping = (reason: Stopped, ms: number): ToolContext => {
  const stop = new AbortController();
  setTimeout(() => {
    stop.abort(reason);
  }, ms);
  return { ...local, signal: stop.signal };
};
const timeUp = new OutOfTime("the app tool's 40 s were up");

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

  test("NULL, line breaks, pipes, lists and structs read unambiguously", async () => {
    const said = await text({
      sql: "select NULL::int n, 'a|b' || chr(10) || 'c' s, [1, 2] l, {'k': 'v'} st, ''::varchar e",
    });
    expect(said.split("\n").at(-1)).toBe("| NULL | a\\|b\\nc | [1, 2] | {'k': v} | '' |");
    // A string that would read as something else is written as a SQL literal.
    expect(
      (await text({ sql: "select 'NULL' a, ' x' b, '''x' c, 'it''s' d" })).split("\n").at(-1),
    ).toBe("| 'NULL' | ' x' | '''x' | it's |");
  });

  test("no rows still names the columns; a statement answers with DuckDB's own row", async () => {
    expect(await text({ sql: "select 1 a where false" })).toBe(
      "No rows; 1 column.\n\n| a (INTEGER) |\n| --- |",
    );
    expect(
      await text({ sql: "create or replace table t as select 1 a; insert into t values (2)" }),
    ).toMatch(/\| Count \(BIGINT\) \|\n\| --- \|\n\| 1 \|$/);
  });

  test("DuckDB's error comes back verbatim, for the agent to fix its SQL", async () => {
    expect(await read({ sql: "select nope from range(1)" })).toBe(
      [
        "run_sql failed:",
        'Binder Error: Referenced column "nope" not found in FROM clause!',
        'Candidate bindings: "range"',
        "",
        "LINE 1: select nope from range(1)",
        "               ^^^^",
      ].join("\n"),
    );
    expect(await read({ sql: "selec 1" })).toMatch(
      /^run_sql failed:\nParser Error: syntax error at or near "selec"/,
    );
    expect(await read({ sql: "  " })).toMatch(/^run_sql did not run; fix its arguments:\n.*empty/s);
  });

  test("a value in a list or struct is quoted only where DuckDB quotes it", async () => {
    // As DuckDB 2.0 casts them to VARCHAR (checked with its CLI): numbers, decimals and dates bare,
    // a string quoted only where it would be misread.
    const said = await text({
      sql: "select [1.5::decimal(4,1)] dl, [date '2024-01-01'] dd, ['a b', 'NULL', NULL, '', 'a,b', 'it''s'] s, {'t': time '12:00:00'} st",
    });
    expect(said.split("\n").at(-1)).toBe(
      "| [1.5] | [2024-01-01] | [a b, 'NULL', NULL, '', 'a,b', 'it\\'s'] | {'t': '12:00:00'} |",
    );
  });

  test("a saved file's bare name reads all of it", async () => {
    await text({ sql: "select 5 five", save_as: "bare-name.parquet" });
    expect(await text({ sql: "bare-name.parquet" })).toBe("| five (INTEGER) |\n| --- |\n| 5 |");
  });

  test("a saved file too long for one answer is paged where it is, not copied", async () => {
    await text({
      sql: "select i, md5(i::varchar) h from range(5000) t(i)",
      save_as: "big.parquet",
    });
    const said = await text({ sql: "big.parquet" });
    expect(said).toMatch(
      /^The result is longer than one answer \(100,000 characters\): the first [\d,]+ rows are below\. Every row is in big\.parquet\.\nNext: run_sql \{"sql":"from 'big\.parquet' limit \d+ offset \d+"\}\n\n\| i \(BIGINT\)/,
    );
    expect(said).not.toMatch(/result-/);
    const copy = ownName("result", "parquet", "from 'big.parquet'");
    expect(await read({ sql: `from '${copy}'` })).toMatch(
      /^run_sql failed:\nIO Error: No files found/,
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

  test("the same SQL saves to the same file; other SQL to another", async () => {
    const one = /result-[0-9a-f]{8}\.parquet/.exec(await text({ sql }))?.[0];
    const two = /result-[0-9a-f]{8}\.parquet/.exec(
      await text({ sql: `${sql} order by i desc` }),
    )?.[0];
    expect(one).toMatch(/^result-/);
    expect(two).toMatch(/^result-/);
    expect(one).not.toBe(two);
    expect(/result-[0-9a-f]{8}\.parquet/.exec(await text({ sql }))?.[0]).toBe(one);
  });

  test("a result too wide for even its header is saved and named, with none of it shown", async () => {
    const columns = Array.from(
      { length: 4000 },
      (_, i) => `${String(i)} as column_number_${String(i)}`,
    );
    const said = await text({ sql: `select ${columns.join(", ")}` });
    expect(said).toMatch(
      /its 4,000 columns alone are, so none is shown, of 1 row\. Every row is saved in result-[0-9a-f]{8}\.parquet \([\d,]+ bytes\)\.\nNext: run_sql \{"sql":"describe from 'result-[0-9a-f]{8}\.parquet'"\}$/,
    );
    expect(said).not.toContain("| ---");
  });
});

describe("save_as", () => {
  test("saves every row and answers with a summary: rows, size, columns, first rows", async () => {
    const said = await text({
      sql: "select i, 'x' || i s from range(25) t(i)",
      save_as: "numbers.csv",
    });
    expect(said).toMatch(
      /^Saved 25 rows in numbers\.csv \([\d,]+ bytes\)\. Its columns as SQL reads them back, and its first 10 rows:\n\n\| i \(BIGINT\) \| s \(VARCHAR\) \|/,
    );
    expect(said.split("\n").filter((line) => /^\| \d/.test(line))).toHaveLength(10);
    expect(await text({ sql: "select sum(i) from 'numbers.csv'" })).toMatch(/\| 300 \|$/);
  });

  test("several statements are saved from the last one's rows; a real parse error is the SQL's own", async () => {
    expect(
      await text({
        sql: "create or replace table m as select 7 a; from m",
        save_as: "several.parquet",
      }),
    ).toMatch(
      /^Saved 1 row in several\.parquet .*its rows:\n\n\| a \(INTEGER\) \|\n\| --- \|\n\| 7 \|$/s,
    );
    expect(await read({ sql: "selec 1", save_as: "bad.parquet" })).toMatch(
      /^run_sql failed:\nParser Error: syntax error at or near "selec"\n\nLINE 1: selec 1/,
    );
  });

  test("a file too wide for its header is summarised by its column count", async () => {
    const columns = Array.from(
      { length: 4000 },
      (_, i) => `${String(i)} as column_number_${String(i)}`,
    );
    expect(await text({ sql: `select ${columns.join(", ")}`, save_as: "wide.parquet" })).toMatch(
      /^Saved 1 row in wide\.parquet \([\d,]+ bytes\)\. Its 4,000 columns are too many to show here\.\nNext: run_sql \{"sql":"describe from 'wide\.parquet'"\}$/,
    );
  });

  test("a name the layer does not take, or an argument run_sql does not take, is refused", async () => {
    expect(await read({ sql: "select 1", save_as: "../x.parquet" })).toMatch(
      /^run_sql did not run; fix its arguments:\n.*save_as/s,
    );
    expect(await read({ sql: "select 1", format: "csv" })).toMatch(
      /^run_sql did not run; fix its arguments:\n.*"format"/s,
    );
  });
});

describe("time and cancelling", () => {
  test("a query still running when time is up goes on and lands in a file a later call waits for", async () => {
    const sql = "select count(*) n from range(1500000000)";
    const said = await text({ sql }, stopping(timeUp, 150));
    const file = /in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    expect(said).toMatch(/^The app tool's 40 s were up\. The query goes on in the view/);
    // The scope released nothing: the later call waits for the save and reads the count.
    expect(await text({ sql: `from '${file}'` })).toMatch(/\| 1500000000 \|$/);
  });

  test("rows still coming when time is up are shown so far, and every row lands in the file", async () => {
    // The first rows come at once, the rest only once the scan has hashed every number (3.7 s).
    const sql =
      "select range r from range(20000000) where range < 5000 or md5(range::varchar) = 'x'";
    const said = await text({ sql }, stopping(timeUp, 1500));
    const file = /saved in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    expect(said).toMatch(
      /^The app tool's 40 s were up\. The query is still returning rows: the first [\d,]+ rows? are below, of [\d,]+ so far\. Every row it returns is being saved in result-/,
    );
    expect(said).toMatch(/\n\| r \(BIGINT\) \|\n\| --- \|\n\| 0 \|/);
    expect(await text({ sql: `select count(*), max(r) from '${file}'` })).toMatch(
      /\| 5000 \| 4999 \|$/,
    );
    // Its hint is a bounded page that fits an answer, so following it copies nothing again.
    const [hint] = nexts(said);
    const offset = /offset (\d+)$/.exec(String(hint?.["sql"]))?.[1] ?? "";
    const next = await text(hint ?? {});
    expect(next).toMatch(/^\| r \(BIGINT\) \|\n/);
    expect(next.split("\n")[2]).toBe(`| ${offset} |`);
  });

  test("a save still running when time is up goes on, and a later call waits for it", async () => {
    const sql = "select count(*) n from range(1200000000)";
    const said = await text({ sql, save_as: "late.parquet" }, stopping(timeUp, 150));
    expect(said).toMatch(/The save of late\.parquet goes on in the view/);
    expect(await text({ sql: "from 'late.parquet'" })).toMatch(/\| 1200000000 \|$/);
  });

  test("a query left running that then fails is reported to the call that reads its file", async () => {
    const sql =
      "select max(case when i = 299999999 then error('late failure') else i end) from range(300000000) t(i)";
    const said = await text({ sql }, stopping(timeUp, 150));
    const file = /in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    expect(await read({ sql: `from '${file}'` })).toBe(
      `run_sql failed:\nan earlier run_sql was saving its rows in ${file} and failed, so the file does not hold them: Invalid Input Error: late failure`,
    );
  });

  test("a cancel stops the query, and the view's next query does not wait behind it", async () => {
    const outcome = await tool.call(
      { sql: "select count(*) from range(100000000000)" },
      stopping(new Stopped("the host cancelled the call"), 150),
    );
    expect(outcome).toEqual({ kind: "stopped", text: "the host cancelled the call" });
    const started = performance.now();
    expect(await text({ sql: "select 42 n" })).toMatch(/\| 42 \|$/);
    expect(performance.now() - started).toBeLessThan(3000);
  });
});

describe("work left going", () => {
  test("a query left before it answered hints a bounded page, which reads without a copy", async () => {
    // The sort holds back every row until it is done, so time runs out before the columns come.
    const sql = "select i, md5(i::varchar) h from range(3000000) t(i) order by h";
    const said = await text({ sql }, stopping(timeUp, 150));
    expect(said).toMatch(/The query goes on in the view/);
    const [hint] = nexts(said);
    expect(hint?.["sql"]).toMatch(/^from 'result-[0-9a-f]{8}\.parquet' limit 100 offset 0$/);
    const next = await text(hint ?? {});
    expect(next.split("\n").filter((line) => /^\| \d/.test(line))).toHaveLength(100);
    expect(next).not.toMatch(/result-/);
  });

  test("holds the view's DuckDB: a later query says it has not run, and `stop` gives the work up", async () => {
    const said = await text(
      { sql: "select count(*) from range(1000000000000)" },
      stopping(timeUp, 150),
    );
    const file = /saved in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    expect(said).toContain(`To give it up:\nNext: run_sql {"sql":"select 1","stop":"${file}"}`);
    const waiting = await text({ sql: "select 42 x" }, stopping(timeUp, 500));
    expect(waiting).toMatch(
      new RegExp(
        `^The app tool's 40 s were up\\. This query has not run: it waits for work earlier calls left going, still being saved in ${file} \\(\\d s so far.*\\)\\. Call again once that is done, or give it up and run this:\\nNext: run_sql \\{"sql":"select 42 x","stop":"${file}"\\}$`,
      ),
    );
    // Nothing was left going by the call that waited, so only the first is named.
    expect(waiting.match(/result-/g)).toHaveLength(2);
    const started = performance.now();
    expect(await text(nexts(waiting)[0] ?? {})).toBe(
      `Stopped the work that was saving ${file}.\n\n| x (INTEGER) |\n| --- |\n| 42 |`,
    );
    expect(performance.now() - started).toBeLessThan(5000);
    expect(await read({ sql: `from '${file}'` })).toMatch(
      /^run_sql failed:\nIO Error: No files found/,
    );
    expect(await text({ sql: "select 44 x", stop: file })).toMatch(
      /^No work this view left going was saving result-[0-9a-f]{8}\.parquet, so nothing was stopped\.\n\n\| x/,
    );
  });

  test("another view's left work is waited for by its lock", async () => {
    // A view of the same conversation holds run_sql/left/<file> until its file is whole.
    let land = (): void => undefined;
    const held = navigator.locks.request(
      "run_sql/left/elsewhere.parquet",
      () => new Promise<void>((resolve) => (land = resolve)),
    );
    await new Promise((resolve) => setTimeout(resolve, 10));
    const said = await text({ sql: "from 'elsewhere.parquet'" }, stopping(timeUp, 300));
    expect(said).toMatch(
      /This query has not run: .* still being saved in elsewhere\.parquet \(by another view\)\. Call again once that is done\.$/,
    );
    await text({ sql: "select 1 a", save_as: "elsewhere.parquet" });
    setTimeout(land, 300);
    const started = performance.now();
    expect(await text({ sql: "from 'elsewhere.parquet'" })).toMatch(/\| 1 \|$/);
    expect(performance.now() - started).toBeGreaterThan(250);
    await held;
  });

  test("its progress no longer reaches the call that left it", async () => {
    const seen: { readonly percent: number; readonly after: boolean }[] = [];
    let after = false;
    const said = await text(
      { sql: "select sum(hash(i)) s from range(3000000000) t(i)" },
      {
        ...stopping(timeUp, 1000),
        progress: (percent) => seen.push({ percent, after }),
      },
    );
    after = true;
    const file = /saved in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    await text({ sql: `from '${file}'` });
    expect(seen.some((p) => !p.after)).toBe(true);
    expect(seen.filter((p) => p.after)).toEqual([]);
  });
});

describe("rows too long for one answer", () => {
  test("a row longer than an answer gives its long values in parts, each a call that fits", async () => {
    // Pipes and line breaks take two characters each in a cell, so the parts are sized by that.
    const sql = "select 1 a, repeat('x|' || chr(10), 70000) s";
    const said = await text({ sql });
    const file = /saved in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
    expect(said).toMatch(
      /^The result is longer than one answer \(100,000 characters\): its first row alone is, so only the columns are below, of 1 row\. Every row is saved in result-[0-9a-f]{8}\.parquet \([\d,]+ bytes\)\.\ns is 210,000 characters, read in 4 parts:\nNext: run_sql /,
    );
    expect(said).not.toMatch(/offset/);
    expect(said.endsWith("| a (INTEGER) | s (VARCHAR) |\n| --- | --- |")).toBe(true);
    const calls = nexts(said);
    const parts = calls.slice(0, 4);
    expect(calls).toHaveLength(5);
    expect(said).toContain(
      `Its other columns:\nNext: run_sql {"sql":"select \\"a\\" from '${file}' limit 1"}`,
    );
    expect(await text(calls[4] ?? {})).toBe("| a (INTEGER) |\n| --- |\n| 1 |");
    let whole = "";
    for (const part of parts) {
      const answer = await text(part);
      expect(answer.length).toBeLessThanOrEqual(ANSWER_CHARS);
      expect(answer).not.toMatch(/result-/);
      whole += (answer.split("\n")[2] ?? "").slice(2, -2);
    }
    expect(whole).toBe("x\\|\\n".repeat(70000));
    expect(file).not.toBe("");
  });

  test("a long row after short ones: the hint pages to it, and that page names it", async () => {
    const said = await text({
      sql: "select i, if(i = 5, repeat('x', 150000), 'y') s from range(10) t(i)",
    });
    expect(said).toMatch(/the first 5 rows are below, of 10 rows\./);
    const [hint] = nexts(said);
    expect(hint?.["sql"]).toMatch(/limit 4 offset 5$/);
    expect(await text(hint ?? {})).toMatch(/\ns is 150,000 characters, read in 2 parts:\n/);
  });

  test.each([
    // DuckDB's text of each is longer, shorter or quoted otherwise than the view's own.
    [
      "a TIMESTAMPTZ list",
      "select list(timestamptz '2024-01-01 00:00:00.123456+00' + to_seconds(i)) v from range(6000) t(i)",
    ],
    ["a FLOAT list", "select list(i::float / 7) v from range(12000) t(i)"],
    ["a string that starts with a quote", "select repeat('''x |', 60000) v"],
  ])(
    "%s is read in parts cut from DuckDB's own text, each fitting and none empty",
    async (_, sql) => {
      const said = await text({ sql });
      const file = /saved in (result-[0-9a-f]{8}\.parquet)/.exec(said)?.[1] ?? "";
      const [whole] = await local.lake.rows(
        `select v::varchar v from '${file}'`,
        z.object({ v: z.string() }),
      );
      const length = Array.from(whole?.v ?? "").length;
      expect(length).toBeGreaterThan(ANSWER_CHARS);
      expect(said).toContain(`\nv is ${length.toLocaleString("en-US")} characters, read in `);
      let joined = "";
      for (const part of nexts(said)) {
        expect((await text(part)).length).toBeLessThanOrEqual(ANSWER_CHARS);
        const [row] = await local.lake.rows(String(part["sql"]), z.object({ part: z.string() }));
        expect(row?.part).not.toBe("");
        joined += row?.part ?? "";
      }
      expect(joined).toBe(whole?.v);
    },
  );
});

describe("a result that outgrows DuckDB's memory", () => {
  test("is saved by running the SQL into the file, and DuckDB's message is passed on", async () => {
    // A memory limit so small that both ways of saving fail shows the second was tried: the
    // message is the COPY's, not the kept rows' table's.
    const context = await toolContext({ lake: false });
    await text({ sql: "SET memory_limit = '4MB'" }, context);
    expect(
      await read({ sql: "select i, md5(i::varchar) h from range(1000000) t(i)" }, context),
    ).toMatch(/^run_sql failed:\nOut of Memory Error: failed to allocate/);
  });
});

describe("the lake", () => {
  test("is attached as `lake`, read by the published catalog", async () => {
    const context = await toolContext();
    expect(
      await text(
        { sql: "select count(*) n, min(year) first from lake.data.bls.ces.annual" },
        context,
      ),
    ).toMatch(/^\| n \(BIGINT\) \| first \(\w+\) \|\n\| --- \| --- \|\n\| \d{5,} \| 19\d\d \|$/);
  });
});
