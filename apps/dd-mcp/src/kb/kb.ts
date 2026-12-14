// The knowledge base as ls_docs and grep_docs see it: docs.mallard.fish as the markdown files behind
// it, at paths like docs/knowledge-base/bls/README.md. The build (./build.ts) serves each file
// under kb/ exactly as the repo has it and lists them in kb/index.json; the view loads that listing
// here, selects files with a glob, and reads (or greps) each from its own URL. No DOM and no Node:
// the build, the view and the function can all import this.

import { z } from "zod";
import { DOCS_SITE, PATHS } from "../site";

/**
 * The longest line, in bytes without its terminator, a doc may have. netgrep keeps at most 64 KiB
 * of a line it has not seen the end of (its MAX_TAIL_BYTES), and past that its line numbers drift,
 * so the build refuses a longer line rather than let grep_docs print wrong ones. grep_docs passes it
 * as netgrep's `maxLineBytes` (4096 by default), so no line is cut.
 */
export const KB_LINE_BYTES = 64 * 1024;

/**
 * A file's path as the tools show it: `docs/` and its path in the repo's docs/, ending `.md`. No
 * segment is empty, `.` or `..`, so a path names one file and its URL stays under kb/. Branded, so
 * only a checked path gets a URL (`kbFileUrl`).
 */
export const KbPath = z
  .string()
  .regex(/^docs(?:\/(?!\.{1,2}(?:\/|$))[^/]+)+$/, { error: "a path under docs/, with no . or .." })
  .endsWith(".md")
  .brand<"KbPath">();
export type KbPath = z.infer<typeof KbPath>;

export const KbFile = z.object({
  path: KbPath,
  /** Its size, as `ls -l` shows it. */
  bytes: z.int().nonnegative(),
  /** Its first `# ` heading outside fenced code, as written (inline markdown kept), or its route if it has none. */
  title: z.string().min(1),
  /** The docs.mallard.fish page it renders to, for the agent to cite. */
  url: z.url().startsWith(DOCS_SITE),
});
export type KbFile = z.infer<typeof KbFile>;

/** kb/index.json: every file, by path, each once. Directories are the paths' prefixes. */
export const KbIndex = z.object({
  files: z
    .array(KbFile)
    .refine(
      (files) => files.every((file, i) => i === 0 || (files[i - 1]?.path ?? "") < file.path),
      { error: "files must be sorted by path, each once" },
    ),
});
export type KbIndex = z.infer<typeof KbIndex>;

/** The index as the tools use it: its files, and every directory that holds one (`docs`, `docs/dev`, …), sorted. */
export type Kb = KbIndex & { dirs: string[] };

/** An index with its directories: every proper prefix of a path. */
export const kbOf = ({ files }: KbIndex): Kb => {
  const dirs = files.flatMap(({ path }) =>
    path
      .split("/")
      .slice(0, -1)
      .map((_, i, segments) => segments.slice(0, i + 1).join("/")),
  );
  return { files, dirs: [...new Set(dirs)].sort() };
};

/** Where the site serves a file's markdown: `<site>kb/<path>`, byte for byte the repo's file. */
export const kbFileUrl = (site: URL, path: KbPath): URL =>
  new URL(`${PATHS.kb}${path.split("/").map(encodeURIComponent).join("/")}`, site);

const loaded = new Map<string, Promise<Kb>>();

/**
 * The site's kb/index.json, checked, with its directories. Loaded once per site for the life of the
 * page, as it changes only with a deployment, and a deployment's view is a new page. A failed load
 * is not kept, so the next call tries again; every failure names the index's URL and what went
 * wrong, as it becomes the tool's answer.
 */
export const loadKb = (site: URL): Promise<Kb> => {
  const url = new URL(`${PATHS.kb}index.json`, site);
  const cached = loaded.get(url.href);
  if (cached) return cached;
  const where = `the knowledge base's index ${url.href}`;
  const loading = (async (): Promise<Kb> => {
    const response = await fetch(url).catch((cause: unknown) => {
      throw new Error(
        `${where} could not be fetched (${String(cause)}); the view may be blocked from ${url.origin}`,
      );
    });
    if (!response.ok) throw new Error(`${where} answered ${String(response.status)}`);
    const body: unknown = await response.json().catch((cause: unknown) => {
      throw new Error(`${where} is not JSON (${String(cause)})`);
    });
    const parsed = KbIndex.safeParse(body);
    if (!parsed.success) throw new Error(`${where} is not one:\n${z.prettifyError(parsed.error)}`);
    return kbOf(parsed.data);
  })();
  loaded.set(url.href, loading);
  loading.catch(() => loaded.delete(url.href));
  return loading;
};

/**
 * A glob as ripgrep's `-g` reads one (gitignore's rules, through the globset crate), as a test of a
 * file's or a directory's whole path. A glob with no `/` but a trailing one matches a name at any
 * depth (`README.md`, `*.md`); any other is the path from the top (`docs/dev/*.md`; a leading `/`
 * or `./` is dropped, and `.` is `docs`). A trailing `/` matches only directories. `*` and `?` stay
 * within a directory, `**` as a whole segment crosses any number of them (a trailing `/**` the
 * directory before it too, as bash's globstar reads it), `[abc]`, `[a-z]` and `[!abc]` are classes
 * within a directory, `{a,b}` alternatives, and `\` makes the next character literal. Case matters,
 * as on the site. It throws, as rg does, on an unclosed `[` or `{` and a nested `{`, and on a
 * leading `!`, which excludes in rg and so means nothing as the one glob a tool takes. A glob
 * matches a directory but not the files in it: what a directory selects is each tool's own.
 */
export const globMatcher = (written: string): ((path: string, kind: "file" | "dir") => boolean) => {
  // Paths are the repo's, so `./` anchors at its top as `/` does (`./docs/dev`), and `.` is all
  // of the knowledge base, as an agent writes `rg x .`.
  const glob = /^(?:\.\/+)*\.\/*$/.test(written) ? "/docs" : written.replace(/^(?:\.\/+)+/, "/");
  if (glob.startsWith("!")) {
    throw new Error(`the glob ${glob} excludes (a leading !): give one that names what to include`);
  }
  const dirsOnly = glob.endsWith("/");
  const body = glob.replace(/^\//, "").replace(/\/$/, "");
  // gitignore: a separator at the start or in the middle anchors the glob at the top.
  let source = glob.startsWith("/") || body.includes("/") ? "" : "(?:[^/]*/)*";
  let inBraces = false;
  for (let i = 0; i < body.length; i++) {
    const char = body.charAt(i);
    const atSegmentStart = i === 0 || ["/", "{", ","].includes(body.charAt(i - 1));
    if (char === "*" && body.charAt(i + 1) === "*") {
      const after = body.charAt(i + 2);
      if (atSegmentStart && after === "/") {
        source += "(?:[^/]*/)*";
        i += 2;
      } else if (atSegmentStart && ["", "}", ","].includes(after)) {
        // A trailing `/**` takes the directory itself too, as bash's globstar does (`ls docs/**`
        // lists docs/ as well); rg's selection is the same either way.
        source = body.charAt(i - 1) === "/" ? `${source.slice(0, -2)}(?:/.*)?` : `${source}.*`;
        i += 1;
      } else {
        source += "[^/]*";
        i += 1;
      }
    } else if (char === "*") source += "[^/]*";
    else if (char === "?") source += "[^/]";
    else if (char === "[") {
      // The class ends at the first ] after its first character (which may itself be ]).
      const negated = body.charAt(i + 1) === "!" || body.charAt(i + 1) === "^";
      const start = i + 1 + (negated ? 1 : 0);
      const end = body.indexOf("]", start + 1);
      if (end === -1) throw new Error(`the glob ${glob} has an unclosed [`);
      const set = body.slice(start, end).replace(/[\\\]^]/g, "\\$&");
      source += `(?!/)[${negated ? "^" : ""}${set}]`;
      i = end;
    } else if (char === "{") {
      if (inBraces) throw new Error(`the glob ${glob} nests a {, which rg does not allow`);
      inBraces = true;
      source += "(?:";
    } else if (char === "," && inBraces) source += "|";
    else if (char === "}" && inBraces) {
      inBraces = false;
      source += ")";
    } else {
      if (char === "\\" && i + 1 < body.length) i += 1;
      source += body.charAt(i).replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
    }
  }
  if (inBraces) throw new Error(`the glob ${glob} has an unclosed {`);
  const pattern = new RegExp(`^${source}$`, "u");
  return (path, kind) => (kind === "dir" || !dirsOnly) && pattern.test(path);
};

/**
 * The files a path or glob selects as rg's path arguments do (grep_docs): each file it matches, and
 * every file under a directory it matches, so `docs/dev` and `docs/*` select what `rg x docs/dev`
 * and the shell's `rg x docs/*` search. Listed in the index's order.
 */
export const kbSelect = (kb: Kb, glob: string): KbFile[] => {
  const matches = globMatcher(kbOperand(kb, glob));
  const dirs = kb.dirs.filter((dir) => matches(dir, "dir"));
  return kb.files.filter(
    ({ path }) => matches(path, "file") || dirs.some((dir) => path.startsWith(`${dir}/`)),
  );
};

/**
 * An operand as both tools read it: a docs.mallard.fish page URL (as `ls_docs` -l prints it, and
 * as the docs link to one another) is the path of the file it renders from, by an exact lookup in
 * the index; anything else is a path or glob, as written.
 */
export const kbOperand = (kb: Kb, operand: string): string => {
  if (!operand.startsWith(DOCS_SITE)) return operand;
  const page = operand.replace(/[#?].*$/, "").replace(/\/?$/, "/");
  return kb.files.find(({ url }) => url === page)?.path ?? operand;
};

/**
 * What to say of an operand that names nothing: what is in the deepest directory its leading,
 * glob-free part names (`docs` if none), as `under docs/dev are a.md, b/`.
 */
export const kbNearest = (kb: Kb, operand: string): string => {
  const parts = kbOperand(kb, operand)
    .replace(/^(?:\.\/+)+/, "")
    .split("/")
    .filter((part) => part !== "");
  let dir = "docs";
  for (let i = parts.length; i > 0; i--) {
    const at = parts.slice(0, i).join("/");
    if (kb.dirs.includes(at)) {
      dir = at;
      break;
    }
  }
  const under = [
    ...kb.dirs
      .filter((sub) => sub.slice(0, sub.lastIndexOf("/")) === dir)
      .map((sub) => `${sub.slice(dir.length + 1)}/`),
    ...kb.files
      .filter(({ path }) => path.slice(0, path.lastIndexOf("/")) === dir)
      .map(({ path }) => path.slice(dir.length + 1)),
  ].sort();
  return `under ${dir} are ${under.join(", ")}`;
};
