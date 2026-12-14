// The Pages function: dist/_worker.js, which the build bundles from this file (vite.config.ts).
// `virtual:dd-mcp/site` is made by that build: every src/tools/<slug>/tool.ts, the built view,
// and the address the build is for. pages/_routes.json sends this /mcp and /lake/* only.

import site from "virtual:dd-mcp/site";
import { createHandler } from "./mcp";

export default createHandler(site);
