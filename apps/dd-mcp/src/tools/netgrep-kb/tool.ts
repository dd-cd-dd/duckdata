import { z } from "zod";
import { defineTool } from "../../tool";

// Each field is one of rg's own flags, named after its long form, so an agent's rg habits carry
// over; flags that cannot combine (-l, --files-without-match, -c, -o) are one `output` rather than
// four booleans that could disagree. Strict, so a flag this tool does not take (say `-U`) is
// refused by name rather than dropped without a word. README.md says which flags were left out,
// and why.
export default defineTool({
  name: "grep_docs",
  title: "Search the docs",
  description:
    "Search the docs' markdown files (docs.mallard.fish) with a ripgrep pattern, printed as `rg -n -H --sort path` prints: path:N:text.\n\n" +
    "Rust regex syntax, as in rg 14; there is no look-around, backreference or multiline mode (-U), so a match is within one line.",
  input: z.strictObject({
    pattern: z
      .string()
      .min(1)
      .describe(
        "A Rust regex, or literal text with fixed_strings. ^ matches every line, so it prints whole files",
      ),
    paths: z
      .array(z.string().trim().min(1))
      .min(1)
      .default(["docs"])
      .describe(
        "Paths or globs under docs/, or page URLs, as ls_docs takes them; a directory is searched with everything under it (docs/dev), and a file named twice once",
      ),
    case: z
      .enum(["smart", "sensitive", "insensitive"])
      .default("smart")
      .describe(
        "smart (-S): case-insensitive unless the pattern has an uppercase letter; sensitive (-s); insensitive (-i)",
      ),
    fixed_strings: z.boolean().default(false).describe("-F: the pattern is literal text"),
    word_regexp: z.boolean().default(false).describe("-w: match only whole words"),
    max_count: z.int().min(1).optional().describe("-m: at most this many matching lines per file"),
    context: z.int().min(0).default(0).describe("-C: lines before and after each match"),
    before_context: z
      .int()
      .min(0)
      .optional()
      .describe("-B: lines before each match; overrides context"),
    after_context: z
      .int()
      .min(0)
      .optional()
      .describe("-A: lines after each match; overrides context"),
    output: z
      .enum(["lines", "only_matching", "files_with_matches", "files_without_match", "count"])
      .default("lines")
      .describe(
        "lines: path:N:text (rg -n); only_matching (-o); files_with_matches (-l); files_without_match; count (-c): path:N for each matching file",
      ),
    offset: z
      .int()
      .min(0)
      .default(0)
      .describe("The output line to start at; a long answer starts with the next page's call"),
  }),
  annotations: { readOnlyHint: true },
});
