// The view's list of calls, without a browser: every call stays, oldest first, and updating one
// leaves every other call the very same object. Shell.svelte draws the list keyed by id and mounts
// each answer's View by attachment on `outcome.show`, so an unchanged call is neither redrawn nor
// remounted when a later one finishes (a chart stays as it was drawn).

import { expect, test } from "vite-plus/test";
import { begin, panel } from "./panel.svelte";

test("each call stays in order, and finishing one leaves the others as they were", () => {
  const show = (): (() => void) => () => undefined;
  const first = begin("build_chart", "Build a chart", { sql: "select 1" });
  first({ kind: "done", outcome: { kind: "answered", text: "drawn", show } });
  const [drawn] = panel.calls;
  const second = begin("run_sql", "Run SQL on the lake", { sql: "select 2" });
  second({ kind: "running", percent: 50 });
  second({ kind: "done", outcome: { kind: "failed", text: "Parser Error" } });
  expect(panel.calls.map(({ name, state }) => [name, state.kind])).toEqual([
    ["build_chart", "done"],
    ["run_sql", "done"],
  ]);
  expect(panel.calls[0]).toBe(drawn);
  const state = panel.calls[0]?.state;
  expect(state?.kind === "done" && state.outcome.kind === "answered" && state.outcome.show).toBe(
    show,
  );
});
