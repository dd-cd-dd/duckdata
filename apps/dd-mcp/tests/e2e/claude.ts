// Claude, for a test: the official MCP client against the site (dist/ behind its real function, in
// `wrangler pages dev`, as playwright.config.ts starts it), and the official MCP Apps host bridge
// against the view, framed as Claude frames it. Every spec, tests/e2e/*.spec.ts and each tool's
// own src/tools/<slug>/*.e2e.ts, takes `claude` from this `test`.
//
// The two pages Claude makes around a view are not served by anything: Playwright answers them.
// The host is http://claude.localhost/ and the view http://conversation.localhost/ (the resource
// sets no ui.domain, so Claude gives each conversation's views one origin of their own), so site,
// host and view are three origins, as in Claude, and all loopback, so Chromium's local network checks
// do not apply. The view gets the resource's HTML under the sandbox policy that
// https://<hash>.claudemcpcontent.com/mcp_apps sent on 2026-12-11, widened by the origins the
// resource declares, in an iframe sandboxed as Claude's is (allow-same-origin included:
// https://claude.com/docs/connectors/building/mcp-apps/instance-supersession.md).

import {
  Client,
  isCallToolResult,
  parseJSONRPCMessage,
  StreamableHTTPClientTransport,
} from "@modelcontextprotocol/client";
import type { CallToolResult, Tool, Transport } from "@modelcontextprotocol/client";
import { AppBridge } from "@modelcontextprotocol/ext-apps/app-bridge";
import { test as base, expect } from "@playwright/test";
import type { FrameLocator, Page } from "@playwright/test";
import { z } from "zod";
import { RESOURCE_URI } from "../../src/site";
import { MCP_URL } from "./site";

export { expect };
export { MCP_URL, SITE } from "./site";

declare global {
  interface Window {
    toView: (message: unknown) => void;
    fromView: (message: unknown) => Promise<void>;
  }
}

/**
 * The policy the view runs under. `claude` is Claude's with the declared origins added;
 * `undeclared` is Claude's with nothing added, which several reports say claude.ai has served;
 * `spec` is what the MCP Apps specification gives, with no 'unsafe-eval' and no blob:.
 */
export type Policy = "claude" | "undeclared" | "spec";

export interface View {
  readonly bridge: AppBridge;
  readonly frame: FrameLocator;
  /** The server's result for the call that opened the view. */
  readonly result: CallToolResult;
  /** Every ui/update-model-context the view sent, as its text. */
  readonly contexts: string[];
  /** Every file the view asked the host to download (app.downloadFile), as name and text. */
  readonly downloads: { readonly uri: string; readonly text: string }[];
  /** Console errors and refusals of the host's policy, in the host page and the view. */
  readonly errors: string[];
  /** Call one of the view's own tools (an app tool) and get its result's text. */
  readonly callAppTool: (
    name: string,
    args: Record<string, unknown>,
  ) => Promise<{ text: string; isError: boolean }>;
}

const Csp = z.array(z.string()).default([]);
const Read = z.object({
  contents: z.tuple([
    z.object({
      text: z.string(),
      _meta: z.object({
        ui: z.object({
          csp: z.object({ connectDomains: Csp, resourceDomains: Csp }),
        }),
      }),
    }),
  ]),
});

const textOf = (content: CallToolResult["content"]): string =>
  content.map((block) => (block.type === "text" ? block.text : "")).join("\n");

function policy(kind: Policy, connect: string[], resource: string[]): string {
  const [c, r] = kind === "undeclared" ? ["", ""] : [connect.join(" "), resource.join(" ")];
  return kind === "spec"
    ? `default-src 'none'; script-src 'self' 'unsafe-inline' ${r}; style-src 'self' 'unsafe-inline' ${r}; connect-src 'self' ${c}; img-src 'self' data: ${r}; font-src 'self' ${r}; media-src 'self' data: ${r}; frame-src 'none'; object-src 'none'; base-uri 'self'`
    : `default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data: ${r}; style-src 'self' 'unsafe-inline' ${r}; img-src 'self' data: blob: ${r}; connect-src 'self' blob: data: ${c}; font-src 'self' data: ${r}; media-src 'self' blob: data: ${r}; worker-src 'self' blob:; frame-src blob: data:; base-uri 'self'; object-src 'none'; form-action 'self'`;
}

export class Claude {
  constructor(
    readonly page: Page,
    readonly client: Client,
  ) {}

  /**
   * Call a server tool as Claude does when the agent calls it: the call goes to the server, the
   * host frames the view and hands it the arguments and the server's result.
   */
  async open(
    name: string,
    args: Record<string, unknown>,
    {
      csp = "claude",
      sandbox = "allow-scripts allow-same-origin allow-forms",
    }: { csp?: Policy; sandbox?: string } = {},
  ): Promise<View> {
    const { page, client } = this;
    const { tools } = await client.listTools();
    const tool: Tool | undefined = tools.find((listed) => listed.name === name);
    const read = Read.parse(await client.readResource({ uri: RESOURCE_URI }));
    const [{ text: html, _meta }] = read.contents;
    const { connectDomains, resourceDomains } = _meta.ui.csp;
    const viewUrl = "http://conversation.localhost/view";
    const errors: string[] = [];
    page.on("console", (line) => {
      if (line.type() === "error" || line.text().includes("Content Security Policy"))
        errors.push(line.text());
    });
    await page.route("http://claude.localhost/**", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: `<!doctype html><meta charset="utf-8"><title>host</title><body style="margin:0">
<iframe id="view" sandbox="${sandbox}" style="width:100%;height:760px;border:0"></iframe>
<script>
  // A relay and nothing else: the test runs the host's side of MCP Apps (AppBridge) in Node.
  const view = document.getElementById("view");
  addEventListener("message", (event) => {
    if (event.source === view.contentWindow) void window.fromView(event.data);
  });
  window.toView = (message) => view.contentWindow.postMessage(message, "*");
  view.src = ${JSON.stringify(viewUrl)};
</script>`,
      }),
    );
    await page.route(`${viewUrl}**`, (route) =>
      route.fulfill({
        contentType: "text/html",
        headers: { "Content-Security-Policy": policy(csp, connectDomains, resourceDomains) },
        body: html,
      }),
    );

    const transport: Transport = {
      start: () => Promise.resolve(),
      close: () => Promise.resolve(),
      send: (message) =>
        page.evaluate((m) => {
          window.toView(m);
        }, message),
    };
    await page.exposeFunction("fromView", (message: unknown) => {
      transport.onmessage?.(parseJSONRPCMessage(message));
    });
    const contexts: string[] = [];
    const downloads: { uri: string; text: string }[] = [];
    const bridge = new AppBridge(
      client,
      { name: "claude-test", version: "0" },
      {
        serverTools: {},
        serverResources: {},
        updateModelContext: { text: {} },
        downloadFile: {},
        message: { text: {} },
      },
      { hostContext: { ...(tool && { toolInfo: { id: 1, tool } }), theme: "light" } },
    );
    bridge.onupdatemodelcontext = (params) => {
      contexts.push(textOf(params.content ?? []));
      return Promise.resolve({});
    };
    // Claude asks the user first; the test is the user, and says yes.
    bridge.ondownloadfile = ({ contents }) => {
      for (const content of contents) {
        if (content.type === "resource" && "text" in content.resource) {
          downloads.push({ uri: content.resource.uri, text: content.resource.text });
        }
      }
      return Promise.resolve({});
    };
    const initialized = new Promise<void>((resolve) => {
      bridge.addEventListener("initialized", () => {
        resolve();
      });
    });
    await bridge.connect(transport);
    await page.goto("http://claude.localhost/host");
    // A view the host's policy keeps from starting never initializes; its inline note says why.
    const started = await Promise.race([
      initialized.then(() => true),
      page
        .frameLocator("#view")
        .locator("#refused")
        .waitFor()
        .then(
          () => false,
          () => false,
        ),
    ]);

    const result = await client.callTool({ name, arguments: args });
    if (!isCallToolResult(result)) throw new Error(`${name} answered with no tool result`);
    if (started) {
      await bridge.sendToolInput({ arguments: { ...args } });
      await bridge.sendToolResult(result);
    }
    return {
      bridge,
      frame: page.frameLocator("#view"),
      result,
      contexts,
      downloads,
      errors,
      callAppTool: async (appTool, appArgs) => {
        const called = await bridge.callTool({ name: appTool, arguments: { ...appArgs } });
        return { text: textOf(called.content), isError: called.isError === true };
      },
    };
  }
}

export const test = base.extend<{ claude: Claude }>({
  claude: async ({ page }, use) => {
    const client = new Client({ name: "claude-test", version: "0" });
    await client.connect(new StreamableHTTPClientTransport(new URL(MCP_URL)));
    await use(new Claude(page, client));
    await client.close();
  },
});
