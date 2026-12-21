import * as highs from "./highs";
import source from "./hook.js?raw";
import { explore, type Alternative } from "./explore";
import {
  build,
  COARSE,
  costs,
  fill,
  PASSES,
  type Answer,
  type Model,
  type Problem,
  type WayOut,
} from "./model";

// What the solver's panel talks to. Opening it puts hook.js into the page, which starts HiGHS;
// closing it takes both away again. What was downloaded stays, so opening it again loads nothing.

/** The part of highs.ts the hook is handed: a script in the page cannot import it. */
export type Loader = Pick<typeof highs, "load" | "solve" | "stop">;

/** What the hook is doing. "failed" is HiGHS not loading: the next solve tries again. */
export type Phase =
  | { readonly phase: "loading" | "ready" | "solving" }
  | { readonly phase: "failed"; readonly message: string };

/** hook.js's one entry point, in the page only while the solver is open. */
export interface Hook {
  /** Starts HiGHS and has the listener told of every phase from then on. Called once, by `openSolver`. */
  readonly start: (loader: Loader, listener: (phase: Phase) => void) => void;
  /**
   * Solves a program: waits until HiGHS is there and free. That there is no solution is an outcome.
   * Rejects with a HighsFailure, its message fit to show, if HiGHS cannot be had or cannot take the
   * program, and with an AbortError as soon as the signal aborts or the hook is removed.
   */
  readonly solve: (
    program: highs.Program,
    options?: highs.Options,
    signal?: AbortSignal,
  ) => Promise<highs.Outcome>;
  /** Cancels every solve, ends HiGHS's worker and takes the script and this object out of the page. */
  readonly remove: () => void;
}

declare global {
  interface Window {
    paletteSolver?: Hook;
  }
}

/**
 * How long a change waits for the next one. Sampling holds the page for a quarter of a second, which
 * a control being dragged would feel at every step.
 */
const DRAG_MS = 120;

/** What to show while waiting. A colour takes `passes` solves, each on finer samples than the last. */
export type Progress =
  | { readonly phase: "loading" | "ready" }
  | { readonly phase: "solving"; readonly pass: number; readonly passes: number }
  | { readonly phase: "failed"; readonly message: string };

/** The best colour, with others to compare it with. */
export type Found = Extract<Answer, { kind: "found" }> & {
  /** Found after the best colour: "failed" leaves that one as good as it was. */
  readonly alternatives: readonly Alternative[] | "looking" | "failed";
  /** What each restriction costs, found last. */
  readonly costs: readonly WayOut[] | "looking" | "failed";
};

/** The answer, or why there is none: `fill` never rejects. */
export type Filled =
  | Found
  | Exclude<Answer, { kind: "found" }>
  /** By cancel(), close() or a later fill. */
  | { readonly kind: "cancelled" }
  | { readonly kind: "failed"; readonly message: string };

export interface Solver {
  /**
   * Finds the missing colour, then the alternatives, then what the restrictions cost; `told` gets
   * what is known after each of the first two. One at a time: it cancels the one before, so the last
   * asked for wins.
   */
  readonly fill: (problem: Problem, told: (found: Found) => void) => Promise<Filled>;
  readonly cancel: () => void;
  /** For when the panel closes. The solver is of no more use after it; open another. */
  readonly close: () => void;
}

let open: Solver | undefined;

/**
 * Opens the solver and starts loading HiGHS. The listener is told at once, then at every change
 * until the solver is closed. There is one at a time: opening another closes the one before.
 */
export function openSolver(listener: (progress: Progress) => void): Solver {
  open?.close();
  const script = document.createElement("script");
  script.textContent = source;
  // An inline script runs while it is being added.
  document.head.append(script);
  const hook = window.paletteSolver;
  if (hook === undefined) throw new Error("The page did not run the solver's script");

  let closed = false;
  let phase: Phase = { phase: "loading" };
  let running: AbortController | undefined;
  let pass = 0;
  let shown = "";
  const show = () => {
    const next: Progress =
      phase.phase === "failed"
        ? phase
        : phase.phase === "loading"
          ? { phase: "loading" }
          : // Between two passes the hook is ready, but the colour is not.
            running === undefined
            ? { phase: "ready" }
            : { phase: "solving", pass, passes: PASSES };
    const key = next.phase === "solving" ? `pass ${String(pass)}` : next.phase;
    if (closed || key === shown) return;
    shown = key;
    listener(next);
  };

  const solver: Solver = {
    async fill(problem, told) {
      if (closed) return { kind: "cancelled" };
      running?.abort();
      const mine = new AbortController();
      const { signal } = mine;
      running = mine;
      pass = 1;
      show();
      try {
        // What was just shown is painted meanwhile. While a control is dragged, every fill but the
        // last is cancelled here, before it costs anything.
        await new Promise((done) => setTimeout(done, DRAG_MS));
        signal.throwIfAborted();
        let solves = 0;
        const answer = await fill(problem, (program) => {
          signal.throwIfAborted();
          solves += 1;
          pass = solves;
          show();
          return hook.solve(program, {}, signal);
        });
        signal.throwIfAborted();
        if (answer.kind !== "found") return answer;
        let found: Found = { ...answer, alternatives: "looking", costs: "looking" };
        told(found);
        // So that the colour is painted before the page is held again.
        const painted = () => new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
        const solve = (program: highs.Program, options: highs.Options = {}) => {
          signal.throwIfAborted();
          return hook.solve(program, options, signal);
        };
        /** Undefined if it failed, which leaves what was found before as good as it was. */
        const tried = async <T>(work: () => Promise<T>): Promise<T | undefined> => {
          await painted();
          try {
            signal.throwIfAborted();
            return await work();
          } catch {
            return undefined;
          } finally {
            signal.throwIfAborted();
          }
        };
        let coarse: Model | undefined;
        const wide = () => (coarse ??= build(problem, COARSE));
        const alternatives = await tried(() => explore(wide(), answer.colour, solve));
        found = { ...found, alternatives: alternatives ?? "failed" };
        told(found);
        const cost = await tried(() => costs(wide(), answer.colour, solve));
        return { ...found, costs: cost ?? "failed" };
      } catch (error: unknown) {
        return signal.aborted
          ? { kind: "cancelled" }
          : { kind: "failed", message: error instanceof Error ? error.message : String(error) };
      } finally {
        if (running === mine) {
          running = undefined;
          show();
        }
      }
    },
    cancel() {
      running?.abort();
    },
    close() {
      if (closed) return;
      closed = true;
      running?.abort();
      hook.remove();
      open = undefined;
    },
  };
  open = solver;
  hook.start(highs, (next) => {
    phase = next;
    show();
  });
  return solver;
}
