// Every built tool (src/tools/<name>.ts), and the sidebar's one piece of state: the latest call,
// whose View is all the sidebar shows. `call` runs a tool for the host and says what the model
// reads and the answer as JSON; a tool's own calls of others (execute's) run within it, shown in
// its View, not as the latest call.

import { DEFINITIONS, isToolName, TOOLS } from "./definitions";
import { query } from "./engine";
import type { Answer, Draw, SidebarTool } from "./tool";

/** What a call answers: the text the model reads, and with a success the answer as JSON. */
export type Called =
  | { readonly isError: true; readonly text: string }
  | { readonly isError: false; readonly text: string; readonly output: unknown };

/** Claude stops an app tool at 45 s (app-tools.md); stopping at 40 leaves time to answer. */
const BUDGET_MS = 40_000;

const BUILT = new Map(
  Object.entries(
    import.meta.glob<SidebarTool>("./tools/*.ts", { eager: true, import: "default" }),
  ).map(([path, tool]) => {
    const { input, output } = DEFINITIONS[tool.name];
    if (path !== `./tools/${tool.name}.ts` || tool.input !== input || tool.output !== output) {
      throw new Error(
        `${path} must define ${tool.name} with DEFINITIONS.${tool.name}.input and .output`,
      );
    }
    return [tool.name, tool];
  }),
);

export interface Call {
  /** Which call this is, so an older call that ends late leaves a newer one in place. */
  readonly id: number;
  readonly name: string;
  /** As the host passed them, which is how the model wrote them. */
  readonly args: unknown;
  readonly state:
    | { readonly kind: "running" }
    | { readonly kind: "failed"; readonly text: string }
    | { readonly kind: "done"; readonly draw: Draw };
}

export const sidebar = $state<{ latest: Call | undefined }>({ latest: undefined });

let ids = 0;

/** The answer for a name no tool has. */
const missing = (name: string): { readonly isError: true; readonly text: string } => ({
  text: `There is no tool ${name}. The sidebar offers ${TOOLS.map((listed) => listed.name).join(", ")}.`,
  isError: true,
});

/**
 * Run tool `name` under `signal`, of which `budget` is the time limit: what it answers, and its
 * View. Its tools' calls (execute's) run here too, under the same signal and their own `stop`.
 * Never throws.
 */
async function answer(
  name: string,
  args: unknown,
  signal: AbortSignal,
  budget: AbortSignal,
): Promise<Answer> {
  const tool = isToolName(name) ? BUILT.get(name) : undefined;
  if (tool === undefined) return missing(name);
  const call = (inner: string, innerArgs: unknown, stop: AbortSignal): Promise<Answer> =>
    answer(inner, innerArgs, AbortSignal.any([signal, stop]), budget);
  try {
    return await tool.call(args, { query, signal, call });
  } catch (error) {
    const reason: unknown = signal.aborted ? signal.reason : error;
    const why = budget.aborted
      ? `its ${String(BUDGET_MS / 1000)} s were up. Ask for less (filter, aggregate or LIMIT a query) and call again`
      : reason instanceof Error
        ? reason.message
        : String(reason);
    // What a run stopped part way had done by then (tool.ts, Context.signal).
    const done =
      error instanceof Error && error.cause === signal && error.message !== ""
        ? `\n${error.message}`
        : "";
    return {
      text: `${name} ${signal.aborted ? "was stopped" : "failed"}: ${why}${done}`,
      isError: true,
    };
  }
}

/** Run tool `name` for the host and show it as the latest call: what it answers. */
export async function call(name: string, args: unknown, cancelled: AbortSignal): Promise<Called> {
  if (!isToolName(name)) return missing(name);
  const id = ++ids;
  const show = (state: Call["state"]): void => {
    if (state.kind === "running" || sidebar.latest?.id === id) {
      sidebar.latest = { id, name, args, state };
    }
  };
  show({ kind: "running" });
  const budget = AbortSignal.timeout(BUDGET_MS);
  const result = await answer(name, args, AbortSignal.any([cancelled, budget]), budget);
  if (result.isError) {
    show({ kind: "failed", text: result.text });
    return result;
  }
  show({ kind: "done", draw: result.draw });
  return { isError: false, text: result.text, output: result.output };
}
