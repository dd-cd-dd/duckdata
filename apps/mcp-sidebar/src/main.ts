// The duckdata sidebar: the MCP App view open-duckdata opens (infra/mcp-sidebar.ts). It starts
// DuckDB in a worker as it loads and, while open, offers the model every tool in definitions.ts as
// an app tool, answering each in its own result and drawing it here. Opened by the model or by the
// user, it is the same page: it waits for no tool input or result.

import {
  App,
  applyDocumentTheme,
  applyHostFonts,
  applyHostStyleVariables,
  type McpUiHostContext,
} from "@modelcontextprotocol/ext-apps";
import { mount } from "svelte";
import { call } from "./calls.svelte";
import Shell from "./Shell.svelte";
import { TOOLS } from "./definitions";

mount(Shell, { target: document.body });

// Fullscreen only: Claude puts such a view in its side panel (display-modes.md). Its tools never
// change while it is open, so it declares no listChanged.
const app = new App(
  { name: "duckdata-sidebar", version: "0.1.0" },
  { tools: {}, availableDisplayModes: ["fullscreen"] },
);
// The host's look: theme, fonts and its CSS variables, which Shell.svelte reads.
const style = ({ theme, styles, safeAreaInsets }: McpUiHostContext): void => {
  if (theme) applyDocumentTheme(theme);
  if (styles?.variables) applyHostStyleVariables(styles.variables);
  if (styles?.css?.fonts) applyHostFonts(styles.css.fonts);
  if (safeAreaInsets) {
    const { top, right, bottom, left } = safeAreaInsets;
    document.body.style.padding = `${String(top)}px ${String(right)}px ${String(bottom)}px ${String(left)}px`;
  }
};
app.addEventListener("hostcontextchanged", style);
// Set before connect(), as the host may list tools as soon as the view is initialized.
app.onlisttools = () => Promise.resolve({ tools: TOOLS });
app.oncalltool = async ({ name, arguments: args = {} }, extra) => {
  const { text, isError } = await call(name, args, extra.mcpReq.signal);
  return { content: [{ type: "text", text }], ...(isError && { isError }) };
};
await app.connect();
const context = app.getHostContext();
if (context) style(context);
