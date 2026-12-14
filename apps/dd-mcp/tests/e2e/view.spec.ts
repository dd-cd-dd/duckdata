// The view in Claude's frame: a server call opens it and its answer reaches the model as context;
// while open it offers every tool itself and answers in the call's result; and under a host
// policy that refuses the site, it says what was refused.

import { expect, test } from "./claude";

test("a server call opens the view, which answers as model context and offers every tool", async ({
  claude,
}) => {
  const view = await claude.open("show_tables", { schemas: ["data"] });
  expect(view.result.isError).toBe(false);
  await expect.poll(() => view.contexts.length).toBe(1);
  expect(view.contexts[0]).toMatch(/^Answer to show_tables \(call [^)]+\):\n/);
  await expect(view.frame.getByRole("heading", { name: "Show the lake's tables" })).toBeVisible();

  const { tools } = await view.bridge.listTools({});
  expect(tools.map((tool) => tool.name)).toEqual([
    "build_chart",
    "grep_docs",
    "ls_docs",
    "run_sql",
    "show_columns",
    "show_tables",
  ]);
  const answered = await view.callAppTool("run_sql", { sql: "select 42" });
  // What run_sql answers is its own stream's; that an app tool's answer is a normal result is not.
  expect(answered.isError).toBe(false);
  await expect(view.frame.getByRole("heading", { name: "Run SQL on the lake" })).toBeVisible();

  // A failure is a normal result that says what to change: an error result may lose its message.
  const wrong = await view.callAppTool("show_columns", { tables: "not a list" });
  expect(wrong.isError).toBe(false);
  expect(wrong.text).toContain("arguments it does not take");
  expect(view.errors).toEqual([]);
});

test("arguments the server refuses are shown, and not run", async ({ claude }) => {
  const view = await claude.open("run_sql", { sql: 42 });
  expect(view.result.isError).toBe(true);
  await expect(view.frame.getByRole("alert")).toContainText("does not take these arguments");
  expect(view.contexts).toEqual([]);
});

test("a host policy without the site's origin is named in the view", async ({ claude }) => {
  const view = await claude.open("ls_docs", {}, { csp: "undeclared" });
  await expect(view.frame.locator("#refused")).toContainText(
    "This host's sandbox refused http://localhost:",
  );
});
