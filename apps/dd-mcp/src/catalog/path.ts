// How show_tables and show_columns are told which part of the lake: one grammar of lake paths, so
// a name one tool prints, the other tool and SQL take back. No DOM and no data layer: the tools'
// tool.ts files import it, and the function is built from those.

import { z } from "zod";

/**
 * One name of a lake path, or a column glob: SQL-quoted (`"odd.name"`, `""` for a quote inside),
 * taken as written; or bare, where `*` matches any run of characters and `?` one. Case is
 * ignored, as DuckDB ignores it.
 */
const NAME = String.raw`"(?:[^"]|"")+"|[^."\s]+`;

/**
 * A dotted path into the lake: `lake.data.bls.ces.annual`, `data.bls.ces`, `data.**.*_annual`.
 * `lake.` is optional, `lake` alone is the whole lake, and `**` matches any number of names.
 */
export const LakePath = z
  .string()
  .trim()
  .regex(
    new RegExp(`^(?:${NAME})(?:\\.(?:${NAME}))*$`),
    "a lake path is dot-separated names, such as data.bls.ces or lake.data.bls.ces.annual",
  );

/** A glob of one column name: `*_fips`, `year`, `"Odd Name"`. */
export const ColumnGlob = z
  .string()
  .trim()
  .regex(new RegExp(`^(?:${NAME})$`), "a column glob is one name, such as *_fips");

/** Each entry once, so a repeat is answered once. Put it after any default, which it would hide. */
export const once = (entries: readonly string[]): string[] => [...new Set(entries)];

/** A path as what it matches, name by name: a quoted name as written, a bare one as a glob. */
export type Pattern = readonly (RegExp | "**")[];

/** One name (NAME) as what it matches. */
export const nameMatcher = (name: string): RegExp => {
  const escape = (text: string): string => text.replace(/[\\^$*+?.()|{}[\]]/g, "\\$&");
  const source = name.startsWith('"')
    ? escape(name.slice(1, -1).replaceAll('""', '"'))
    : escape(name).replaceAll("\\*", "[^]*").replaceAll("\\?", "[^]");
  return new RegExp(`^${source}$`, "i");
};

/** A LakePath's names as written, `lake` dropped, and the pattern they make. */
export function lakePattern(path: string): { readonly names: string[]; readonly pattern: Pattern } {
  const written = path.match(new RegExp(NAME, "g")) ?? [];
  const names = /^"?lake"?$/i.test(written[0] ?? "") ? written.slice(1) : written;
  return { names, pattern: names.map((name) => (name === "**" ? "**" : nameMatcher(name))) };
}

/**
 * Whether `pattern` matches `names` (a schema's or a table's path, without `lake`): whole, or,
 * with `under`, a leading run of them, which is a schema the path is under.
 */
export function matches(pattern: Pattern, names: readonly string[], under: boolean): boolean {
  const [first, ...rest] = pattern;
  if (first === undefined) return under || names.length === 0;
  if (first === "**") {
    return Array.from({ length: names.length + 1 }, (_, i) => i).some((i) =>
      matches(rest, names.slice(i), under),
    );
  }
  const [name, ...more] = names;
  return name !== undefined && first.test(name) && matches(rest, more, under);
}
