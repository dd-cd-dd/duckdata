// The knowledge base the build serves under kb/ (vite.config.ts), in Node. The files are the
// repo's docs/ as they are, so a line grep_docs prints is the line in the repo; what the site does
// to them on the way to HTML (relative links to .md files become page URLs, links out of docs/
// become plain text) is not done here, because a relative link between .md files is already right
// where the paths are the files'. Which files, and the URL of each page, are the docs site's own.

import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { glob } from "tinyglobby";
import type { z } from "zod";
import { DOCS_GLOB, routeOf, urlOf } from "../../../dd-docs/src/routes";
import { DOCS_SITE } from "../site";
import { KB_LINE_BYTES, KbFile, KbIndex } from "./kb";

/**
 * Every doc under `docsDir` (DOCS_GLOB, listed as the docs site's glob loader lists it), each with
 * its bytes and its entry in the checked index. `files` is keyed by the path the index gives it
 * (`docs/…`). It throws on a line longer than KB_LINE_BYTES, naming the file and line.
 */
export async function buildKb(
  docsDir: string,
): Promise<{ index: KbIndex; files: ReadonlyMap<string, Uint8Array> }> {
  const sources = (await glob(DOCS_GLOB, { cwd: docsDir, expandDirectories: false })).sort();
  const files = new Map<string, Uint8Array>();
  const listed: z.input<typeof KbFile>[] = [];
  const encoder = new TextEncoder();
  for (const source of sources) {
    const bytes = await readFile(join(docsDir, source));
    // The title is the first level-1 ATX heading; fenced code (where `# ` starts a shell comment)
    // is skipped, and a closing run of #s is not part of the heading.
    let fence = "";
    let title = "";
    for (const [i, line] of new TextDecoder().decode(bytes).split(/\r?\n/).entries()) {
      if (encoder.encode(line).byteLength > KB_LINE_BYTES) {
        throw new Error(
          `docs/${source}:${String(i + 1)} is over ${String(KB_LINE_BYTES)} bytes, past which netgrep's line numbers drift`,
        );
      }
      if (title !== "") continue;
      const marker = /^ {0,3}(`{3,}|~{3,})/.exec(line)?.[1] ?? "";
      if (fence === "" && marker !== "") fence = marker;
      else if (fence !== "" && marker.startsWith(fence) && line.trim() === marker) fence = "";
      else if (fence === "") title = /^ {0,3}# +(.*?)(?: +#+)? *$/.exec(line)?.[1] ?? "";
    }
    const route = routeOf(source);
    const path = `docs/${source}`;
    files.set(path, bytes);
    listed.push({
      path,
      bytes: bytes.byteLength,
      title: title || route || "index",
      url: new URL(urlOf(route).slice(1), DOCS_SITE).href,
    });
  }
  return { index: KbIndex.parse({ files: listed }), files };
}
