// Where the tests serve the site. Set DD_MCP_E2E_PORT to run beside another worktree's tests: the
// site takes that port and wrangler's inspector the next.
export const PORT = Number(process.env["DD_MCP_E2E_PORT"] ?? 8845);
export const SITE = `http://localhost:${String(PORT)}/`;
export const MCP_URL = `${SITE}mcp`;
