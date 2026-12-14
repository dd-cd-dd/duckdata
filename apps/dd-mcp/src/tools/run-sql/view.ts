// run_sql in the view: the agent's SQL on the data layer, its rows as a markdown table up to what
// one answer carries, and every row in a saved file when they do not fit or the agent asked for
// one. Nothing is cut: what does not fit in the answer is in the file, and the answer says how to
// page it. Work still going when an app tool's time is up goes on in the view and lands in the
// file. README.md beside this file is the contract, with the measurements behind it.

import { type Lake, LakeError, type Result, type Run, sql as literal } from "../../data/client";
import { type Column, ownName, type Replies, type Row, valueText } from "../../data/protocol";
import { implementTool, OutOfTime, Stopped } from "../../view/tool";
import {
  ANSWER_CHARS,
  cell,
  count,
  counted,
  next,
  ONE_ANSWER,
  PART_CHARS,
  textParts,
} from "../../answer";
import definition from "./tool";
import View from "./View.svelte";

/** What View draws: what became of the SQL, and the rows the agent was given (null for NULL). */
export interface Shown {
  readonly note: string;
  readonly columns: readonly Column[];
  readonly rows: readonly (readonly (string | null)[])[];
}

/** Rows asked of the worker at a time: it bounds one message, not what is read. */
const PAGE = 500;
/** How many of a saved file's rows its summary shows, as a sample of what SQL reads back. */
const PREVIEW = 10;
/**
 * The first page a hint asks for when no row has been shown to size it by: a page that does not
 * fit is itself saved and paged, so this sets only how many calls reading the rows takes.
 */
const FIRST_PAGE = 100;
/**
 * What an answer keeps for its note beside the table: the longest note is about 700 characters
 * and names its file at most four times, which `budget` adds.
 */
const NOTE_CHARS = 1_000;
const budget = (name: string): number => ANSWER_CHARS - NOTE_CHARS - 4 * name.length;
/** A saved file's name in SQL text: what a run waits for while a save of it is under way. */
const SAVED_NAME = /[\w-]+\.(?:parquet|csv|json)\b/;
/**
 * The Web Lock a run holds while work it left going is still to land in its file, so a run in
 * another view of the conversation, which shares the origin's files, can wait for it.
 */
const LEFT_LOCK = "run_sql/left/";

/** Work a run left going in this view when its time was up, by the file it lands in. */
interface Left {
  /** What `stop` aborts: the data layer drops the query or save. */
  readonly stop: AbortController;
  readonly since: number;
  /** DuckDB's latest estimate for it, if it has given one. */
  readonly percent: () => number | undefined;
  /** Undefined once the file is whole (or the work was stopped), else why it failed. */
  readonly settled: Promise<string | undefined>;
  done: boolean;
}

/**
 * This view's left work. Every run waits for all of it first, as it would anyway behind it on the
 * view's one DuckDB connection, and so it can say what it is waiting for. A failure stays here
 * until a run that reads the file hears of it, as it would otherwise reach no one.
 */
const leftover = new Map<string, Left>();

const rowsOf = (n: number): string => counted(n, "row");
const messageOf = (error: unknown): string =>
  error instanceof Error ? error.message : String(error);
const estimate = (percent: number | undefined): string =>
  percent === undefined ? "" : `, ${String(Math.round(percent))}% done by DuckDB's estimate`;

/**
 * A value as a cell of the table: as valueText writes it, but a string that would read as
 * something else (NULL, empty, a space or tab at an end, or starting with a quote) as a SQL
 * literal, so SQL NULL and the string 'NULL' are told apart. Line breaks need no quotes: the cell
 * writes them as \n.
 */
const shownText = (value: Row[number]): string =>
  typeof value === "string" && /^(?:NULL)?$|^[ \t]|[ \t]$|^'/i.test(value)
    ? `'${value.replaceAll("'", "''")}'`
    : valueText(value);

/**
 * A markdown table of `columns` that takes rows while its text stays within `room` characters.
 * `add` reports whether every row it was given fitted; a row that does not fit, and every row
 * after it, is left out whole, never cut, and the first left out is kept as `over`, its values as
 * they came. With no room even for the header, `text` is empty.
 */
function tableOf(columns: readonly Column[], room: number) {
  const header = `| ${columns.map(({ name, type }) => cell(`${name} (${type})`)).join(" | ")} |\n|${" --- |".repeat(columns.length)}`;
  const lines = [header];
  const rows: (string | null)[][] = [];
  let used = header.length;
  let over: Row | undefined;
  return {
    add: (page: readonly Row[]): boolean => {
      for (const row of page) {
        const line = `| ${row.map((value) => cell(shownText(value))).join(" | ")} |`;
        if (over !== undefined || used + 1 + line.length > room) {
          over ??= row;
          return false;
        }
        used += 1 + line.length;
        lines.push(line);
        rows.push(row.map((value) => (value === null ? null : valueText(value))));
      }
      return true;
    },
    get text(): string {
      return header.length > room ? "" : lines.join("\n");
    },
    get over(): Row | undefined {
      return over;
    },
    rows,
  };
}

/**
 * `work`'s value, or undefined if the call's time runs out first (an OutOfTime reason), in which
 * case the work goes on. Any other stop (a cancel, the view closing) rejects with its reason.
 */
const within = <T>(
  work: Promise<T>,
  signal: AbortSignal,
): Promise<{ readonly value: T } | undefined> =>
  new Promise((resolve, reject) => {
    const stopped = (): void => {
      const reason: unknown = signal.reason;
      if (reason instanceof OutOfTime) resolve(undefined);
      else reject(reason instanceof Error ? reason : new Error(String(reason)));
    };
    work.then(
      (value) => {
        signal.removeEventListener("abort", stopped);
        resolve({ value });
      },
      (error: unknown) => {
        signal.removeEventListener("abort", stopped);
        reject(error instanceof Error ? error : new Error(String(error)));
      },
    );
    if (signal.aborted) stopped();
    else signal.addEventListener("abort", stopped, { once: true });
  });

/** Earlier work a run is still waiting for when its time runs out: its file, and how it is going. */
interface Going {
  readonly name: string;
  /** Whether it is this view's own left work, which `stop` can give up. */
  readonly here: boolean;
  readonly said: string;
}

/**
 * Before a run: wait for this view's left work, all of it (it holds the connection the run needs),
 * then for the saved files `sql` names that another view is still making, by its left-work lock or
 * its save. A failure of left work whose file `sql` reads is thrown, as the file lacks its rows.
 * Resolves with what is still going if the call's time ran out first.
 */
async function waitForEarlier(lake: Lake, sql: string, signal: AbortSignal): Promise<Going[]> {
  for (const [name, left] of leftover) {
    const failed = await within(left.settled, signal);
    if (failed === undefined) {
      return [...leftover].flatMap(([going, { done, since, percent }]) =>
        done
          ? []
          : [
              {
                name: going,
                here: true,
                said: `${going} (${count(Math.round((performance.now() - since) / 1000))} s so far${estimate(percent())})`,
              },
            ],
      );
    }
    if (failed.value === undefined || !sql.includes(name)) continue;
    leftover.delete(name);
    throw new Error(
      `an earlier run_sql was saving its rows in ${name} and failed, so the file does not hold them: ${failed.value}`,
    );
  }
  if (!SAVED_NAME.test(sql)) return [];
  for (;;) {
    // Without Web Locks or OPFS (an opaque frame) there is no other view's work to wait for.
    const held = "locks" in navigator ? ((await navigator.locks.query()).held ?? []) : [];
    const left = held.flatMap(({ name = "" }) =>
      name.startsWith(LEFT_LOCK) && sql.includes(name.slice(LEFT_LOCK.length))
        ? [name.slice(LEFT_LOCK.length)]
        : [],
    );
    const { changing } = await lake
      .files()
      .catch((): { readonly changing: readonly string[] } => ({ changing: [] }));
    const saving = changing.filter((name) => sql.includes(name) && !left.includes(name));
    if (left.length === 0 && saving.length === 0) return [];
    const waited = await within(
      left.length > 0
        ? Promise.all(
            left.map((name) =>
              navigator.locks.request(`${LEFT_LOCK}${name}`, { mode: "shared" }, () => undefined),
            ),
          )
        : new Promise((resolve) => setTimeout(resolve, 250)),
      signal,
    );
    if (waited === undefined) {
      return [...left, ...saving].map((name) => ({
        name,
        here: false,
        said: `${name} (by another view)`,
      }));
    }
  }
}

export default implementTool(definition, {
  run: async ({ sql, save_as, stop: giveUp }, { lake, signal, progress }) => {
    // The lake work's own signal: a cancel or the view closing stops it, but time running out
    // does not, so that the work goes on in the view and lands in a file.
    const stop = new AbortController();
    const cancel = (): void => {
      const reason: unknown = signal.reason;
      if (!(reason instanceof OutOfTime)) stop.abort(reason);
    };
    if (signal.aborted) cancel();
    else signal.addEventListener("abort", cancel, { once: true });
    // Work left going outlives the call, and its progress is no longer this call's to draw.
    let ended = false;
    let percent: number | undefined;
    const run: Run = {
      signal: stop.signal,
      progress: (estimated) => {
        percent = estimated;
        if (!ended) progress(estimated);
      },
    };

    const given = giveUp === undefined ? undefined : leftover.get(giveUp);
    const giving = given?.done === false ? given : undefined;
    giving?.stop.abort(new Stopped("run_sql was told to stop it"));
    const gaveUp =
      giveUp === undefined
        ? ""
        : giving === undefined
          ? `No work this view left going was saving ${giveUp}, so nothing was stopped. `
          : `Stopped the work that was saving ${giveUp}. `;

    const answer = (
      text: string,
      table = "",
      columns: readonly Column[] = [],
      rows: Shown["rows"] = [],
    ): { text: string; shown: Shown } => {
      const note = `${gaveUp}${text}`.trim();
      return {
        text: [note, table].filter((part) => part !== "").join("\n\n"),
        shown: { note, columns, rows },
      };
    };
    /** Why time ran out, as a sentence: "The app tool's 40 s were up." */
    const late = (): string => {
      const reason = messageOf(signal.reason);
      return `${reason.charAt(0).toUpperCase()}${reason.slice(1)}.`;
    };
    /** What an answer that leaves work going says of it: that later runs wait, and how to give it up. */
    const left = (name: string): string =>
      `A later run_sql here waits for it first. The file lands only while this view stays open: if it never appears, run the SQL again, narrower. To give it up:\n${next("run_sql", { sql: "select 1", stop: name })}`;
    /** The next page of a saved file: as many rows as were shown, less a tenth, as rows differ in length. */
    const pageOn = (name: string, offset: number, shown: number): string =>
      next("run_sql", {
        sql: `from '${name}' limit ${String(shown > 0 ? Math.max(Math.floor(shown * 0.9), 1) : FIRST_PAGE)} offset ${String(offset)}`,
      });
    /** Leave `saving` going past this call: later runs wait for it (`leftover`, LEFT_LOCK). */
    const leave = (name: string, saving: Promise<unknown>): void => {
      const entry: Left = {
        stop,
        since: performance.now(),
        percent: () => percent,
        settled: saving.then(
          () => undefined,
          (error: unknown) => (stop.signal.aborted ? undefined : messageOf(error)),
        ),
        done: false,
      };
      leftover.set(name, entry);
      if ("locks" in navigator) {
        void navigator.locks.request(`${LEFT_LOCK}${name}`, () => entry.settled);
      }
      void entry.settled.then((failed) => {
        entry.done = true;
        if (failed === undefined && leftover.get(name) === entry) leftover.delete(name);
      });
    };
    /**
     * Save `sql`'s rows in `name`, streamed by COPY. COPY takes one query, so SQL it cannot parse
     * (several statements, a `describe`) is run as a query whose kept rows are saved: a Parser
     * Error means nothing ran, and a real one comes back from the query in the SQL's own lines.
     */
    const saveSql = (name: string): Promise<Replies["save"]> =>
      lake.save(sql, name, run).catch(async (error: unknown) => {
        if (!(error instanceof LakeError && error.message.startsWith("Parser Error"))) throw error;
        return (await lake.query(sql, run)).save(name, run);
      });

    try {
      const going = await waitForEarlier(lake, sql, signal);
      if (going.length > 0) {
        const here = going
          .filter((g) => g.here)
          .map(({ name }) => next("run_sql", { sql, stop: name }));
        return answer(
          [
            `${late()} This query has not run: it waits for work earlier calls left going, still being saved in ${going.map(({ said }) => said).join(", ")}. Call again once that is done${here.length > 0 ? ", or give it up and run this:" : "."}`,
            ...here,
          ].join("\n"),
        );
      }

      // A file the agent named: the whole result goes into it, and the answer is its summary.
      if (save_as !== undefined) {
        const saving = saveSql(save_as);
        const saved = await within(saving, signal);
        if (saved === undefined) {
          leave(save_as, saving);
          return answer(
            `${late()} The save of ${save_as} goes on in the view${estimate(percent)}. ${left(save_as)}`,
          );
        }
        const { file, rows } = saved.value;
        const said = `Saved ${rowsOf(rows)} in ${save_as} (${count(file.bytes)} bytes).`;
        const preview = await within(lake.query(literal`from ${save_as} limit ${PREVIEW}`), signal);
        if (preview === undefined) return answer(said);
        const { columns } = preview.value;
        const table = tableOf(columns, budget(save_as));
        table.add((await preview.value.read(0, PREVIEW)).rows);
        return answer(
          table.text === ""
            ? `${said} Its ${count(columns.length)} columns are too many to show here.\n${next("run_sql", { sql: `describe from '${save_as}'` })}`
            : `${said} Its columns as SQL reads them back, and ${table.rows.length === rows ? "its rows" : `its first ${rowsOf(table.rows.length)}`}:`,
          table.text,
          columns,
          table.rows,
        );
      }

      // The rows themselves, as many as one answer carries; every row in a file if they do not fit.
      // SQL that is a whole saved file (a bare name, which SqlOrFile makes `from 'name'`) is paged
      // on that file rather than copied into another.
      const whole = /^from '([\w-]+\.(?:parquet|csv|json))'$/i.exec(sql)?.[1];
      const name = whole ?? ownName("result", "parquet", sql);
      /**
       * Every row of `result` into the file. If they outgrow DuckDB's memory (a COPY's "Out of
       * Memory Error", the kept rows' table's "could not allocate block"), the SQL is run again
       * straight into the file, which streams; `again` says so, as the rows' order may differ.
       */
      const keep = (result: Result): Promise<Replies["save"] & { readonly again: boolean }> =>
        result.save(name, run).then(
          (saved) => ({ ...saved, again: false }),
          async (error: unknown) => {
            if (!(
              error instanceof LakeError &&
              /Out of Memory Error|could not allocate/.test(error.message)
            )) {
              throw error;
            }
            return { ...(await saveSql(name)), again: true };
          },
        );
      const querying = lake.query(sql, run);
      const queried = await within(querying, signal);
      if (queried === undefined) {
        if (whole !== undefined) {
          stop.abort(new Stopped("time was up"));
          return answer(
            `${late()} ${whole} was still being read. Read it a page at a time:\n${pageOn(whole, 0, 0)}`,
          );
        }
        // Its result arrives after this call has ended, and is never released by the call's scope:
        // the save takes it over (the run-sql tests hold this).
        leave(name, querying.then(keep));
        return answer(
          `${late()} The query goes on in the view${estimate(percent)}, and every row it returns will be saved in ${name}. Read it once it lands:\n${pageOn(name, 0, 0)}\n${left(name)}`,
        );
      }
      const result = queried.value;
      const { columns } = result;
      const table = tableOf(columns, budget(name));
      let stored = 0;
      for (let fits = true; fits;) {
        const shown = table.rows.length;
        const read = await within(result.read(shown, PAGE), signal);
        if (read === undefined) {
          const so = `${late()} The query is still returning rows: ${shown === 0 ? "none is shown yet" : `the first ${rowsOf(shown)} are below`}, of ${count(stored)} so far.`;
          if (whole === undefined) leave(name, keep(result));
          return answer(
            whole === undefined
              ? `${so} Every row it returns is being saved in ${name}, which goes on in the view.\n${pageOn(name, shown, shown)}\n${left(name)}`
              : `${so} ${whole} holds every row:\n${pageOn(whole, shown, shown)}`,
            table.text,
            columns,
            table.rows,
          );
        }
        const page = read.value;
        fits = table.add(page.rows);
        stored = page.stored;
        if (fits && page.done && table.rows.length >= page.stored) {
          return answer(
            table.rows.length === 0 ? `No rows; ${counted(columns.length, "column")}.` : "",
            table.text,
            columns,
            table.rows,
          );
        }
      }

      // Too long for one answer: every row into the file, and how to read on.
      const shown = table.rows.length;
      const quote = (column: string): string => `"${column.replaceAll('"', '""')}"`;
      /**
       * How to read on from the file. Past the rows shown, the next page. A first row too long
       * for one answer is read column by column, from DuckDB's own text of each value in the file
       * (what substr cuts, which can differ from the view's: a TIMESTAMPTZ list is longer there):
       * a value too long for one answer in substr parts that each fit, the other columns in one
       * call, or, when no one value is too long, in two calls of half the columns each.
       */
      const readOn = async (again: boolean): Promise<string> => {
        if (table.text === "") return next("run_sql", { sql: `describe from '${name}'` });
        if (shown > 0) {
          return again
            ? `DuckDB had no memory to save the rows it had kept, so the SQL was run again into the file, and unless it has ORDER BY its rows may be in another order than those shown: read it from the start.\n${pageOn(name, 0, shown)}`
            : pageOn(name, shown, shown);
        }
        const texts = await lake.query(
          `select ${columns.map(({ name: column }) => `${quote(column)}::varchar`).join(", ")} from '${name}' limit 1`,
          run,
        );
        const [first = []] = (await texts.read(0, 1)).rows;
        const long = columns.flatMap(({ name: column }, i) => {
          const value = first[i];
          return typeof value === "string" &&
            (columns.length === 1 || cell(value).length + 2 > PART_CHARS)
            ? [{ i, column, parts: textParts(value), length: Array.from(value).length }]
            : [];
        });
        const rest = columns.filter((_, i) => !long.some((l) => l.i === i));
        const half = Math.ceil(rest.length / 2);
        const calls =
          long.length === 0 && rest.length > 1 ? [rest.slice(0, half), rest.slice(half)] : [rest];
        const select = (some: readonly Column[]): string =>
          next("run_sql", {
            sql: `select ${some.map(({ name: column }) => quote(column)).join(", ")} from '${name}' limit 1`,
          });
        return [
          ...long.flatMap(({ column, parts, length }) => [
            `${column} is ${counted(length, "character")}, read in ${counted(parts.length, "part")}:`,
            ...parts.map(({ start, length: part }) =>
              next("run_sql", {
                sql: `select substr(${quote(column)}::varchar, ${String(start)}, ${String(part)}) part from '${name}' limit 1`,
              }),
            ),
          ]),
          ...(rest.length === 0
            ? []
            : [calls.length > 1 ? "Half its columns at a time:" : "Its other columns:"]),
          ...calls.flatMap((some) => (some.length > 0 ? [select(some)] : [])),
        ].join("\n");
      };
      const what =
        table.text === ""
          ? `its ${count(columns.length)} columns alone are, so none is shown`
          : shown === 0
            ? "its first row alone is, so only the columns are below"
            : `the first ${rowsOf(shown)} are below`;
      const more = `The result is longer than ${ONE_ANSWER}: ${what}`;
      if (whole !== undefined) {
        // The file holds every row already: the query's own copy of them is let go.
        await result.release();
        return answer(
          `${more}. Every row is in ${whole}.\n${await readOn(false)}`,
          table.text,
          columns,
          table.rows,
        );
      }
      const saving = keep(result);
      const saved = await within(saving, signal);
      if (saved === undefined) {
        leave(name, saving);
        return answer(
          `${more}, of ${count(stored)} stored so far. ${late()} Every row is being saved in ${name}, which goes on in the view. Once it lands, read on:\n${shown === 0 && table.text !== "" ? next("run_sql", { sql: name }) : pageOn(name, shown, shown)}\n${left(name)}`,
          table.text,
          columns,
          table.rows,
        );
      }
      const { file, rows, again } = saved.value;
      return answer(
        `${more}, of ${rowsOf(rows)}. Every row is saved in ${name} (${count(file.bytes)} bytes).\n${await readOn(again)}`,
        table.text,
        columns,
        table.rows,
      );
    } finally {
      ended = true;
    }
  },
  View,
});
