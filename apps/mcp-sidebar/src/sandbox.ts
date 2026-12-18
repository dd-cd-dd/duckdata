// What execute's code worker does (execute.worker.ts only hands `serve` its global), and the JSON
// it and the page share. `run` evaluates the code's JavaScript (tools/execute.ts strips its types)
// as an async arrow of (tools, console), so it changes no global; `toJson` turns what the code
// returns or logs into JSON by Cell's rules; `fit` and `pretty` bound and print that JSON for the
// model. No DOM or worker globals here: the tests run it in Node, `serve` over a stand-in worker.

import type { Json, Level } from "./definitions";
import type { Done, FromCode, ToCode } from "./protocol";

/** The code is put between these, on its own first line, so its lines keep their numbers. */
export const PREFIX = "(async (tools, console) => {";
/** It names the code execute.ts, which its stack frames carry and a thrown error's line is read from. */
export const SUFFIX = "\n})\n//# sourceURL=execute.ts";

/** The console's room in all, and an entry's: an endless logger cannot flood the page. */
export const LOG_CHARS = 20_000;
const LOG_ENTRY = 2000;

const count = (n: number): string => n.toLocaleString("en-US");

/**
 * `value` as JSON by Cell's rules: a bigint is a number while exact, else its digits; NaN and
 * ±Infinity are "nan", "inf", "-inf"; a Date is its ISO string, an Error its name and message; a
 * Map is an object (or, if a key is not a string, its [key, value] pairs) and a Set an array;
 * undefined is left out of an object (null in an array, as JSON.stringify has it). A function, a
 * symbol or a cycle is refused by where it is (strict, a returned value), else named in its place
 * (a logged one). Undefined only for undefined.
 */
export function toJson(value: unknown, strict: boolean, path: string): Json | undefined {
  const ancestors = new Map<object, string>();
  const walk = (node: unknown, at: string): Json | undefined => {
    const odd = (what: string): Json => {
      if (strict) throw new TypeError(`${at} is ${what}`);
      return `[${what}]`;
    };
    switch (typeof node) {
      case "undefined":
        return undefined;
      case "string":
      case "boolean":
        return node;
      case "number":
        return Number.isFinite(node)
          ? node
          : Number.isNaN(node)
            ? "nan"
            : node > 0
              ? "inf"
              : "-inf";
      case "bigint": {
        const near = Number(node);
        return Number.isSafeInteger(near) ? near : String(node);
      }
      case "function":
        return odd("a function");
      case "symbol":
        return odd("a symbol");
      case "object":
        break;
    }
    if (node === null) return null;
    if (node instanceof Date)
      return Number.isNaN(node.getTime()) ? "Invalid Date" : node.toISOString();
    if (node instanceof Error) return `${node.name}: ${node.message}`;
    const seen = ancestors.get(node);
    if (seen !== undefined) return odd(`a cycle back to ${seen}`);
    ancestors.set(node, at);
    try {
      if (Array.isArray(node) || node instanceof Set) {
        const items: unknown[] = [...node];
        return items.map((item, i) => walk(item, `${at}[${String(i)}]`) ?? null);
      }
      const entries: [unknown, unknown][] =
        node instanceof Map ? [...node.entries()] : Object.entries(node);
      if (entries.some(([key]) => typeof key !== "string")) {
        return entries.map(([key, item], i) => [
          walk(key, `${at}[${String(i)}][0]`) ?? null,
          walk(item, `${at}[${String(i)}][1]`) ?? null,
        ]);
      }
      return Object.fromEntries(
        entries.flatMap(([key, item]) => {
          const name = String(key);
          const json = walk(
            item,
            /^[A-Za-z_$][\w$]*$/.test(name) ? `${at}.${name}` : `${at}[${JSON.stringify(name)}]`,
          );
          return json === undefined ? [] : [[name, json]];
        }),
      );
    } finally {
      ancestors.delete(node);
    }
  };
  return walk(value, path);
}

/** JSON on one line where it fits in 100 characters, else an item a line, indented by two. */
export function pretty(value: Json, indent = ""): string {
  const flat = JSON.stringify(value);
  if (value === null || typeof value !== "object" || indent.length + flat.length <= 100)
    return flat;
  const inner = `${indent}  `;
  const items = Array.isArray(value)
    ? value.map((item) => `${inner}${pretty(item, inner)}`)
    : Object.entries(value).map(
        ([key, item]) => `${inner}${JSON.stringify(key)}: ${pretty(item, inner)}`,
      );
  const [open, close] = Array.isArray(value) ? ["[", "]"] : ["{", "}"];
  return `${open}\n${items.join(",\n")}\n${indent}${close}`;
}

/**
 * The longest start of `value` whose JSON on one line has at most `room` characters, in the
 * order JSON prints it: everything up to the first thing that does not fit, which is cut (a
 * string to its first characters, an array or object to its first items), and nothing after it.
 * `cuts` says where, outermost first. Undefined when not even its start fits.
 */
export function fit(value: Json, room: number): { value: Json | undefined; cuts: string[] } {
  const cuts: string[] = [];
  let left = room;
  let full = false;
  const walk = (node: Json, at: string): Json | undefined => {
    const size = JSON.stringify(node).length;
    if (size <= left) {
      left -= size;
      return node;
    }
    if (typeof node === "string") {
      // JSON's escapes make a start's length grow by one or more a character: search for it.
      let [low, high] = [0, Math.min(node.length, left)];
      while (low < high) {
        const mid = Math.ceil((low + high) / 2);
        if (JSON.stringify(node.slice(0, mid)).length <= left) low = mid;
        else high = mid - 1;
      }
      if (low === 0) return undefined;
      left -= JSON.stringify(node.slice(0, low)).length;
      cuts.push(`${at}: the first ${count(low)} of ${count(node.length)} characters`);
      full = true;
      return node.slice(0, low);
    }
    if (node === null || typeof node !== "object" || left < 2) return undefined;
    left -= 2;
    const list = Array.isArray(node);
    const entries: [string, Json][] = list
      ? node.map((item, i) => [String(i), item])
      : Object.entries(node);
    const kept: [string, Json][] = [];
    for (const [key, item] of entries) {
      // A comma before every item but the first, and an object's key and colon.
      const extra = (kept.length > 0 ? 1 : 0) + (list ? 0 : JSON.stringify(key).length + 1);
      if (extra >= left) break;
      left -= extra;
      const fitted = walk(
        item,
        list
          ? `${at}[${key}]`
          : /^[A-Za-z_$][\w$]*$/.test(key)
            ? `${at}.${key}`
            : `${at}[${JSON.stringify(key)}]`,
      );
      if (fitted === undefined) {
        left += extra;
        break;
      }
      kept.push([key, fitted]);
      if (full) break;
    }
    if (kept.length < entries.length)
      cuts.push(
        `${at}: the first ${count(kept.length)} of ${count(entries.length)} ${list ? "items" : "keys"}`,
      );
    // Too big to fit whole, it was cut here or inside: nothing after it is kept.
    full = true;
    return list ? kept.map(([, item]) => item) : Object.fromEntries(kept);
  };
  const fitted = walk(value, "result");
  return { value: fitted, cuts: cuts.reverse() };
}

/** A value as console prints it: a string as it is, an Error its name and message, else JSON. */
function printed(value: unknown): string {
  if (typeof value === "string") return value;
  if (value instanceof Error) return `${value.name}: ${value.message}`;
  const json = toJson(value, false, "value");
  return json === undefined ? "undefined" : JSON.stringify(json);
}

/** A thrown value as the model reads it: as console prints it, and an Error's line in the code. */
function thrown(error: unknown): string {
  // The innermost frame in the code; its column is the stripped JavaScript's, so only the line.
  const line =
    error instanceof Error ? /\bexecute\.ts:(\d+):\d+/.exec(error.stack ?? "")?.[1] : undefined;
  return `${printed(error)}${line === undefined ? "" : ` (line ${line})`}`;
}

/**
 * Runs the code's JavaScript (PREFIX, the code with its types stripped, SUFFIX) with `tools`, one
 * function per name, each `call`, and a console whose entries go to `log` until LOG_CHARS are
 * spent. Resolves with what it returned as JSON, or why it failed; never rejects.
 */
export async function run(
  js: string,
  names: readonly string[],
  call: (name: string, args: unknown) => Promise<unknown>,
  log: (level: Level, text: string) => void,
): Promise<Done> {
  let room = LOG_CHARS;
  let dropped = 0;
  const write =
    (level: Level) =>
    (...values: unknown[]): void => {
      const text = values.map(printed).join(" ");
      if (room <= 0) {
        dropped += 1;
        return;
      }
      const kept = text.slice(0, Math.min(LOG_ENTRY, room));
      room -= kept.length;
      log(
        level,
        kept.length < text.length ? `${kept}…(+${String(text.length - kept.length)} chars)` : kept,
      );
    };
  const console = {
    log: write("log"),
    info: write("info"),
    warn: write("warn"),
    error: write("error"),
    debug: write("debug"),
  };
  const tools = Object.fromEntries(
    names.map((name) => [name, (args: unknown = {}) => call(name, args)]),
  );
  let value: unknown;
  try {
    // Indirect, so the code sees only globals and its two arguments, not this function's names.
    const code: unknown = globalThis.eval(js);
    if (typeof code !== "function") throw new TypeError("the code did not compile to a function");
    value = await Reflect.apply(code, undefined, [tools, console]);
  } catch (error) {
    return { ok: false, dropped, error: `the code threw ${thrown(error)}` };
  }
  try {
    const result = toJson(value, true, "result");
    return result === undefined ? { ok: true, dropped } : { ok: true, dropped, result };
  } catch (error) {
    const why = error instanceof Error ? error.message : String(error);
    return {
      ok: false,
      dropped,
      error: `what the code returned is not JSON: ${why}; return plain data`,
    };
  }
}

/**
 * The worker's side of protocol.ts over `scope`, its global: runs one `run` message's code, sends
 * each tool call the code makes to the page and resolves it with the page's answer, and sends each
 * console entry as it is written, then how the code ended.
 */
export function serve(scope: {
  readonly addEventListener: (
    type: "message",
    listener: (event: MessageEvent<ToCode>) => void,
  ) => void;
  readonly postMessage: (message: FromCode) => void;
}): void {
  let ids = 0;
  const waiting = new Map<number, (answer: Extract<ToCode, { kind: "answer" }>) => void>();
  scope.addEventListener("message", ({ data }) => {
    if (data.kind === "answer") {
      waiting.get(data.id)?.(data);
      waiting.delete(data.id);
      return;
    }
    const call = (name: string, args: unknown): Promise<unknown> =>
      new Promise((resolve, reject) => {
        const id = ++ids;
        waiting.set(id, (answer) => {
          if (answer.ok) resolve(answer.output);
          else reject(new Error(answer.text));
        });
        // Arguments structured clone cannot carry (a function) reject here, as DataCloneError.
        scope.postMessage({ kind: "call", id, name, args });
      });
    void run(data.js, data.names, call, (level, text) => {
      scope.postMessage({ kind: "log", level, text });
    }).then((done) => {
      scope.postMessage({ kind: "done", ...done });
    });
  });
}
