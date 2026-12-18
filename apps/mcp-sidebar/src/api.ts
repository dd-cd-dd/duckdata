// The sidebar's tools as typed functions, for code that runs in this page (execute's code runs in
// a worker of its own, so tools/execute.ts relays its calls untyped, each checked by its tool):
// each checks its arguments with the tool's own input schema, runs as a host's call of it runs
// (calls.svelte.ts: the same 40 s, and shown as the sidebar's latest call, so a chart is drawn for
// the user), and resolves with the tool's answer as DEFINITIONS[name].output types it, or rejects
// with an Error whose message is the text the call would answer. declarations.ts prints the same
// functions as TypeScript for that code to be written against.

import type { z } from "zod";
import { call } from "./calls.svelte";
import { type ApiName, DEFINITIONS } from "./definitions";

type Definitions = typeof DEFINITIONS;

/** A tool's arguments as a parameter list: one object, which may be left out if every key may. */
type Params<Input extends z.ZodType> =
  Partial<z.input<Input>> extends z.input<Input> ? [args?: z.input<Input>] : [args: z.input<Input>];

/** Each tool as a function: its arguments as the model writes them, its answer as data. */
export type Tools = {
  readonly [Name in ApiName]: (
    ...args: Params<Definitions[Name]["input"]>
  ) => Promise<z.output<Definitions[Name]["output"]>>;
};

/** Every tool, each call stopped when `signal` fires as well as when its own time is up. */
export function bindTools(signal: AbortSignal): Tools {
  const bind =
    <Input extends z.ZodType, Output extends z.ZodType>(
      name: ApiName,
      { output }: { readonly input: Input; readonly output: Output },
    ) =>
    async (...params: Params<Input>): Promise<z.output<Output>> => {
      // Left out, the arguments are {}, as a host sends a call with none.
      const called = await call(name, params[0] ?? {}, signal);
      if (called.isError) throw new Error(called.text);
      // Checked again, here against the type the caller is promised.
      return output.parse(called.output);
    };
  return {
    show_tables: bind("show_tables", DEFINITIONS.show_tables),
    show_columns: bind("show_columns", DEFINITIONS.show_columns),
    run_sql: bind("run_sql", DEFINITIONS.run_sql),
    build_chart: bind("build_chart", DEFINITIONS.build_chart),
    ls_docs: bind("ls_docs", DEFINITIONS.ls_docs),
    grep_docs: bind("grep_docs", DEFINITIONS.grep_docs),
  };
}

/** Every tool, each call stopped only when its own time is up. */
export const api: Tools = bindTools(new AbortController().signal);
