// The docs as ls_docs and grep_docs see them: the markdown files behind docs.mallard.fish, at
// paths like docs/knowledge-base/bls/README.md, listed with their sizes, titles and pages in
// kb/index.json (built by apps/dd-mcp/src/kb/build.ts). Paths, globs and page URLs are read here
// once for both tools. No DOM: the tests read it in Node.

import { z } from "zod";
import { KB } from "./protocol";

const DocFile = z.object({
  path: z.string(),
  bytes: z.int().nonnegative(),
  /** Its first `# ` heading, as written. */
  title: z.string(),
  /** The docs.mallard.fish page it renders to. */
  url: z.string(),
});
export type DocFile = z.infer<typeof DocFile>;

/** Every file, sorted by path, and every directory that holds one (docs, docs/dev, …). */
export interface Docs {
  readonly files: readonly DocFile[];
  readonly dirs: readonly string[];
}

export const docsOf = (files: readonly DocFile[]): Docs => {
  const dirs = files.flatMap(({ path }) =>
    path
      .split("/")
      .slice(0, -1)
      .map((_, i, parts) => parts.slice(0, i + 1).join("/")),
  );
  return { files, dirs: [...new Set(dirs)].sort() };
};

let loading: Promise<Docs> | undefined;

/** kb/index.json, loaded once per sidebar (it changes only with a deploy); a failure is retried. */
export const loadDocs = (): Promise<Docs> => {
  loading ??= (async () => {
    const url = `${KB}index.json`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} answered ${String(response.status)}`);
    const index = z.object({ files: z.array(DocFile) }).parse(await response.json());
    return docsOf(index.files);
  })();
  loading.catch(() => (loading = undefined));
  return loading;
};

/** Where a file's markdown is served, byte for byte. */
export const markdownUrl = (path: string): string =>
  `${KB}${path.split("/").map(encodeURIComponent).join("/")}`;

/**
 * A path, glob or page URL as written, as a glob over the paths: a docs.mallard.fish page URL is
 * the file it renders from, `.` is docs, and a leading ./ or / is dropped.
 */
export const operand = (docs: Docs, written: string): string => {
  if (/^https?:\/\/docs\.mallard\.fish(\/|$)/.test(written)) {
    const page = written.replace(/[#?].*$/, "").replace(/\/?$/, "/");
    return docs.files.find(({ url }) => url === page)?.path ?? written;
  }
  const path = written.replace(/^(?:\.?\/+)+/, "");
  return path === "." || path === "" ? "docs" : path;
};

/**
 * A glob as a test of a file's or directory's path. `*` and `?` match within a name, `**` across
 * names (`docs/**` takes docs itself too), `[a-z]`/`[!a]` and `{a,b}` as in bash. A glob with no
 * `/` matches a name at any depth (README.md, qcew); a trailing `/` matches only directories.
 */
export const matcher = (glob: string): ((path: string, kind: "file" | "dir") => boolean) => {
  const dirsOnly = glob.endsWith("/");
  const body = glob.replace(/\/+$/, "");
  let source = body.includes("/") ? "" : "(?:[^/]*/)*";
  let braces = 0;
  for (let i = 0; i < body.length; i++) {
    const char = body.charAt(i);
    if (body.startsWith("/**", i) && i + 3 === body.length) {
      source += "(?:/.*)?";
      i += 2;
    } else if (body.startsWith("**/", i)) {
      source += "(?:[^/]*/)*";
      i += 2;
    } else if (body.startsWith("**", i)) {
      source += ".*";
      i += 1;
    } else if (char === "*") source += "[^/]*";
    else if (char === "?") source += "[^/]";
    else if (char === "[" && body.includes("]", i + 2)) {
      const end = body.indexOf("]", i + 2);
      const negated = ["!", "^"].includes(body.charAt(i + 1));
      const set = body.slice(i + (negated ? 2 : 1), end).replace(/[\\\]^]/g, "\\$&");
      source += `(?!/)[${negated ? "^" : ""}${set}]`;
      i = end;
    } else if (char === "{") {
      braces += 1;
      source += "(?:";
    } else if (char === "," && braces > 0) source += "|";
    else if (char === "}" && braces > 0) {
      braces -= 1;
      source += ")";
    } else source += char.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
  }
  if (braces > 0) throw new Error(`the glob ${glob} has an unclosed {`);
  const pattern = new RegExp(`^${source}$`, "u");
  return (path, kind) => (kind === "dir" || !dirsOnly) && pattern.test(path);
};

/** The files a path or glob names, as rg's path arguments: each file, and all under each directory. */
export const select = (docs: Docs, written: string): DocFile[] => {
  const matches = matcher(operand(docs, written));
  const dirs = docs.dirs.filter((dir) => matches(dir, "dir"));
  return docs.files.filter(
    ({ path }) => matches(path, "file") || dirs.some((dir) => path.startsWith(`${dir}/`)),
  );
};

/** What to say of an operand that names nothing: what is in the deepest directory it starts in. */
export const nearest = (docs: Docs, written: string): string => {
  const parts = operand(docs, written).split("/");
  const dir =
    parts.map((_, i) => parts.slice(0, i + 1).join("/")).findLast((at) => docs.dirs.includes(at)) ??
    "docs";
  const under = [
    ...docs.dirs.filter((sub) => parentOf(sub) === dir).map((sub) => `${nameOf(sub)}/`),
    ...docs.files.filter(({ path }) => parentOf(path) === dir).map(({ path }) => nameOf(path)),
  ].sort();
  return `under ${dir}/ are ${under.join(", ")}`;
};

export const parentOf = (path: string): string => path.slice(0, path.lastIndexOf("/"));
export const nameOf = (path: string): string => path.slice(path.lastIndexOf("/") + 1);
