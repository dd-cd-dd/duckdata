import { z } from "zod";
import { defineTool } from "../../tool";

// Two fields: the operands, as ls takes them once the shell has expanded its globs, and -l, the
// only way to see a file's title and page. -R is a glob (docs/**/*.md lists every file), and ls's
// sorting and filtering flags have nothing to act on in 88 files. Strict, so a flag this tool does
// not take is refused by name rather than dropped without a word.
export default defineTool({
  name: "ls_docs",
  title: "List the docs",
  description:
    "List the docs' markdown files (docs.mallard.fish) as `ls -p` does, given paths or globs under docs/; directories end in /.\n\n" +
    "Read a file with grep_docs, pattern ^ and its path.",
  input: z.strictObject({
    paths: z
      .array(z.string().trim().min(1))
      .min(1)
      .default(["docs/*"])
      .describe(
        "Paths or globs under docs/, expanded as bash would, or docs.mallard.fish page URLs: docs (or .), docs/dev, docs/*, docs/**/*.md (every file). * and ? match within a name, ** across directories, [a-z] and {a,b} as in bash, and a trailing / only directories. A glob with no / matches at any depth: README.md is every README, qcew every directory of that name",
      ),
    long: z
      .boolean()
      .default(false)
      .describe("-l: add each file's size in bytes, title (its first # heading) and URL"),
  }),
  annotations: { readOnlyHint: true },
});
