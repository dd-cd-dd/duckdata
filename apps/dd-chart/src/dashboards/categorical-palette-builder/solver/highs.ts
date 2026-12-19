// HiGHS, the linear and mixed-integer solver, fetched from a CDN the first time it is asked for: it
// is no dependency of the app and no part of its bundle. The page downloads and compiles it once; a
// worker runs it, because a solve blocks its thread until it ends and the only way to stop one
// early is to end that thread. A new worker starts from the compiled module, without the network.

const VERSION = "1.16.1";
const HOST = "cdn.jsdelivr.net";
const BUILD = `https://${HOST}/npm/highs@${VERSION}/build/`;
/** The SHA-384 of each file as npm published it: the browser refuses any other bytes. */
const INTEGRITY = {
  "highs.mjs": "sha384-YzmVe1DD1dKDR5dVdWmZOAkne7QXHks55c3A0oYlmbo2WrA+slCn+28MiN6ANBq+",
  "highs.wasm": "sha384-bq2iOChdtAyf7VYBOTC6LCOXN6AsHCKLIglLrVTtMgR27qk6SIZaKex/0eObg8oc",
} as const;
/** The two files are 1.3 MB compressed, so a connection that needs longer than this has stalled. */
const DOWNLOAD_MS = 60_000;

/**
 * A linear program as arrays: the best value of `colCost` · x with every x between its column
 * bounds and every row of the matrix · x between its row bounds. An absent bound is ±Infinity.
 */
export interface SparseProgram {
  readonly numCols: number;
  readonly numRows: number;
  readonly sense: "minimise" | "maximise";
  readonly colCost: Float64Array;
  readonly colLower: Float64Array;
  readonly colUpper: Float64Array;
  readonly rowLower: Float64Array;
  readonly rowUpper: Float64Array;
  /**
   * By rows ("csr") or by columns ("csc"): line i holds entries starts[i] to starts[i + 1], so
   * `starts` is one longer than there are lines. `indices` are the entries' places on the other axis.
   */
  readonly matrix: {
    readonly format: "csr" | "csc";
    readonly numRows: number;
    readonly numCols: number;
    readonly starts: Int32Array;
    readonly indices: Int32Array;
    readonly values: Float64Array;
  };
  /** One per column: 0 may take any value, 1 whole numbers only. A binary is 1 with bounds 0 and 1. */
  readonly integrality: Int32Array;
}

/** A program in CPLEX LP text; its columns are numbered in the order their names first appear. */
export interface TextProgram {
  readonly format: "lp";
  readonly data: string;
}

export type Program = SparseProgram | TextProgram;

/** The HiGHS options this page has a use for, under their own names. */
export interface Options {
  /** Seconds, 20 unless given. The best solution found by then is returned. */
  readonly time_limit?: number;
  /**
   * How far from the proven best a solution may be and still end the search, as a share of the
   * objective and in its own units. Both 0 unless given: HiGHS's own 0.0001 allows it the second best
   * of two colours whose scores differ by less.
   */
  readonly mip_rel_gap?: number;
  readonly mip_abs_gap?: number;
  /** How far a value may be from whole, and a row from its bound; 1e-6 unless given. */
  readonly mip_feasibility_tolerance?: number;
  readonly random_seed?: number;
  readonly presolve?: "choose" | "on" | "off";
}

/** HiGHS's model statuses in the order of their codes. */
export const STATUSES = [
  "not set",
  "load error",
  "model error",
  "presolve error",
  "solve error",
  "postsolve error",
  "empty",
  "optimal",
  "infeasible",
  "unbounded or infeasible",
  "unbounded",
  "objective bound",
  "objective target",
  "time limit",
  "iteration limit",
  "unknown",
  "solution limit",
  "interrupted",
  "memory limit",
  "highs interrupt",
] as const;
export type Status = (typeof STATUSES)[number];

interface Ended {
  readonly status: Status;
  /** Time in HiGHS itself, reading the program included. */
  readonly milliseconds: number;
}
/** Values that satisfy every bound: the best there are if the status is "optimal", else the best found. */
export interface Solution extends Ended {
  readonly solved: true;
  readonly objective: number;
  /** One per column. A whole number may be off by the feasibility tolerance: compare with 0.5. */
  readonly values: Float64Array;
}
/** No solution, because there is none ("infeasible") or because none was found in time. */
export interface NoSolution extends Ended {
  readonly solved: false;
}
export type Outcome = Solution | NoSolution;

/** What the page sends its worker: the solver once, then one program at a time. */
export type Request =
  | { readonly kind: "start"; readonly module: WebAssembly.Module; readonly script: string }
  | { readonly kind: "solve"; readonly program: Program; readonly options: Options };
/** The worker's one reply to each request. */
export type Reply =
  | { readonly kind: "started" }
  | { readonly kind: "ended"; readonly outcome: Outcome }
  | { readonly kind: "failed"; readonly message: string };

/** The solver could not be had or failed on its own account; `message` is fit to show on the page. */
export class HighsFailure extends Error {
  override readonly name = "HighsFailure";
}

interface Download {
  readonly module: WebAssembly.Module;
  /** A blob: URL of the script whose hash was checked; import() alone cannot check one. */
  readonly script: string;
}
let download: Promise<Download> | undefined;

/** Both files, once per page. A failed download is forgotten, so the next call tries again. */
function fetched(): Promise<Download> {
  download ??= (async () => {
    // An error page fails the hash as well, so a response that arrives is the file.
    const get = (file: keyof typeof INTEGRITY): Promise<Response> =>
      fetch(BUILD + file, {
        integrity: INTEGRITY[file],
        signal: AbortSignal.timeout(DOWNLOAD_MS),
      });
    try {
      const [module, script] = await Promise.all([
        WebAssembly.compileStreaming(get("highs.wasm")),
        get("highs.mjs").then((response) => response.text()),
      ]);
      return {
        module,
        script: URL.createObjectURL(new Blob([script], { type: "text/javascript" })),
      };
    } catch (cause: unknown) {
      download = undefined;
      throw new HighsFailure(
        `The solver could not be loaded from ${HOST}. Check the connection, or whether something blocks that site, and try again.`,
        { cause },
      );
    }
  })();
  return download;
}

let worker: Worker | undefined;
/** Rejects the request the worker is busy with, if any: a terminated worker never replies. */
let interrupt: ((reason: unknown) => void) | undefined;
/** Settles when the request before has, whichever way: the worker takes one at a time. */
let turn: Promise<unknown> = Promise.resolve();

const cancelled = () => new DOMException("The solve was cancelled", "AbortError");

/**
 * Ends the worker, and with an AbortError any solve in it. The download is kept, so a later solve
 * only starts a new worker. For when the solver is put away: its memory is freed with it.
 */
export function stop(): void {
  worker?.terminate();
  worker = undefined;
  interrupt?.(cancelled());
}

/** The worker's reply to one request. A worker that fails one is not used again: see highs.worker.ts. */
async function ask(to: Worker, request: Request): Promise<Exclude<Reply, { kind: "failed" }>> {
  try {
    const reply = await new Promise<Reply>((resolve, reject) => {
      interrupt = reject;
      to.onmessage = ({ data }: MessageEvent<Reply>) => {
        resolve(data);
      };
      to.onerror = ({ message }) => {
        // Without a message its file did not load: it comes from this site, not from the CDN.
        resolve({
          kind: "failed",
          message: message || "its worker did not start. Check the connection and try again.",
        });
      };
      to.postMessage(request);
    });
    if (reply.kind !== "failed") return reply;
    stop();
    throw new HighsFailure(`The solver failed: ${reply.message}`);
  } finally {
    interrupt = undefined;
  }
}

/**
 * Does the work with a started worker, once every earlier request is done with it. An abort rejects
 * at once, wherever the work had got to, and stops the worker only if it was busy with this.
 */
async function inTurn<T>(
  work: (worker: Worker) => Promise<T>,
  signal: AbortSignal | undefined,
): Promise<T> {
  let mine = false;
  const done = turn.then(async () => {
    signal?.throwIfAborted();
    const { module, script } = await fetched();
    signal?.throwIfAborted();
    mine = true;
    try {
      if (worker === undefined) {
        const next = new Worker(new URL("./highs.worker.ts", import.meta.url), { type: "module" });
        worker = next;
        await ask(next, { kind: "start", module, script });
      }
      return await work(worker);
    } finally {
      mine = false;
    }
  });
  turn = done.catch(() => undefined);
  if (signal === undefined) return done;
  let abort: (() => void) | undefined;
  try {
    return await Promise.race([
      done,
      new Promise<never>((_, reject) => {
        abort = () => {
          if (mine) stop();
          reject(cancelled());
        };
        if (signal.aborted) abort();
        else signal.addEventListener("abort", abort);
      }),
    ]);
  } finally {
    if (abort !== undefined) signal.removeEventListener("abort", abort);
  }
}

/** Downloads and starts the solver, so that the first solve need not wait. Safe to call again. */
export const load = (signal?: AbortSignal): Promise<void> =>
  inTurn(() => Promise.resolve(), signal);

/**
 * Solves the program off the page's thread, after any solve asked for earlier. Aborting the signal
 * rejects with an AbortError at once and stops the solve. A HighsFailure means HiGHS could not be
 * loaded or could not take the program; a program without a solution is an outcome, not an error.
 */
export const solve = (
  program: Program,
  options: Options = {},
  signal?: AbortSignal,
): Promise<Outcome> =>
  inTurn(async (worker) => {
    const reply = await ask(worker, { kind: "solve", program, options });
    if (reply.kind === "ended") return reply.outcome;
    throw new HighsFailure("The solver answered out of turn");
  }, signal);
