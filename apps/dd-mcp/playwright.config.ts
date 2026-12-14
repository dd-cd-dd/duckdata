import { defineConfig } from "@playwright/test";
import { PORT, SITE } from "./tests/e2e/site";

// Playwright is for the view in Claude's frame, and only build-chart's stream runs it: everything
// else is checked without a browser (`vp test`, and tests/site/ against a served site). The site is
// dist/ behind its real function, in wrangler's Pages runtime (workerd, _routes.json, _headers),
// built to be served from here. The inspector port is the next one, so two worktrees
// run side by side with DD_MCP_E2E_PORT two apart. The tests read the published lake.
export default defineConfig({
  testDir: ".",
  testMatch: ["tests/e2e/**/*.spec.ts", "src/tools/build-chart/**/*.e2e.ts"],
  timeout: 120_000,
  workers: 1,
  use: {
    baseURL: SITE,
    // The host and view pages are answered by Playwright, so Chromium gives them no address and
    // treats them as public; the site is on loopback, and Local Network Access would refuse every
    // request the view makes to it. In Claude both are public, so the check is off here.
    launchOptions: { args: ["--disable-features=LocalNetworkAccessChecks"] },
  },
  webServer: {
    // The same wrangler the justfile pins for every Pages deploy, reading wrangler.jsonc here.
    command: `VITE_SITE_URL=${SITE} pnpm build && WRANGLER_SEND_METRICS=false npx --yes wrangler@4.173.1 pages dev --ip localhost --port ${String(PORT)} --inspector-port ${String(PORT + 1)} --show-interactive-dev-session=false`,
    url: `${SITE}kb/index.json`,
    timeout: 180_000,
    stdout: "pipe",
  },
});
