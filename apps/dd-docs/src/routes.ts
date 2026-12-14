import { fileURLToPath } from "node:url";

/** The markdown the site renders. It stays where it is; nothing is copied into the app. */
export const docsDir = new URL("../../../docs/", import.meta.url);
export const docsPath = fileURLToPath(docsDir);

/**
 * Which files under docs/ are docs, as a tinyglobby pattern (Astro's glob loader): every .md but
 * the CLAUDE.md files, which instruct agents. dd-mcp's knowledge base lists the same files.
 */
export const DOCS_GLOB = ["**/*.md", "!**/CLAUDE.md"];

/**
 * The route of a docs file, from its path relative to docs/, with no leading or trailing slash:
 * `dev/ARCHITECTURE.md` is `dev/ARCHITECTURE` and a README.md is its directory (`""` for the root).
 * Case is kept, as Cloudflare Pages paths are case-sensitive.
 */
export const routeOf = (relativePath: string): string =>
  relativePath.replace(/\.md$/, "").replace(/(^|\/)README$/, "");

/** The URL of a route, with the trailing slash every page is served at. */
export const urlOf = (route: string): string => (route === "" ? "/" : `/${route}/`);
