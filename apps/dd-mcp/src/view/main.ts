// The view: one page for every tool. A host opens it for a call of any server tool; the page works
// out which tool that was, runs it here and sends the answer as model context. While it is open it
// also offers every tool as its own app tool, whose answer is the call's result. README.md,
// "How a call reaches the view and its answer the agent", says why it takes both paths.

import { App } from "@modelcontextprotocol/ext-apps";
import type { CallToolResult } from "@modelcontextprotocol/client";
import { mount } from "svelte";
import { openLake } from "../data/client";
import { OpenedBy, SERVER } from "../site";
import { told } from "../answer";
import { begin, panel } from "./panel.svelte";
import Shell from "./Shell.svelte";
import { type Outcome, OutOfTime, Stopped, type ViewTool } from "./tool";
import { appTools, tools } from "./tools";

/** Claude gives an app tool this long to answer (app-tools.md). */
const APP_TOOL_MS = 45_000;
/**
 * How far short of that a run is stopped: DuckDB can take seconds to let go of a cancelled scan
 * (up to 4.4 s measured, README.md "Time"), and the answer must still get back.
 */
const APP_TOOL_MARGIN_MS = 5_000;

const site = new URL(import.meta.env.BASE_URL, location.href);
const lake = openLake(site);
let host: App | undefined;

/** Run a call, drawing it as it goes; `signal` is what stops it (ToolContext.signal). */
async function run(tool: ViewTool, args: unknown, signal: AbortSignal): Promise<Outcome> {
  const update = begin(tool.definition.name, tool.definition.title, args);
  let done = false;
  const progress = (percent: number): void => {
    if (!done) update({ kind: "running", percent });
  };
  const outcome = await tool.call(args, { site, lake, signal, progress, host });
  done = true;
  update({ kind: "done", outcome });
  return outcome;
}

const named = (name: unknown): ViewTool | undefined =>
  tools.find((tool) => tool.definition.name === name);

mount(Shell, { target: document.body, props: { status: lake.status } });

if (window.parent === window) {
  // A page of its own, as `vp dev` serves it: ?tool=<name>&args=<JSON> runs a tool with no host.
  const query = new URLSearchParams(location.search);
  const tool = named(query.get("tool"));
  if (tool) {
    const args: unknown = JSON.parse(query.get("args") ?? "{}");
    await run(tool, args, new AbortController().signal);
  } else {
    panel.note = `No host. Run a tool with ?tool=<name>&args=<JSON>: ${tools.map((t) => t.definition.name).join(", ")}.`;
  }
} else {
  const app = new App(
    { name: `${SERVER.name}-view`, version: SERVER.version },
    { tools: {} },
    { autoResize: true },
  );
  host = app;
  // Every tool as an app tool (src/view/tools.ts). Through these handlers rather than
  // app.registerTool, the tool's own check (implementTool) is the only one, so a call with bad
  // arguments gets its message back as a result, not an error that may lose it. A run stops when
  // the host cancels the call or its time is nearly up.
  app.onlisttools = () => Promise.resolve({ tools: appTools });
  app.oncalltool = async ({ name, arguments: args }, extra): Promise<CallToolResult> => {
    const tool = named(name);
    if (!tool) {
      const text = `This view has no tool ${name}; it offers ${appTools.map((t) => t.name).join(", ")}.`;
      return { content: [{ type: "text", text }] };
    }
    const stop = new AbortController();
    const cancelled = (): void => {
      stop.abort(new Stopped("the host cancelled the call"));
    };
    extra.mcpReq.signal.addEventListener("abort", cancelled, { once: true });
    const seconds = String((APP_TOOL_MS - APP_TOOL_MARGIN_MS) / 1000);
    const timer = setTimeout(() => {
      stop.abort(new OutOfTime(`the app tool's ${seconds} s were up`));
    }, APP_TOOL_MS - APP_TOOL_MARGIN_MS);
    try {
      const { kind, text } = await run(tool, args ?? {}, stop.signal);
      return { content: [{ type: "text", text: told(name, kind, text) }] };
    } finally {
      clearTimeout(timer);
      extra.mcpReq.signal.removeEventListener("abort", cancelled);
    }
  };
  // The server call that opened the view has no time limit, as its answer goes out as model
  // context; it stops if the host cancels it or tears the view down.
  const opening = new AbortController();
  app.addEventListener("toolcancelled", () => {
    opening.abort(new Stopped("the host cancelled the call"));
  });
  app.onteardown = () => {
    opening.abort(new Stopped("the view is closing"));
    return {};
  };
  // Listened for before connect(), so the host's first notifications are not missed.
  const input = new Promise<unknown>((resolve) => {
    app.addEventListener("toolinput", (params) => {
      resolve(params.arguments ?? {});
    });
  });
  const result = new Promise<CallToolResult>((resolve) => {
    app.addEventListener("toolresult", resolve);
  });
  await app.connect();
  panel.note = "Waiting for a tool call.";

  // Which server tool opened the view: the host says so in its context, and the server's result
  // says so too, for a host that does not. A result that is an error means the server refused the
  // arguments, and the agent has already read why.
  const [args, opened] = await Promise.all([input, result]);
  const by = OpenedBy.safeParse(opened.structuredContent);
  const info = app.getHostContext()?.toolInfo;
  const tool = named(info?.tool.name) ?? named(by.data?.tool);
  if (tool && opened.isError !== true) {
    const outcome = await run(tool, args, opening.signal);
    // Reopening a conversation mounts its views again, and each is handed its call again. One that
    // has answered this call before draws its answer but does not send it: model context is
    // replaced, not added to, so an old answer would displace a newer view's. The call is known by
    // the id the server minted, or the host's, and remembered in this conversation's storage
    // (README.md, "One origin").
    const call = by.data?.call ?? info?.id;
    const key = call === undefined ? undefined : `duckdata/answered/${String(call)}`;
    const storage = ((): Storage | undefined => {
      try {
        return localStorage;
      } catch {
        return undefined;
      }
    })();
    // Headed with the call's id, which the server's result named, and not the arguments: the agent
    // has those in its own call, and build_chart's would repeat a whole component back to it.
    if (key === undefined || storage?.getItem(key) == null) {
      const { name } = tool.definition;
      const heading = call === undefined ? name : `${name} (call ${String(call)})`;
      await app.updateModelContext({
        content: [
          {
            type: "text",
            text: `Answer to ${heading}:\n${told(name, outcome.kind, outcome.text)}`,
          },
        ],
      });
      if (key !== undefined) storage?.setItem(key, new Date().toISOString());
    }
  } else if (tool) {
    // The server refused the arguments, and its text, which the agent has read, says why.
    const text = opened.content
      .map((block) => (block.type === "text" ? block.text : ""))
      .join("\n");
    begin(
      tool.definition.name,
      tool.definition.title,
      args,
    )({
      kind: "done",
      outcome: { kind: "refused", text: text.slice(text.indexOf("\n") + 1) },
    });
  }
}
