// What a sidebar tool is: how it runs and the View that draws its answer. Its name, description and
// schema are in definitions.ts, which is what the model lists. Each tool is one module,
// src/tools/<name>.ts, that default-exports defineTool({ name, input: DEFINITIONS[name].input,
// run, View }); calls.svelte.ts finds them there.

import { type Component, mount, unmount } from "svelte";
import { z } from "zod";
import type { ToolName } from "./definitions";
import type { query } from "./engine";

/** What a run is given besides its arguments. */
export interface Context {
  /** Run SQL in the engine worker, the lake attached as `lake` (engine.ts). */
  readonly query: typeof query;
  /** Fires when the call must stop: the host cancelled it or its time is nearly up. Pass it on. */
  readonly signal: AbortSignal;
}

export interface ToolSpec<Input extends z.ZodType, Shown> {
  readonly name: ToolName;
  /** DEFINITIONS[name].input: it checks a call's arguments and fills in their defaults. */
  readonly input: Input;
  /** `text` is what the model reads, `shown` what the View draws. Throw to fail. */
  readonly run: (
    args: z.output<Input>,
    context: Context,
  ) => Promise<{ readonly text: string; readonly shown: Shown }>;
  /** Draws the answer in the sidebar. A tool without one (build_chart) leaves the sidebar be. */
  readonly View?: Component<{ args: z.output<Input>; shown: Shown }>;
}

/** Draws a View into a target, and returns what undraws it. */
export type Draw = (target: HTMLElement) => () => void;

/** A tool with its own types closed over, so tools of every kind sit in one list. */
export interface SidebarTool {
  readonly name: ToolName;
  readonly input: z.ZodType;
  readonly hasView: boolean;
  /** Checks the arguments as the host passed them, then runs: refused, or the text and its View. */
  readonly call: (
    args: unknown,
    context: Context,
  ) => Promise<{ text: string; isError: true } | { text: string; isError: false; draw: Draw }>;
}

export function defineTool<Input extends z.ZodType, Shown>({
  name,
  input,
  run,
  View,
}: ToolSpec<Input, Shown>): SidebarTool {
  return {
    name,
    input,
    hasView: View !== undefined,
    call: async (raw, context) => {
      const checked = input.safeParse(raw);
      if (!checked.success) {
        const why = z.prettifyError(checked.error);
        return { text: `${name} was not run; fix its arguments:\n${why}`, isError: true };
      }
      const args = checked.data;
      const { text, shown } = await run(args, context);
      const draw: Draw = (target) => {
        if (View === undefined) return () => undefined;
        const drawn = mount(View, { target, props: { args, shown } });
        return () => void unmount(drawn);
      };
      return { text, isError: false, draw };
    },
  };
}
