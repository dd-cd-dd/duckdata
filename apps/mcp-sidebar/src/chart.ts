// The chart view: what draw_chart opens inline in the conversation (infra/mcp-sidebar.ts), the
// chart build_chart checked in the sidebar. It runs no DuckDB of its own: views of one connector
// in one conversation share an origin, so it asks the sidebar's engine for the rows over their
// BroadcastChannel (engine.ts). The chart exists only after build_chart, a sidebar tool, so the
// sidebar is open and its engine warm; a second engine would cost tens of MB and seconds a chart.

import {
  App,
  applyDocumentTheme,
  applyHostFonts,
  applyHostStyleVariables,
  type McpUiHostContext,
} from "@modelcontextprotocol/ext-apps";
import { z } from "zod";
import { CHANNEL, type Reply, type Request, type Result } from "./protocol";
import { CHART_ROWS, draw, isSpec } from "./vega";

/** draw_chart's arguments, which are build_chart's: only what drawing needs is checked here. */
const Input = z.object({ sql: z.string(), spec: z.record(z.string(), z.unknown()) });

/** How often to ask again while no sidebar answers: it may still be opening. */
const ASK_EVERY_MS = 3000;

const say = (text: string, role: "status" | "alert" = "status"): void => {
  const note = document.createElement(role === "alert" ? "pre" : "p");
  note.role = role;
  note.textContent = text;
  document.body.replaceChildren(note);
};

/** The rows of `sql`, from the sidebar's engine, asking again until a sidebar is there to answer. */
function rows(sql: string): Promise<Result> {
  const channel = new BroadcastChannel(CHANNEL);
  const request: Request = { id: Math.random(), sql, limit: CHART_ROWS };
  return new Promise<Result>((resolve, reject) => {
    const ask = (): void => {
      channel.postMessage(request);
    };
    const again = setInterval(() => {
      say("Waiting for the duckdata sidebar to run this chart's query: open it if it is closed.");
      ask();
    }, ASK_EVERY_MS);
    channel.addEventListener("message", ({ data }: MessageEvent<Reply>) => {
      if (data.id !== request.id) return;
      clearInterval(again);
      channel.close();
      if (data.ok) resolve(data);
      else reject(new Error(data.error));
    });
    ask();
  });
}

let drawn = false;
async function show(args: unknown): Promise<void> {
  const input = Input.safeParse(args);
  if (!input.success || !isSpec(input.data.spec)) {
    say(
      `This chart's arguments are not a query and a Vega-Lite spec:\n${JSON.stringify(args)}`,
      "alert",
    );
    return;
  }
  // The host may send the same input again (a remount): one chart is enough.
  if (drawn) return;
  drawn = true;
  const { sql, spec } = input.data;
  say("Running the chart's query…");
  try {
    const result = await rows(sql);
    const chart = document.createElement("div");
    document.body.replaceChildren(chart);
    await draw(spec, result, chart);
  } catch (error) {
    say(error instanceof Error ? error.message : String(error), "alert");
  }
}

// Inline only: a view of this connector that offered fullscreen would take the sidebar's place
// in Claude's side panel (display-modes.md).
const app = new App(
  { name: "duckdata-chart", version: "0.1.0" },
  { availableDisplayModes: ["inline"] },
);
const style = ({ theme, styles }: McpUiHostContext): void => {
  if (theme) applyDocumentTheme(theme);
  if (styles?.variables) applyHostStyleVariables(styles.variables);
  if (styles?.css?.fonts) applyHostFonts(styles.css.fonts);
};
app.addEventListener("hostcontextchanged", style);
app.addEventListener("toolinput", ({ arguments: args }) => void show(args));
await app.connect();
const context = app.getHostContext();
if (context) style(context);
