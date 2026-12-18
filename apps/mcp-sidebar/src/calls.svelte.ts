// Every built tool (src/tools/<name>.ts), and the sidebar's one piece of state: the latest call,
// whose View is all the sidebar shows. `call` runs a tool, for the host or for api.ts, and says
// what the model reads and the answer as JSON.

import { DEFINITIONS, isToolName, TOOLS } from "./definitions";
import { query } from "./engine";
import type { Draw, SidebarTool } from "./tool";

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

/** Run tool `name` and show it as the latest call: what it answers. Never throws. */
export async function call(name: string, args: unknown, cancelled: AbortSignal): Promise<Called> {
  const tool = isToolName(name) ? BUILT.get(name) : undefined;
  if (tool === undefined) {
    const offered = TOOLS.map((listed) => listed.name).join(", ");
    return { text: `There is no tool ${name}. The sidebar offers ${offered}.`, isError: true };
  }
  const id = ++ids;
  const show = (state: Call["state"]): void => {
    if (state.kind === "running" || sidebar.latest?.id === id) {
      sidebar.latest = { id, name, args, state };
    }
  };
  show({ kind: "running" });
  const budget = AbortSignal.timeout(BUDGET_MS);
  const signal = AbortSignal.any([cancelled, budget]);
  try {
    const result = await tool.call(args, { query, signal });
    if (result.isError) {
      show({ kind: "failed", text: result.text });
      return result;
    }
    show({ kind: "done", draw: result.draw });
    return { isError: false, text: result.text, output: result.output };
  } catch (error) {
    const reason: unknown = signal.aborted ? signal.reason : error;
    const why = budget.aborted
      ? `its ${String(BUDGET_MS / 1000)} s were up. Ask for less (filter, aggregate or LIMIT a query) and call again`
      : reason instanceof Error
        ? reason.message
        : String(reason);
    const text = `${name} ${signal.aborted ? "was stopped" : "failed"}: ${why}`;
    show({ kind: "failed", text });
    return { text, isError: true };
  }
}
