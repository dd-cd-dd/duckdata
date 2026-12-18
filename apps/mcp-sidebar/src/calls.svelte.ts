// Every built tool (src/tools/<name>.ts), and the sidebar's one piece of state: the latest call of
// a tool with a View, which is all the sidebar shows. `call` runs a tool for the host and says
// what the model reads.

import { DEFINITIONS, isToolName, TOOLS } from "./definitions";
import { query } from "./engine";
import type { Draw, SidebarTool } from "./tool";

/** Claude stops an app tool at 45 s (app-tools.md); stopping at 40 leaves time to answer. */
const BUDGET_MS = 40_000;

const BUILT = new Map(
  Object.entries(
    import.meta.glob<SidebarTool>("./tools/*.ts", { eager: true, import: "default" }),
  ).map(([path, tool]) => {
    if (path !== `./tools/${tool.name}.ts` || tool.input !== DEFINITIONS[tool.name].input) {
      throw new Error(`${path} must define ${tool.name} with DEFINITIONS.${tool.name}.input`);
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

/** Run tool `name`: what the model reads, and whether that is an error. Never throws. */
export async function call(
  name: string,
  args: unknown,
  cancelled: AbortSignal,
): Promise<{ text: string; isError: boolean }> {
  const tool = isToolName(name) ? BUILT.get(name) : undefined;
  if (tool === undefined) {
    const offered = TOOLS.map((listed) => listed.name).join(", ");
    return { text: `There is no tool ${name}. The sidebar offers ${offered}.`, isError: true };
  }
  const id = ++ids;
  const show = (state: Call["state"]): void => {
    if (tool.hasView && (state.kind === "running" || sidebar.latest?.id === id)) {
      sidebar.latest = { id, name, args, state };
    }
  };
  show({ kind: "running" });
  const budget = AbortSignal.timeout(BUDGET_MS);
  const signal = AbortSignal.any([cancelled, budget]);
  try {
    const result = await tool.call(args, { query, signal });
    show(
      result.isError ? { kind: "failed", text: result.text } : { kind: "done", draw: result.draw },
    );
    return result;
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
