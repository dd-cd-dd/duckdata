// How every tool's answer reads, written once: the one real limit, numbers in prose, pointers to
// the next call, values too long for one answer, and the opening that says how a call went. No DOM,
// Svelte or data layer: the server, the view and the tools' Node-tested code all import it.

/**
 * Claude takes at most this many characters of an app tool's result and drops the rest without
 * saying so (app-tools.md). An answer that can be longer says where the rest is (a saved file, an
 * offset to call again with) rather than being cut.
 */
export const ANSWER_CHARS = 100_000;

/** A number a tool says in its own words: en-US digits, whatever the browser's locale. */
export const count = (n: number | bigint): string => n.toLocaleString("en-US");

/** `n` and `noun`, plural unless there is one: "1 row", "33,152 rows". */
export const counted = (n: number | bigint, noun: string): string =>
  `${count(n)} ${noun}${n === 1 || n === 1n ? "" : "s"}`;

/** The one real limit, said the same way by every tool: "longer than one answer (100,000 characters)". */
export const ONE_ANSWER = `one answer (${count(ANSWER_CHARS)} characters)`;

/**
 * A pointer to another call, as the call itself: `Next: run_sql {"sql":"…"}`. The agent's next move
 * is a tool call, so it is given one it can send as is, with JSON's own escaping. A pointer is a
 * line of its own, with nothing after it, so every one matches `NEXT`.
 */
export const next = (tool: string, args: Readonly<Record<string, unknown>>): string =>
  `Next: ${tool} ${JSON.stringify(args)}`;

/** Every Next line of an answer: the tool, and its JSON arguments. */
export const NEXT = /^Next: (\w+) (\{.*\})$/gm;

/** A markdown table cell, as run_sql writes one: escaped only where the text would break a line. */
export const cell = (text: string): string =>
  text.replaceAll("|", "\\|").replaceAll("\n", "\\n").replaceAll("\r", "\\r");

/**
 * The most characters one value's cell may take in a run_sql answer of one row and one column,
 * which is how a value too long for one answer is read back in parts: that answer keeps 1,000
 * characters for its note and a few hundred for its header and file names (run-sql/view.ts), so
 * 90,000 leaves room to spare under ANSWER_CHARS.
 */
export const PART_CHARS = 90_000;

/**
 * `text` as the substr parts (`start` from 1, `length`, both in code points, as DuckDB's substr
 * counts them: `substr('e'||chr(769)||'x', 2, 1) = chr(769)`) whose cells each fit `room`: a value
 * too long for one answer, read in that many calls. `text` must be the very string the parts are
 * cut from (DuckDB's own text of the value). Each part is measured as `cell` writes it, and as if
 * run_sql wrote it as a SQL literal (its quotes, and a `'` doubled), which it does for a part that
 * starts with a quote or has a space at an end: never over, and exact for text with neither.
 */
export function textParts(
  text: string,
  room: number = PART_CHARS,
): { readonly start: number; readonly length: number }[] {
  const parts: { start: number; length: number }[] = [];
  let [start, length, used] = [1, 0, 0];
  for (const point of text) {
    const width = cell(point).length + (point === "'" ? 1 : 0);
    if (length > 0 && used + width > room - 2) {
      parts.push({ start, length });
      [start, length, used] = [start + length, 0, 0];
    }
    length += 1;
    used += width;
  }
  if (length > 0) parts.push({ start, length });
  return parts;
}

/**
 * How a call went: it answered; it did not run, as its arguments were refused (by the server's
 * check or the view's); it failed; or it was stopped (a cancel, the app tool's time, the view
 * closing).
 */
export type OutcomeKind = "answered" | "refused" | "failed" | "stopped";

/**
 * What the agent reads of a call, from the tool's own words: an answer as it is, anything else
 * after one fixed opening that names the tool. A view never sends an error result (Claude's docs
 * say one "might not contain your message", app-tools.md), so this opening is how the agent tells
 * a failure from an answer, and it is written here once, for the server and the view alike.
 */
export const told = (name: string, kind: OutcomeKind, text: string): string =>
  kind === "answered"
    ? text
    : kind === "refused"
      ? `${name} did not run; fix its arguments:\n${text}`
      : kind === "failed"
        ? `${name} failed:\n${text}`
        : `${name} was stopped: ${text}.`;
