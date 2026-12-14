# grep_docs

What the agent sees is `tool.ts`; this file is the tool's contract and what is known about building
it. The tool's stream owns this directory and keeps this file current.

**Contract.** `rg -n -H --sort path` over the markdown files behind docs.mallard.fish, run by
netgrep (ripgrep's regex crate in WebAssembly) in the view, with long output paged. State: done
(2026-12-13).

| Field            | rg flag                                           | Default  | What it does                                                |
| ---------------- | ------------------------------------------------- | -------- | ----------------------------------------------------------- |
| `pattern`        | PATTERN                                           | required | A Rust regex, or literal text with `fixed_strings`          |
| `paths`          | PATH...                                           | `[docs]` | Paths or globs under `docs/`; a directory is searched whole |
| `case`           | `-S` / `-s` / `-i`                                | `smart`  | Smart case, case-sensitive, or case-insensitive             |
| `fixed_strings`  | `-F`                                              | `false`  | The pattern is literal                                      |
| `word_regexp`    | `-w`                                              | `false`  | Whole words only                                            |
| `max_count`      | `-m`                                              | (none)   | At most this many matching lines from each file             |
| `context`        | `-C`                                              | `0`      | Lines before and after each match                           |
| `before_context` | `-B`                                              | (none)   | Lines before, in place of `context`'s                       |
| `after_context`  | `-A`                                              | (none)   | Lines after, in place of `context`'s                        |
| `output`         | (none), `-o`, `-l`, `--files-without-match`, `-c` | `lines`  | What is printed: matching lines, matches, paths, or counts  |
| `offset`         | (none)                                            | `0`      | The output line a page starts at                            |

The flags that cannot combine in rg (`-o`, `-l`, `--files-without-match`, `-c`) are one `output`
rather than four booleans that could disagree, and each field is named after rg's long flag so an
agent's rg habits carry over. The input is a strict object: a flag it does not take (`multiline`)
is refused by name, by the server's check and the view's alike, rather than dropped.

**Output**, matched byte for byte against ripgrep 14.1.1 and 13.0.0 in the tests (`rg --sort path
-n -H --no-heading -g '!CLAUDE.md'` with the same flags):

- a path that selects no file first, as rg says it: `rg: docs/nope: No such file or directory
  (os error 2)`, then a line of the tool's own saying what is there instead (`docs/nope names
  nothing: under docs are …`); the other paths are still searched. If no path selects a file, the
  call fails with these lines.
- match lines `path:N:text`, context lines `path-N-text`, and `--` between groups that are not
  adjacent, within a file and between files, when there is context. Context applies to `lines`
  and `only_matching` only; rg ignores it for paths and counts, and so does this.
- `only_matching`: each match on its own line, `path:N:match`, an empty match too (`^` prints
  `path:N:` for every line, as rg does); `files_with_matches` and `files_without_match`: one path
  a line; `count`: `path:N`, for files with a match
- `max_count`: the first N matching lines of each file. As in rg 13 and 14 (both checked), a later
  match that falls inside those lines' context is printed as a match and does not extend it, and
  `count` gives at most N.
- paths in the order given, each one's files in path order, as rg searches its operands with
  `--sort path` (`docs/sourcing docs/dev` prints sourcing first); a file several paths name is
  searched once (below)
- `before_context` and `after_context` replace `context`'s lines on their side, as rg 14 reads
  `-C 3 -A 1` in either order (rg 13 lets the last of them set both sides)
- nothing matching: `Nothing matches in the N files searched.` (rg prints nothing and exits 1)
- a pattern the engine refuses: `grep_docs failed:` and rg 14's own message, without its `rg: `
  prefix (`regex parse error: … error: look-around, including look-ahead and look-behind, is not
  supported`). Where rg 14 goes on to suggest a flag, `--pcre2` for look-around and
  backreferences or `-U` for a `\n`, the answer says this tool has neither and what to do instead.

**Paging.** An answer reaches the agent only up to `ANSWER_CHARS` (100,000 characters), and Claude
drops the rest without a word. So output is cut into pages of whole lines, each at most
`ANSWER_CHARS` less 200 for its trailer, which says where the next starts and how to need fewer:
`[lines 1-406 of 5466; call again with offset=406 for the next, or narrow it: fewer paths,
max_count, or output "count" to see where the matches are]`; the last page of several ends
`[lines 5317-5466 of 5466, the last]`. `offset` counts output lines (separators included), so the
pages joined are rg's output exactly (tested on `the`: 5,466 lines, 25 pages). No line is ever cut:
the build keeps every line under 64 KiB, so one always fits. Each page runs the search again
rather than keeping output anywhere: it is deterministic over one deployment's files, and cheap
(below).

**How each flag reaches netgrep.** netgrep takes a pattern and nothing else, with ripgrep's smart
case built in:

- `-F` escapes the characters Rust's `regex::escape` escapes (`\.+*?()|[]{}^$#&-~`); every one of
  them was checked to compile escaped.
- `-w` wraps the pattern as rg 14 does, `\b{start-half}(?:…)\b{end-half}`; netgrep's regex crate
  has those assertions (checked: `foo` matches `foo-bar` and not `foobar`). rg 13 builds `-w`
  differently; under rg 13 the tests still select the same lines in every case.
- `-s` and `-i` prefix `(?-i)` or `(?i)`, which the regex crate applies over netgrep's smart case
  (checked both ways).
- Context needs lines netgrep does not yield. A file with at least one match is read once more,
  whole, from the browser's cache (it was just read and checked), split on `\n` alone as netgrep
  splits it, with any `\r` kept as rg keeps it.
- Every file is read whole by `grep` (the largest is 258 kB), even for `-l`, so the bytes netgrep
  read can be compared with the file's size in the index. netgrep searches whatever body comes back
  and checks no status, and `loadKb` keeps the index for the life of the view, so a doc dropped or
  rewritten by a later publish while the view stayed open would otherwise be searched as the
  site's 404 page. A file that differs fails the call, naming it; so does a fetch that fails,
  where netgrep's own error names no URL. netgrep awaits its engine's wasm inside the same loop, and
  a failed load of it is the same `TypeError` (kept for the module's life), so that answer names
  both: `docs/x.md could not be fetched from <url>, or netgrep's engine (a .wasm under
  <site>assets/) could not load (Failed to fetch); a new view loads both again`. `-c` counts `grep`'s hits, which are lines, as rg counts.
- A pattern the engine refuses fails before any fetch, and the answer carries ripgrep's own
  message (`regex parse error: … unclosed group`).

**Where it runs: the page.** A search is a fetch with a short synchronous regex pass over each
block between awaits, and the largest file is 258 kB, so no pass holds the page long. A worker of
its own would cost a start-up and a second copy of the 1.17 MB wasm for no gain; the DuckDB worker
would make a grep wait behind any query on its one connection. It needs no DuckDB, so
`context.lake` is never started. It passes the call's `signal` to every fetch, and reports
progress as files finish.

**First and repeat calls.** netgrep is imported on the first search, not with the page, because
importing it starts the wasm download: no other tool's view fetches it (checked: `ls_docs`'s view
in Chromium loads no wasm). A view's first search also loads `kb/index.json` and revalidates each
file it reads (`kb/` is `no-cache`). After that, a file the view has read and found the size the
index lists is read with `cache: "force-cache"`: the index is kept for the view's life, so the
cached copy is the one it was checked against, and a repeat search on an open view (an app-tool
call) fetches nothing. An entry the browser has dropped is fetched and checked again. Measured
2026-12-13 in headless Chromium 159, all 88 docs:

| Call (one open view, vp dev)       | Time   | Docs over the network |
| ---------------------------------- | ------ | --------------------- |
| first search: engine, index, files | 106 ms | 88                    |
| `DuckLake` again                   | 34 ms  | 0                     |
| `DuckLake`, context 3              | 33 ms  | 0                     |
| `the`, page 1 (406 lines of 5,466) | 58 ms  | 0                     |
| `the`, offset 2000                 | 56 ms  | 0                     |
| `QCEW`, count                      | 31 ms  | 0                     |

Before the cache was used, a repeat search on a view served by `wrangler pages dev` took 273 ms, of
which 250 ms was 88 revalidations; each new view (each server-tool call mounts one) still pays them
once, 261 ms in all for `DuckLake` against wrangler with the wasm already in the HTTP cache. In
Node, where fetch has no cache, a first search of every doc took 169 ms and repeats 47 to 103 ms.

**Deliberate differences from rg.**

- **The regex dialect is rg 14's.** netgrep's regex crate is the one rg 14 uses, so syntax rg 13
  refuses or reads otherwise (`\<lake\>`, `\b{start}`, `(?<name>…)`, `\A`, `\z`) behaves as in
  rg 14. Measured over 45 patterns in the main README's netgrep section.

- **Smart case by default**, where rg is case-sensitive unless told `-S`. It is netgrep's own
  behaviour and the friendlier one for prose: `ducklake` finds `DuckLake`. `case: "sensitive"` is
  rg's default.
- **`-H` always**: rg omits the path when its one operand is a file; here every line names its
  file, so a page read on its own still says where each line is.
- **Paths are globs too** (`kbSelect`, `src/kb/`). A shell would expand `docs/*` before rg saw
  it; the result is the same. A glob with no `/` matches a name at any depth: `README.md` is every
  README, and `qcew` every directory of that name with everything under it (where `rg -g qcew docs`
  would select nothing).
- **A file is searched once**, however many paths name it. rg searches it again for each operand,
  so `docs/dev docs/dev/x.md`, or the shell's expansion of `docs/**/*qcew*` (a directory and two
  files in it), would print the same lines twice and spend a page on them. ls_docs lists an
  operand named twice once too.
- **`.` and `./`**: `.` is `docs`, and a leading `./` is dropped (`./docs/dev`), where rg would
  print `./docs/...`. `./README.md` is the repo's own, which the knowledge base has not.

**Left out, and why.**

- **Multiline (`-U`)**: netgrep's engine is built with `\n` as its line terminator and refuses a
  pattern that can match it (`the literal "\n" is not allowed in a regex`, the message rg 13 and 14 give
  without `-U`). Another engine would not be ripgrep's.
- **`-v`**, **`-e`** (several patterns; alternation does it), **`-t`** (every file is
  markdown), **`--heading`** (the piped form is the one agents parse). Each would be a field few
  calls use.

**Known differences from rg, from the engine.** netgrep leaves out an empty match at the very end
of a non-empty line (measured: `\b` on `# Concurrency` gives the boundary at 2 and not the one at
13; `$` gives a range only on empty lines). Only `only_matching` prints ranges, so only `-o` with a
pattern that can match the empty string at a line's end (`$`, `\b`, `x*`) prints fewer `path:N:`
lines than rg. Matching lines, counts and paths are unaffected.

**Tests.** `grep.test.ts` runs the tool on `toolContext({ lake: false })` (the real `kb/` served
from the test, no DuckDB) and compares it byte for byte with real rg over the repo's `docs/`. `RG`
names the binary (default `rg`): `RG=/path/to/rg14 pnpm exec vp test src/tools/netgrep-kb`; with
an older rg or none, the suite says so in one warning line. The rg flags come from the call's own
arguments, so each case is written once. The cases are a corpus of 60 searches an agent would
write over these docs: names and identifiers, SQL, URLs, markdown headings, tables, links and
fences, dates, non-ASCII text (which checks `-o`'s UTF-16 offsets), POSIX and Unicode classes,
class intersection, `(?x)`, `(?P<name>)`, each case setting, an inline `(?i)` under `-s`, `-F`
with regex characters, a backslash and a dash, `-F` with `-w`, `-w` around non-word characters,
with alternation and with `-o`, `-C`, `-A` alone, `-B` with `-A`, `-A` in place of `-C`'s,
`-o` with context, a context wider than a file, `-l`, `--files-without-match`, `-c`, context
with `-l` and `-c`, `-o` of `^` and of `\B`, `-m` alone and with `-c`, `-C`, `-B`, `-o` and
`--files-without-match`, a whole file read with `^`, and paths out of path order. Then globs as
the shell expands them (bash with globstar, C locale) and as `rg -g` reads a name with no `/`;
overlapping paths, against rg over the same files named once; and the pages of `the` joined.
Under rg 14 it also compares six searches only rg 14 reads this way (five in rg-14-only syntax,
and `-C 2 -B 0`), and seven refusals message for message. Without rg those comparisons are
skipped. The rest need no rg: the `--pcre2` and `-U` hints, `.` and `./`, a path that selects
nothing, no match, an offset past the end, an unknown flag, a file served as a 404 page or cut off
mid-fetch (from a stand-in site), and progress reaching 100. Last run (2026-12-13): rg 14.1.1, 87
pass; rg 13.0.0, 74 pass and 13 skipped; no rg, 6 pass. `netgrep.test.ts` checks netgrep itself
against the served site.
