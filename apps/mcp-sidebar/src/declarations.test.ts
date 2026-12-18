// API_DECLARATIONS as code will meet it: it type-checks with the repo's TypeScript, alone and
// under code that calls each tool and reads its answer as the zod schemas type it, and a misuse
// of it is refused.

import ts from "typescript";
import { expect, test } from "vite-plus/test";
import { API_DECLARATIONS, API_NAMES, DEFINITIONS } from "./definitions";

/** TypeScript's complaints about `code` after the declarations, as one script, strictly checked. */
function diagnostics(code: string): string[] {
  const file = "/virtual/tools.ts";
  const source = `${API_DECLARATIONS}\n${code}`;
  const options: ts.CompilerOptions = {
    strict: true,
    noEmit: true,
    noUncheckedIndexedAccess: true,
    exactOptionalPropertyTypes: true,
    target: ts.ScriptTarget.ES2023,
    lib: ["lib.es2023.d.ts"],
    types: [],
  };
  const base = ts.createCompilerHost(options);
  const host: ts.CompilerHost = {
    ...base,
    getSourceFile: (name, language, ...rest) =>
      name === file
        ? ts.createSourceFile(name, source, language)
        : base.getSourceFile(name, language, ...rest),
    fileExists: (name) => name === file || base.fileExists(name),
    readFile: (name) => (name === file ? source : base.readFile(name)),
  };
  const program = ts.createProgram([file], options, host);
  return ts
    .getPreEmitDiagnostics(program)
    .map((diagnostic) => ts.flattenDiagnosticMessageText(diagnostic.messageText, "\n"));
}

test("the declarations name every tool code can call, and type-check", () => {
  for (const name of API_NAMES)
    expect(API_DECLARATIONS).toMatch(new RegExp(`^  ${name}\\(args`, "m"));
  // execute is not one of them, and its description holds them whole.
  expect(API_DECLARATIONS).not.toMatch(/^ {2}execute\(/m);
  expect(DEFINITIONS.execute.description).toContain(API_DECLARATIONS);
  expect(API_DECLARATIONS).toMatch(/^declare const tools: \{$/m);
  expect(diagnostics("")).toEqual([]);
});

test("code that calls each tool type-checks against them", () => {
  const use = `
async function use(): Promise<string[]> {
  const { trees: [lake] = [] } = await tools.show_tables();
  const schemas: string[] = lake === undefined ? [] : lake.schemas.map(({ path, table_count }) => \`\${path} \${String(table_count)}\`);
  const { tables } = await tools.show_columns({ tables: ["data.bls.ces"], columns: ["*_fips"] });
  const notNull: boolean[] = tables.flatMap(({ columns }) => columns.map(({ not_null }) => not_null));
  const { columns, rows, cut, complete } = await tools.run_sql({ sql: "select 1 as one" });
  const first: Cell | undefined = rows[0]?.[0];
  const chart = await tools.build_chart({ code: "return document.createElement('div');" });
  const { blocks } = await tools.ls_docs({ paths: ["docs/dev"] });
  const files = blocks.flatMap(({ entries }) => entries.flatMap((entry) => entry.kind === "file" ? [entry.url] : []));
  const { lines, end, total } = await tools.grep_docs({ pattern: "DuckLake", case: "sensitive", context: 1 });
  const hits = lines.flatMap((line) => line.kind === "match" ? line.hits.map(([start, stop]) => stop - start) : []);
  return [...schemas, String(notNull.length), String(columns.length), String(cut.length), String(complete), JSON.stringify(first), String(chart.logs.length + chart.dropped), ...files, String(end < total), String(hits.length)];
}
void use;
`;
  expect(diagnostics(use)).toEqual([]);
});

test("a misuse is refused", () => {
  const errors = diagnostics(`
void tools.run_sql({});
void tools.grep_docs({ pattern: "x", case: "loud" });
void tools.show_tables().then(({ trees }) => trees[0]?.rows);
`);
  expect(errors).toHaveLength(3);
});
