// What a sidebar tool is: how it runs, how its answer reads to the model, and the View that draws
// it. Its name, description and schemas are in definitions.ts, which is what the model lists. Each
// tool is one module, src/tools/<name>.ts, that default-exports defineTool({ name, input:
// DEFINITIONS[name].input, output: DEFINITIONS[name].output, run, text, View });
// calls.svelte.ts finds them there.

import { type Component, mount, unmount } from "svelte";
import { z } from "zod";
import type { ToolName } from "./definitions";
import type { query } from "./engine";

/** What a run is given besides its arguments. */
export interface Context {
  /** Run SQL in the engine worker, the lake attached as `lake` (engine.ts). */
  readonly query: typeof query;
  /**
   * Fires when the call must stop: the host cancelled it or its time is nearly up. Pass it on. A
   * run it stops part way may throw an Error whose cause is this signal: its message, what the
   * run had done by then, follows why it stopped.
   */
  readonly signal: AbortSignal;
  /**
   * Runs another tool within this call, not shown as the sidebar's latest: under this call's
   * signal, and stopped as well when `stop` fires.
   */
  readonly call: (name: string, args: unknown, stop: AbortSignal) => Promise<Answer>;
}

export interface ToolSpec<Input extends z.ZodType, Output extends z.ZodType, Shown> {
  readonly name: ToolName;
  /** DEFINITIONS[name].input: it checks a call's arguments and fills in their defaults. */
  readonly input: Input;
  /** DEFINITIONS[name].output: the answer as JSON, checked against it before anyone reads it. */
  readonly output: Output;
  /** The answer, and what the View draws (most often the answer itself). Throw to fail. */
  readonly run: (
    args: z.output<Input>,
    context: Context,
  ) => Promise<{ readonly output: z.output<Output>; readonly shown: Shown }>;
  /** What the model reads, printed from the answer alone, so the two cannot disagree. */
  readonly text: (output: z.output<Output>) => string;
  /** Draws the answer in the sidebar. */
  readonly View: Component<{ args: z.output<Input>; shown: Shown }>;
}

/** Draws a View into a target, and returns what undraws it. */
export type Draw = (target: HTMLElement) => () => void;

/** What a call answers: refused, or the text, the answer as JSON (its `output`) and its View. */
export type Answer =
  | { readonly isError: true; readonly text: string }
  | {
      readonly isError: false;
      readonly text: string;
      readonly output: unknown;
      readonly draw: Draw;
    };

/** A tool with its own types closed over, so tools of every kind sit in one list. */
export interface SidebarTool {
  readonly name: ToolName;
  readonly input: z.ZodType;
  readonly output: z.ZodType;
  /** Checks the arguments as the host passed them, then runs. Throws as its run throws. */
  readonly call: (args: unknown, context: Context) => Promise<Answer>;
}

export function defineTool<Input extends z.ZodType, Output extends z.ZodType, Shown>({
  name,
  input,
  output,
  run,
  text,
  View,
}: ToolSpec<Input, Output, Shown>): SidebarTool {
  return {
    name,
    input,
    output,
    call: async (raw, context) => {
      const checked = input.safeParse(raw);
      if (!checked.success) {
        const why = z.prettifyError(checked.error);
        return { text: `${name} was not run; fix its arguments:\n${why}`, isError: true };
      }
      const args = checked.data;
      const ran = await run(args, context);
      // An answer its schema refuses is this code's mistake: it fails the call, never the host.
      const answer = output.parse(ran.output);
      const draw: Draw = (target) => {
        const drawn = mount(View, { target, props: { args, shown: ran.shown } });
        return () => void unmount(drawn);
      };
      return { text: text(answer), isError: false, output: answer, draw };
    },
  };
}
