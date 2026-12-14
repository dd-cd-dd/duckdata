# ls_docs

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

**Contract.** `ls -p` over the markdown files behind docs.mallard.fish, as GNU ls lists them once
the shell has expanded each glob. State: done (2026-12-13).

| Field   | ls flag  | Default    | What it does                                                                            |
| ------- | -------- | ---------- | --------------------------------------------------------------------------------------- |
| `paths` | operands | `[docs/*]` | Paths or globs under `docs/`; each names files (listed by path) and directories         |
| `long`  | `-l`     | `false`    | Each file's size in bytes, its title (first `# ` heading) and its docs.mallard.fish URL |

The input is a strict object, so a flag it does not take (`recursive`) is refused by name, by the
server's check and the view's alike, rather than dropped.

**Output**, matched line for line against GNU ls (coreutils 8.32) in the tests (`LC_ALL=C ls -p`, bash with
`globstar`):

- operands that name nothing first, as ls complains of them: `ls: cannot access 'docs/nope': No
  such file or directory`, then a line of the tool's own for each, saying what is there instead
  (`docs/nope names nothing: under docs are README.md, dev/, knowledge-base/, sourcing/.`); the
  tests compare the rest with ls. If nothing at all was named, the call fails with these lines
- then the files the operands name, by their paths, one per line
- then each directory's contents, a blank line between blocks, under a heading when there is more
  than one operand (as ls decides), directories marked with a trailing `/` (`-p`). The heading is
  the directory as the shell's expansion names it: `docs/dev:`, or `docs/dev/:` from a glob ending
  in `/` (`docs/*/`), and `docs/:` for the directory a trailing `**` matched with no segment
  (`docs/**`, as bash's globstar gives it)
- names sorted by code point, as `LC_ALL=C` sorts and as the index is sorted

`long` adds columns: the size right-aligned, the name padded, then the title and the URL; a
directory's line is its name alone. For example:

```
docs/dev:
24165  ARCHITECTURE.md          Architecture  https://docs.mallard.fish/dev/ARCHITECTURE/
 1206  concurrency.md           Concurrency  https://docs.mallard.fish/dev/concurrency/
```

**Every file traces to its page.** `long` prints each file's URL from the index. In the short form
the rule is in the server's `instructions`, which every tool shares: `docs/<p>.md` renders at `https://docs.mallard.fish/<p>/`, and a
`README.md` at its directory's page. The view links each file to its page either way (through the
host's `openLink`), with its title beside it.

**What it reads.** Only `kb/index.json`, through `loadKb` (`src/kb/`): files with their sizes,
titles and URLs, and `dirs`. `globMatcher(glob)(path, "file" | "dir")` tests each operand against
every file and directory, which is the shell's expansion. Nothing is fetched per file, and no
DuckDB is started.

**Decisions.**

- **Globs read as `rg -g` reads them, not as bash does**, because both tools share `globMatcher`.
  The two agree on every glob with a `/` in it, which is every case in the tests, `docs/**` and
  `docs/**/` included (a trailing `/**` takes the directory itself, as globstar does). They differ
  on a glob with no `/`: `README.md` names every README at any depth here, where bash would look
  for a `README.md` beside `docs/` and find nothing.
- **`.` and `./`**: `.` is `docs` (`ls_docs .` lists the knowledge base's top), and a leading
  `./` is dropped, so `./docs/dev` is `docs/dev` and is headed so. `./README.md` is the repo's own,
  which the knowledge base has not.
- **An operand named twice is listed once**, where ls lists it again (`ls docs/dev docs/dev/`
  prints the directory twice). Overlapping globs (`docs/**/README.md docs/sourcing/*`) would
  otherwise repeat files for no gain.
- **`-p` always.** Without colour, a directory is otherwise indistinguishable from a file.
- **No `-R`.** `docs/**/*.md` lists every file by path in one call, which is what a recursive
  listing is for here. No sort or filter flags: there are 88 files.
- **`long` off by default**, as `ls`. The short listing of `docs/*` is 250 characters; the long one
  of every doc is 17,413 (measured 2026-12-13).
- **No paging.** The whole corpus in long form is a sixth of what one answer carries, so only
  many operands make a listing longer than `ANSWER_CHARS`. Such a listing is answered with its
  length and a request for fewer paths instead of being cut (tested with 2,000 operands); the view
  still draws all of it. Paging would add an `offset` field that no listing of this corpus needs.
- **Links.** The view opens a docs page through the host's `openLink`; if the host refuses it or
  fails to answer, a new tab is tried.

**Performance.** Everything comes from `kb/index.json`, loaded once per view: the first call in
a view took 7 ms and later ones 1 ms in Chromium (vp dev, 2026-12-13), and its view loads no wasm
(netgrep is imported by `grep_docs` only on its first search).

**Tests.** `ls.test.ts`: 21 listings compared line for line with real GNU ls (`LC_ALL=C ls -p`,
bash with `globstar`) over the repo's `docs/`, the one `docs/CLAUDE.md` line removed, as the
knowledge base leaves it out: a directory with and without a trailing `/`, `docs/*`, `docs/*/`,
`docs/**`, `docs/**/`, `docs/**/*.md`, `docs/**/README.md`, `docs/dev/*.md`, braces, a bracket
class and a negated one, `?`, files named in reverse order, a file with a directory, globs of files
with globs of directories, a missing operand, and the default. Then the long format's columns, a
glob with no `/`, `.` and `./`, operands that name nothing, a glob `globMatcher` refuses, an unknown flag, and a
listing too long for one answer. They run on `toolContext({ lake: false })`: the real `kb/` served
from the test, no DuckDB.
