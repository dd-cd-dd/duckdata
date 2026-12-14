// run_sql's View rendered on the server, as markup: what the user sees of a call.

import { render } from "svelte/server";
import { expect, test } from "vite-plus/test";
import View from "./View.svelte";

test("draws the note, names over types, numbers right, and NULL apart from text", () => {
  const { body } = render(View, {
    props: {
      shown: {
        note: "1 row, 2 columns.",
        columns: [
          { name: "n", type: "DECIMAL(21,1)" },
          { name: "s", type: "VARCHAR" },
        ],
        rows: [
          ["1.5", null],
          ["2.0", "NULL"],
        ],
      },
    },
  });
  expect(body).not.toContain("select 1 n");
  expect(body).toContain("1 row, 2 columns.");
  // Each cell's classes besides Svelte's scoping one, in order.
  const cells = [...body.matchAll(/<(th|td) class="([^"]*)">([^<]*)/g)].map(
    ([, tag = "", classes = "", text = ""]) =>
      `${tag}[${classes
        .split(" ")
        .filter((name) => !name.startsWith("svelte-"))
        .join(" ")}] ${text}`,
  );
  expect(cells).toEqual([
    "th[numeric] n",
    "th[] s",
    "td[numeric] 1.5",
    "td[null] NULL",
    "td[numeric] 2.0",
    "td[] NULL",
  ]);
  expect(body).toContain("<small");
  expect(body).toContain("DECIMAL(21,1)</small>");
});

test("a call with no columns (a time-out note) draws no table", () => {
  const { body } = render(View, {
    props: { shown: { note: "Time ran out.", columns: [], rows: [] } },
  });
  expect(body).toContain("Time ran out.");
  expect(body).not.toContain("<table");
});
