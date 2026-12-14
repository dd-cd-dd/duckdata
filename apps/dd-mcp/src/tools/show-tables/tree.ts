// show_tables without the view: the catalog (src/catalog/) as a tree, which schemas a call's paths
// pick, and the trees drawn as text the way `tree` draws a directory. No DOM, so the tests read it
// in Node.

import { CATALOG_SQL } from "../../catalog/catalog";
import { lakePattern, matches } from "../../catalog/path";
import { ANSWER_CHARS, counted, next, ONE_ANSWER } from "../../answer";

/** A table as the tree draws it. */
export interface Table {
  readonly name: string;
  readonly comment: readonly string[];
  readonly rows: bigint;
}

/** A schema and everything under it. The lake itself is the schema with the empty path. */
export interface Schema<T = Table> {
  readonly name: string;
  /** Its names from the top, without `lake`: `["data", "bls", "ces"]`. */
  readonly path: readonly string[];
  /** Its full name as SQL writes it: `lake.data.bls.ces`, or `lake`. */
  readonly full: string;
  readonly schemas: readonly Schema<T>[];
  readonly tables: readonly T[];
  /** How many tables it holds, at any depth. */
  readonly count: number;
}

const byName = (a: { readonly name: string }, b: { readonly name: string }): number =>
  a.name < b.name ? -1 : a.name > b.name ? 1 : 0;

/**
 * The schema at `top` (the whole lake by default) as a tree of catalog rows, each level's
 * schemas and tables sorted by name. Rows outside it are left out, so the rows of one part of
 * the catalog are enough for that part. `quoted` writes a name as SQL must.
 */
export function catalogTree<T extends { readonly name: string }>(
  rows: readonly { readonly path: readonly string[]; readonly tables: readonly T[] }[],
  quoted: (name: string) => string,
  top: readonly string[] = [],
): Schema<T> {
  const grow = (path: readonly string[]): Schema<T> => {
    const under = rows.filter((row) => path.every((n, i) => row.path[i] === n));
    const schemas = under
      .filter((row) => row.path.length === path.length + 1)
      .map((row) => grow(row.path))
      .sort(byName);
    // The lake itself, the empty path, has no row and no tables of its own.
    const tables = under
      .filter((row) => row.path.length === path.length)
      .flatMap((row) => row.tables);
    return {
      name: path.at(-1) ?? "lake",
      path,
      full: ["lake", ...path].map(quoted).join("."),
      schemas,
      tables: tables.toSorted(byName),
      count: schemas.reduce((sum, schema) => sum + schema.count, tables.length),
    };
  };
  return grow(top);
}

/**
 * The schemas the paths pick, in the order asked: every schema a path matches whole (a glob may
 * match several), one picked twice or under another picked drawn once, within the other. A path
 * that picks nothing is left to the caller, as `unpicked`.
 */
export function pickSchemas<T>(
  lake: Schema<T>,
  paths: readonly string[],
): { readonly picked: Schema<T>[]; readonly unpicked: string[] } {
  const all: Schema<T>[] = [];
  const walk = (schema: Schema<T>): void => {
    all.push(schema);
    for (const child of schema.schemas) walk(child);
  };
  walk(lake);
  const unpicked: string[] = [];
  const found = paths.flatMap((path) => {
    const { pattern } = lakePattern(path);
    const hits = all.filter((schema) => matches(pattern, schema.path, false));
    if (hits.length === 0) unpicked.push(path);
    return hits;
  });
  const picked = found.filter(
    (schema, i) =>
      found.indexOf(schema) === i &&
      !found.some(
        (outer) =>
          outer.path.length < schema.path.length &&
          outer.path.every((n, j) => schema.path[j] === n),
      ),
  );
  return { picked, unpicked };
}

/**
 * The trees as the agent reads them, drawn as `tree` draws directories: each schema with how many
 * tables it holds, each table with its rows and its comment's first line as a SQL comment, the
 * comment's other lines under it. `missed` (a sentence for each path that picked nothing) comes
 * first. A drawing longer than one answer (ANSWER_CHARS, what Claude keeps of an app tool's
 * result) is answered, rather than cut, with as many levels of schemas alone as fit; if not even
 * one level fits, with the query that lists the catalog through run_sql, which pages.
 */
export function drawTrees(
  trees: readonly Schema[],
  missed: readonly string[],
  quoted: (name: string) => string,
  limit: number = ANSWER_CHARS,
): string {
  const note = missed.join("\n");
  // `depth` levels of schemas under each tree, and every table under those or none.
  const draw = (depth: number, withTables: boolean): string =>
    trees
      .map((tree) => {
        const lines = [`${tree.full} (${counted(tree.count, "table")})`];
        const walk = (schema: Schema, prefix: string, level: number): void => {
          const entries = [
            ...(level < depth ? schema.schemas : []).map((child) => ({
              kind: "schema" as const,
              child,
            })),
            ...(withTables ? schema.tables : []).map((table) => ({
              kind: "table" as const,
              table,
            })),
          ];
          for (const [i, entry] of entries.entries()) {
            const last = i === entries.length - 1;
            const branch = `${prefix}${last ? "└── " : "├── "}`;
            const under = `${prefix}${last ? "    " : "│   "}`;
            if (entry.kind === "schema") {
              const { child } = entry;
              lines.push(`${branch}${quoted(child.name)} (${counted(child.count, "table")})`);
              walk(child, under, level + 1);
            } else {
              const [first, ...rest] = entry.table.comment;
              const about = first === undefined ? "" : ` -- ${first}`;
              const name = quoted(entry.table.name);
              lines.push(`${branch}${name} (${counted(entry.table.rows, "row")})${about}`);
              for (const line of rest) lines.push(`${under}-- ${line}`);
            }
          }
        };
        walk(tree, "", 0);
        return lines.join("\n");
      })
      .join("\n\n");
  const joined = (...parts: string[]): string => parts.filter((p) => p !== "").join("\n\n");
  const full = joined(note, draw(Infinity, true));
  if (full.length <= limit) return full;
  const over = `The tree is ${counted(full.length, "character")}, longer than ${ONE_ANSWER}`;
  const deeper = trees.flatMap((tree) => tree.schemas)[0]?.full;
  let fitted = joined(
    note,
    `${over}, and not even its schemas fit.\n${next("run_sql", { sql: CATALOG_SQL })}`,
  );
  for (let depth = 1, previous = ""; ; depth++) {
    const schemas = draw(depth, false);
    const answer = joined(
      note,
      `${over}, so here are its schemas alone, ${counted(depth, "level")} down, each with how many tables it holds.${deeper === undefined ? "" : `\n${next("show_tables", { schemas: [deeper] })}`}`,
      schemas,
    );
    if (schemas === previous || answer.length > limit) return fitted;
    fitted = answer;
    previous = schemas;
  }
}
