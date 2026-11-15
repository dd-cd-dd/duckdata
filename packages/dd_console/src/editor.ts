// The editor's contract with the console. It lives in a .ts file, not in Editor.svelte's module
// script, so typed lint can see it from App.svelte.

import type { SQLNamespace } from "@codemirror/lang-sql";
import type { CatalogNode } from "./shared/protocol";

/** What the console may do to the editor: insert at the cursor, and read the whole text. */
export interface EditorApi {
  insert: (text: string) => void;
  getText: () => string;
}

/** Completion data: none before the engine is ready, then the lake's catalog and keywords. */
export type Completion =
  { kind: "none" } | { kind: "lake"; nodes: CatalogNode[]; keywords: string[] };

/** The catalog as nested completion namespaces: schema → … → table → columns (with types). */
export function catalogNamespace(nodes: readonly CatalogNode[]): Record<string, SQLNamespace> {
  return Object.fromEntries(
    nodes.map((node): [string, SQLNamespace] => [
      node.name,
      node.kind === "schema"
        ? catalogNamespace(node.children)
        : node.columns.map((c) => ({ label: c.name, detail: c.type, type: "property" })),
    ]),
  );
}
