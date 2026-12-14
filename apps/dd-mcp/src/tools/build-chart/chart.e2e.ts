// build_chart in the view framed as Claude frames it (tests/e2e/claude.ts): a chart of the lake
// drawn live from a server call, the same chart returned as SVG through an app tool, an SVG too
// long for an answer saved and read back by SQL, the light SVG of a dark view, and the errors the
// agent fixes its component from. The SQL reads the published lake through the site's relay.

import { expect, test } from "../../../tests/e2e/claude";

const LAKE_SQL = `select make_date(year, 1, 1) as year, employment
from lake.data.bls.ces.annual
where industry_code = '00000000'
order by year`;

const LINE = `<script lang="ts">
  import { LineChart } from "layerchart";
  import { format } from "d3";
  let { data }: { data: { year: Date; employment: number }[] } = $props();
</script>

<div class="h-[300px] p-4 border rounded-sm">
  <LineChart {data} x="year" y="employment" props={{ yAxis: { format: (v: number) => format(".2s")(v) } }} />
</div>`;

test("a server call draws a chart of the lake in the view and answers what it drew", async ({
  claude,
}) => {
  const view = await claude.open("build_chart", { sql: LAKE_SQL, chart: LINE });
  expect(view.result.isError).toBe(false);
  await expect.poll(() => view.contexts.length, { timeout: 60_000 }).toBe(1);
  const [context = ""] = view.contexts;
  expect(context).toMatch(
    /^Answer to build_chart \(call [^)]+\):\nDrew a (\d+)×300 chart of \d+ rows in the view\.\n/s,
  );
  // Total nonfarm, annual, 1939 on: 87 years as of 2026-12-13.
  expect(Number(/chart of (\d+) rows/.exec(context)?.[1])).toBeGreaterThanOrEqual(87);
  expect(context).toContain(
    "Columns: year (DATE, reached the chart as Date), employment (BIGINT, reached the chart as number).",
  );
  // h-[300px] p-4 border is 300 px in all, as in dd-chart (border-box), and the svg inside it
  // 300 less the padding and border.
  expect(context).toMatch(/\nLayers: svg \d+×266\.\n/);
  expect(context).toMatch(/\nText: .*"150M".*"1940".*"2020"/);
  // Drawn where the agent's answer says, in the view.
  const line = view.frame.locator("figure svg path[d*='L']").first();
  await expect(line).toBeVisible();
  expect((await line.boundingBox())?.width).toBeGreaterThan(500);
  expect(view.errors).toEqual([]);
});

test("svg output returns the drawing with its styles inlined, in sRGB", async ({
  claude,
  page,
}) => {
  const view = await claude.open("ls_docs", {});
  const { text, isError } = await view.callAppTool("build_chart", {
    sql: "select range::int as d, (range * range) % 17 as v from range(20)",
    chart: `<script>
  import { LineChart } from "layerchart";
  let { data } = $props();
</script>
<div style="height: 240px"><LineChart {data} x="d" y="v" /></div>`,
    output: "svg",
  });
  expect(isError).toBe(false);
  expect(text).toMatch(/^Drew a \d+×240 chart of 20 rows in the view\.\n/);
  const svg =
    /\nThe SVG \([\d,]+ characters; styles inlined, light colours\):\n(<svg [^]*<\/svg>)$/.exec(
      text,
    )?.[1];
  expect(svg).toBeDefined();
  expect(svg).not.toMatch(/class=|var\(|oklab|oklch|<!--/);
  // The SVG alone, on a page with none of the view's CSS: the line keeps LayerChart's primary,
  // dd-chart's first colour, and the axis labels their ink.
  await page.setContent(svg ?? "");
  const drawn = await page.evaluate(() => {
    const path = [...document.querySelectorAll("path")].find((p) =>
      getComputedStyle(p).stroke.startsWith("rgb(99, 110, 250)"),
    );
    const label = document.querySelector("text");
    return {
      line: path?.getBoundingClientRect().width ?? 0,
      ink: label === null ? "" : getComputedStyle(label).fill,
      labels: document.querySelectorAll("text").length,
    };
  });
  expect(drawn.line).toBeGreaterThan(500);
  expect(drawn.labels).toBeGreaterThan(10);
  expect(drawn.ink).toBe("rgb(25, 25, 25)");
});

test("the view offers the drawn chart as an SVG download where the host offers downloads", async ({
  claude,
}) => {
  const view = await claude.open("build_chart", {
    sql: "select range as x, range * 2 as y from range(10)",
    chart: `<script>
  import { AreaChart } from "layerchart";
  let { data } = $props();
</script>
<div style="height: 200px"><AreaChart {data} x="x" y="y" /></div>`,
  });
  await view.frame.getByRole("button", { name: "Download SVG" }).click();
  await expect.poll(() => view.downloads.length).toBe(1);
  const [download] = view.downloads;
  expect(download?.uri).toBe("file:///chart.svg");
  expect(download?.text).toMatch(
    /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" width="\d+" height="200"/,
  );
});

test("a dark view draws light ink, and its SVG is still dark ink on light", async ({
  claude,
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select range as x, range as y from range(5)",
    chart: `<script>
  import { BarChart } from "layerchart";
  let { data } = $props();
</script>
<div class="h-48"><BarChart {data} x="x" y="y" /></div>`,
    output: "svg",
  });
  const live = await view.frame
    .locator("figure text")
    .first()
    .evaluate((label) => getComputedStyle(label).fill);
  expect(live).toBe("rgb(231, 231, 231)");
  expect(text).toContain("fill: rgb(25, 25, 25)");
  expect(text).not.toContain("fill: rgb(231, 231, 231)");
});

test("an SVG longer than an answer is saved, and SQL reads it back by name", async ({ claude }) => {
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select range as x, hash(range) % 1000 as y from range(4000)",
    chart: `<script>
  import { ScatterChart } from "layerchart";
  let { data } = $props();
</script>
<div style="height: 400px"><ScatterChart {data} x="x" y="y" /></div>`,
    output: "svg",
  });
  const saved =
    /The SVG is ([\d,]+) characters, longer than one answer \(100,000 characters\), so it is saved as (chart-[0-9a-f]{8}\.svg) \(([\d,]+) bytes\)/.exec(
      text,
    );
  expect(saved, text.slice(0, 2000)).not.toBeNull();
  expect(text).toContain("4000 circle");
  const [, , name = "", bytes = ""] = saved ?? [];
  const read = await view.callAppTool("build_chart", {
    sql: `select size, content[1:5] as head from read_text('${name}')`,
    chart: `<script>\n  let { data } = $props();\n</script>\n<p>{data[0].size} {data[0].head}</p>`,
  });
  expect(read.text).toContain(`HTML text, outside any svg: "${bytes.replaceAll(",", "")} <svg".`);
});

test("compile and runtime errors answer with the line of Chart.svelte to fix", async ({
  claude,
}) => {
  const view = await claude.open("build_chart", {
    sql: "select 1 as x",
    chart: `<script>\n  let { data } = $props();\n</script>\n<p>{data[0].x</p>`,
  });
  await expect.poll(() => view.contexts.length).toBe(1);
  expect(view.contexts[0]).toContain(`failed:
build_chart failed:
Chart.svelte:4:16: Unterminated regular expression (js_parse_error)`);
  await expect(view.frame.getByRole("alert")).toContainText("Chart.svelte:4:16");

  const thrown = await view.callAppTool("build_chart", {
    sql: "select 1 as x",
    chart: `<script>\n  import { scaleLinear } from "d3-scale";\n  let { data } = $props();\n  const y = scaleLinear().domain(data[0].nope.range);\n</script>\n<p>{y(1)}</p>`,
  });
  expect(thrown.isError).toBe(false);
  expect(thrown.text).toBe(`build_chart failed:
Chart.svelte:4:47: TypeError: Cannot read properties of undefined (reading 'range')
2:   import { scaleLinear } from "d3-scale";
3:   let { data } = $props();
4:   const y = scaleLinear().domain(data[0].nope.range);
                                                 ^`);

  const unlinked = await view.callAppTool("build_chart", {
    sql: "select 1 as x",
    chart: `<script>\n  import { Nope } from "layerchart";\n</script>\n<Nope />`,
  });
  expect(unlinked.text).toContain(
    "Chart.svelte:2:12: SyntaxError: The requested module 'layerchart' does not provide an export named 'Nope'",
  );

  const sql = await view.callAppTool("build_chart", {
    sql: "select nope from nowhere",
    chart: "<p>never drawn</p>",
  });
  expect(sql.text).toMatch(/^build_chart failed:\nsql: Catalog Error: Table with name nowhere/);
  expect(view.errors).toEqual([]);
});

test("a chart imports the rest of the app: more rows, the palette, d3 together", async ({
  claude,
}) => {
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select 1 as x",
    chart: `<script>
  import { format } from "d3";
  import { palette, rows } from "duckdata";
  const more = rows("select 42::hugeint as answer");
</script>
{#await more then got}<p>{got[0].answer} {format(",")(1234)} {palette.categorical[0]}</p>{/await}`,
  });
  expect(text).toContain(`HTML text, outside any svg: "42 1,234 #636efa".`);
  expect(text).toContain("Nothing was drawn at a size.");
});

test("a dynamic import() in chart code loads its module when it runs", async ({ claude }) => {
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select 1 as x",
    chart: `<script>
  let shown = $state("waiting");
  const later = () => import("d3-geo").then((geo) => { shown = typeof geo.geoPath; });
</script>
<button onclick={later}>load</button><p id="out">{shown}</p>`,
  });
  expect(text).toContain(`HTML text, outside any svg: "load", "waiting".`);
  // Long after the answer, from a click: the module's link is still there.
  await view.frame.getByRole("button", { name: "load", exact: true }).click();
  await expect(view.frame.locator("#out")).toHaveText("function");
});

test("an answer stays within what an answer carries, however much text a chart draws", async ({
  claude,
}) => {
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select range as x, 'row number ' || range as label from range(20000)",
    chart: `<script>
  let { data } = $props();
</script>
<table>{#each data as d}<tr><td>{d.label}</td></tr>{/each}</table>`,
  });
  expect(text.length).toBeLessThanOrEqual(100_000);
  expect(text).toContain(
    "HTML text, outside any svg: 20,000, left out to fit in one answer (100,000 characters).",
  );
});

test("a chart's own read stops with the call, and the next call does not wait behind it", async ({
  claude,
}) => {
  const view = await claude.open("ls_docs", {});
  // DuckDB started, so the cancel below lands while the chart's own read runs.
  await view.callAppTool("build_chart", { sql: "select 1 as x", chart: "<p>warm</p>" });
  const cancel = new AbortController();
  const slow = view.bridge.callTool(
    {
      name: "build_chart",
      arguments: {
        sql: "select 1 as x",
        chart: `<script>
  import { rows } from "duckdata";
  const slow = rows("select count(*) as c from range(200000000000) t(a) where a % 7 = 3");
</script>{#await slow}<p id="reading">reading</p>{:then r}<p>{r[0].c}</p>{/await}`,
      },
    },
    { signal: cancel.signal },
  );
  // The chart is drawn off screen while its read runs; cancel the call as the host does.
  await expect(view.frame.locator("#reading")).toBeAttached();
  await new Promise((resolve) => setTimeout(resolve, 1_000));
  cancel.abort();
  await expect(slow).rejects.toThrow();
  const started = Date.now();
  const next = await view.callAppTool("build_chart", { sql: "select 1 as x", chart: "<p>hi</p>" });
  expect(next.text).toMatch(/^Drew a \d+×\d+ chart of 1 rows in the view\./);
  // DuckDB lets go of a cancelled scan within a few seconds (README.md, "Time"); the scan
  // itself would hold the connection for well over a minute.
  expect(Date.now() - started).toBeLessThan(10_000);
});

test("two charts drawn at once each answer for themselves", async ({ claude }) => {
  const view = await claude.open("ls_docs", {});
  const fine = `<script>
  import { LineChart } from "layerchart";
  let { data } = $props();
</script>
<div class="h-48"><LineChart {data} x="x" y="x" /></div>`;
  const failing = `<script>
  let { data } = $props();
  setTimeout(() => {
    throw new RangeError("from a timer");
  }, 0);
</script>
<p>{data.length}</p>`;
  const [a, b] = await Promise.all([
    view.callAppTool("build_chart", { sql: "select range as x from range(50)", chart: fine }),
    view.callAppTool("build_chart", { sql: "select 1 as x", chart: failing }),
  ]);
  expect(a.text).toMatch(/^Drew a \d+×192 chart of 50 rows in the view\./);
  expect(b.text).toContain("Chart.svelte:4:11: RangeError: from a timer");
});

test("a view the host hides is said to be hidden, and draws when it is shown", async ({
  claude,
  page,
}) => {
  const view = await claude.open("ls_docs", {});
  const chart = `<script>
  import { LineChart } from "layerchart";
  let { data } = $props();
</script>
<div class="h-60"><LineChart {data} x="x" y="y" /></div>`;
  const sql = "select range as x, range * range as y from range(30)";
  await page.locator("#view").evaluate((frame) => {
    frame.style.display = "none";
  });
  const svg = await view.callAppTool("build_chart", { sql, chart, output: "svg" });
  expect(svg.text).toMatch(
    /^build_chart failed:\nThere is no SVG to return: the host is not laying out the view \(it is hidden\)/,
  );
  const drawn = await view.callAppTool("build_chart", { sql, chart });
  expect(drawn.text).toMatch(
    /^Drew a chart of 30 rows in the view, which the host is not laying out \(it is hidden\)/,
  );
  expect(drawn.text).not.toContain("give the parent a height");
  await page.locator("#view").evaluate((frame) => {
    frame.style.display = "";
  });
  // LayerChart measures its box once it has one and redraws at that size, a frame or two later.
  const line = view.frame.locator("figure svg path[d*='L']").first();
  await expect.poll(async () => (await line.boundingBox())?.width ?? 0).toBeGreaterThan(500);
});

test("a click reads more rows after the answer, and the read is stopped when the chart goes", async ({
  claude,
}) => {
  const view = await claude.open("ls_docs", {});
  const { text } = await view.callAppTool("build_chart", {
    sql: "select 1 as x",
    chart: `<script>
  import { lake, rows } from "duckdata";
  let shown = $state("none");
  // Read while the chart is drawn: the answer waits for it.
  const kept = lake.query("select range as n from range(100000)");
  const first = kept.then((result) => result.read(50000, 2));
  async function more() {
    const got = await rows("select max(range) as m from range(100000)");
    shown = String(got[0].m);
  }
</script>
{#await first then page}<p id="first">{page.rows.map(String).join(" ")}</p>{/await}
<button onclick={more}>more</button><p id="out">{shown}</p>`,
  });
  expect(text).toContain(`"50000 50001"`);
  await view.frame.getByRole("button", { name: "more", exact: true }).click();
  await expect(view.frame.locator("#out")).toHaveText("99999");
  // A wide wrapper with padding still fits the view, as in dd-chart (border-box).
  const wide = await view.callAppTool("build_chart", {
    sql: "select range as x from range(5)",
    chart: `<script>
  import { BarChart } from "layerchart";
  let { data } = $props();
</script>
<div class="w-full h-40 p-4 border"><BarChart {data} x="x" y="x" /></div>`,
  });
  const width = Number(/^Drew a (\d+)×160 chart/.exec(wide.text)?.[1]);
  const frameWidth = await view.frame.locator("body").evaluate((body) => body.clientWidth);
  expect(width).toBe(frameWidth - 32);
});
