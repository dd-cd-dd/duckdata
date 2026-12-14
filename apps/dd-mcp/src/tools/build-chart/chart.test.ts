// build_chart's parts that need no browser: the compile and what it refuses, where an error is
// placed in Chart.svelte, the conversion of the rows, the module list, and colours in sRGB.
// Drawing, linking and the SVG need a browser and are checked by chart.e2e.ts.

import { describe, expect, test } from "vite-plus/test";
import { nodeBoot, nodeLake } from "../../test/fixtures";
import { ANSWER_CHARS, textParts } from "../../answer";
import { answer, chartRows, chartValue, compileChart, type Drawn, excerpt, located } from "./chart";
import { IMPORTABLE, MODULES } from "./modules";
import { srgb } from "./svg";
import definition from "./tool";

const LINE = `<script lang="ts">
  import { LineChart } from "layerchart";
  import { format } from "d3";
  let { data }: { data: { x: number; y: number }[] } = $props();
  const label = $derived(format(",")(data.length));
</script>

<div class="h-[300px]">
  <LineChart {data} x="x" y="y" />
</div>
<p>{label}</p>
`;

describe("compileChart", () => {
  test("compiles a LayerChart component to a module importing only what the view has", () => {
    const { code, imports, warnings } = compileChart(LINE);
    expect(warnings).toEqual([]);
    expect(new Set(imports.map((found) => found.specifier))).toEqual(
      new Set([
        "svelte/internal/init-operations",
        "svelte/internal/disclose-version",
        "svelte/internal/client",
        "layerchart",
        "d3",
      ]),
    );
    for (const { start, end, specifier, quoted } of imports) {
      expect(code.slice(start, end)).toBe(quoted ? JSON.stringify(specifier) : specifier);
    }
  });

  test("a syntax error names its line and column, and shows the lines up to it", () => {
    expect(() => compileChart(`<script>\n  let { data } = $props();\n</script>\n<p>{data[0].x</p>`))
      .toThrow(`Chart.svelte:4:16: Unterminated regular expression (js_parse_error)
2:   let { data } = $props();
3: </script>
4: <p>{data[0].x</p>
                  ^`);
  });

  test("Svelte 4 syntax and template await are refused, as each would switch the shared runtime", () => {
    expect(() => compileChart(`<script>export let data;</script>{data}`)).toThrow(
      /^Chart\.svelte:1:9: Cannot use `export let` in runes mode/,
    );
    expect(() => compileChart(`<p>{await Promise.resolve(1)}</p>`)).toThrow(/experimental_async/);
  });

  test("<svelte:options runes={false}> is refused as legacy mode, at its line", () => {
    expect(() =>
      compileChart(`<script>\n  let n = 1;\n</script>\n  <svelte:options runes={false} />\n{n}`),
    )
      .toThrow(`Chart.svelte:4:3: the component compiles in legacy (Svelte 4) mode, which the view cannot run: a chart is in runes mode, so drop runes={false} from <svelte:options>.
2:   let n = 1;
3: </script>
4:   <svelte:options runes={false} />
     ^`);
  });

  test("an import the view does not have is refused with its line and the list", () => {
    const refusal = (() => {
      try {
        compileChart(
          `<script>\n  import x from "canvas-confetti";\n  import y from "./y.js";\n</script>\n{x}{y}`,
        );
      } catch (error) {
        return error instanceof Error ? error.message : "";
      }
      return "";
    })();
    expect(refusal).toContain(
      `Chart.svelte:2: imports "canvas-confetti", which the view does not have`,
    );
    expect(refusal).toContain(`Chart.svelte:3: imports "./y.js", which the view does not have`);
    expect(refusal).toContain(`A chart can import: ${IMPORTABLE.join(", ")}.`);
  });

  test("warnings come with their line, accessibility advice left out", () => {
    const { warnings } = compileChart(
      `<script>\n  let { data } = $props();\n  let n = $state(data.length);\n</script>\n<img src="x.png">{n}`,
    );
    expect(warnings).toEqual([
      expect.stringMatching(/^Chart\.svelte:3:\d+: .*\(state_referenced_locally\)$/),
    ]);
  });
});

describe("located", () => {
  const source = `<script>\n  let { data } = $props();\n  const y = data[0].nope.deeper;\n</script>\n<p>{y}</p>`;
  const compiled = compileChart(source);
  const url = "blob:http://conversation.localhost/0e2c";

  test("a runtime error's first frame in the chart is mapped back to the line the agent wrote", () => {
    // Where the compiled module reads `.deeper`, as a browser's stack would give it (1-based).
    const lines = compiled.code.split("\n");
    const line = lines.findIndex((text) => text.includes(".deeper"));
    const column = (lines[line] ?? "").indexOf("deeper") + 1;
    const error = new TypeError("Cannot read properties of undefined (reading 'deeper')");
    error.stack = `TypeError: ${error.message}\n    at Chart (${url}:${String(line + 1)}:${String(column)})\n    at blob:http://x/svelte:1:1`;
    expect(located(error, compiled, source, url, new Map())).toBe(
      `Chart.svelte:3:26: TypeError: Cannot read properties of undefined (reading 'deeper')
1: <script>
2:   let { data } = $props();
3:   const y = data[0].nope.deeper;
                            ^`,
    );
  });

  test("a link error names the module by its specifier and is placed at the name it asks for", () => {
    const linking = `<script>\n  import { LineChart } from "layerchart";\n  import { scaleLinear } from "d3-scale";\n  import {\n    Axis,\n    Nope,\n  } from "layerchart";\n</script>\n<Nope />`;
    const shim = "blob:http://conversation.localhost/1f3d";
    const error = new SyntaxError(
      `The requested module '${shim}' does not provide an export named 'Nope'`,
    );
    expect(located(error, compileChart(linking), linking, url, new Map([[shim, "layerchart"]])))
      .toBe(`Chart.svelte:6:5: SyntaxError: The requested module 'layerchart' does not provide an export named 'Nope'
4:   import {
5:     Axis,
6:     Nope,
       ^`);
    // A default import names `default`, which no statement spells: its module's statement.
    const fallback = `<script>\n  import { max } from "d3-array";\n  import Scale from "d3-scale";\n</script>\n{Scale}{max}`;
    expect(
      located(
        new SyntaxError(
          `The requested module '${shim}' does not provide an export named 'default'`,
        ),
        compileChart(fallback),
        fallback,
        url,
        new Map([[shim, "d3-scale"]]),
      ),
    ).toMatch(/^Chart\.svelte:3:3: SyntaxError: The requested module 'd3-scale'/);
  });

  test("an error with no place in the chart says so", () => {
    expect(located("boom", compiled, source, url, new Map())).toMatch(
      /^Chart\.svelte: thrown: boom\n\(no line of Chart\.svelte is on its stack/,
    );
  });
});

test("excerpt numbers lines from 1 and points at the column", () => {
  expect(excerpt("a\nbb\nccc\ndddd", 1, 0)).toBe("1: a\n   ^");
  expect(excerpt("a\nbb\nccc\ndddd", 4, 2)).toBe("2: bb\n3: ccc\n4: dddd\n     ^");
});

test("chartValue gives scales numbers and Dates, and leaves the rest as the data layer gives it", () => {
  expect(chartValue("BIGINT", 9007199254740993n)).toBe(9007199254740992);
  expect(chartValue("DECIMAL(18,2)", "-123.45")).toBe(-123.45);
  expect(chartValue("DATE", "2024-02-29")).toEqual(new Date(Date.UTC(2024, 1, 29)));
  expect(chartValue("TIMESTAMP WITH TIME ZONE", "2024-01-02T03:04:05.123456Z")).toEqual(
    new Date(Date.UTC(2024, 0, 2, 3, 4, 5, 123)),
  );
  expect(chartValue("TIMESTAMP_NS", "infinity")).toEqual(new Date(Number.NaN));
  expect(chartValue("VARCHAR", "2024-02-29")).toBe("2024-02-29");
  expect(chartValue("TIME", "12:34:56")).toBe("12:34:56");
  expect(chartValue("INTEGER", 7)).toBe(7);
  expect(chartValue("BIGINT[]", [1n, 2n])).toEqual([1n, 2n]);
  expect(chartValue("DATE", null)).toBe(null);
});

test("chartRows reads every row, past one page, keyed by name and converted", async () => {
  const lake = nodeLake(nodeBoot({ lake: false }));
  const { data, columns } = await chartRows(
    lake,
    "select range as n, date '2024-01-01' + range::int as day, (range / 4)::decimal(10,2) as q from range(25003)",
    {},
  );
  expect(columns.map((column) => column.type)).toEqual(["BIGINT", "DATE", "DECIMAL(10,2)"]);
  expect(data).toHaveLength(25_003);
  expect(data[25_002]).toEqual({
    n: 25_002,
    day: new Date(Date.UTC(2024, 0, 1) + 25_002 * 86_400_000),
    q: 6250.5,
  });
  await expect(chartRows(lake, "select 1 a, 2 a", {})).rejects.toThrow(
    "a chart's rows are keyed by column name, and a repeat: alias the columns apart",
  );
});

test("every importable module is named in the tool's description, and d3 is its parts together", async () => {
  for (const specifier of IMPORTABLE) {
    if (specifier.startsWith("svelte/internal/")) continue;
    const [name = "", sub] = specifier.split("/");
    expect(definition.description, specifier).toMatch(
      sub === undefined ? new RegExp(`\\b${name}\\b`) : new RegExp(`${name}/\\{[^}]*\\b${sub}\\b`),
    );
  }
  const d3 = await MODULES.d3();
  for (const name of ["scaleLinear", "format", "extent", "timeFormat", "line", "interpolate"]) {
    expect(typeof d3[name], name).toBe("function");
  }
});

test("srgb writes OKLab and OKLCH colours as sRGB and leaves others alone", () => {
  expect(srgb("oklab(1 0 0)")).toBe("rgb(255, 255, 255)");
  expect(srgb("oklab(0 0 0)")).toBe("rgb(0, 0, 0)");
  // dd-chart's ink.primary, #191919, at 10%: what `stroke-surface-content/10` computes to.
  expect(srgb("oklab(0.213421 0.00000970811 0.00000427663 / 0.1)")).toBe("rgba(25, 25, 25, 0.1)");
  // Tailwind's blue-500.
  expect(srgb("oklch(0.623 0.214 259.815)")).toBe("rgb(43, 127, 255)");
  expect(srgb("oklch(62.3% 0.214 259.815 / 50%)")).toBe("rgba(43, 127, 255, 0.5)");
  expect(srgb("rgb(1, 2, 3)")).toBe("rgb(1, 2, 3)");
  expect(srgb("none")).toBe("none");
});

describe("answer", () => {
  const props = {
    data: Array.from({ length: 20_000 }, (_, i) => ({ x: i, label: `row number ${String(i)}` })),
    columns: [
      { name: "x", type: "BIGINT" },
      { name: "label", type: "VARCHAR" },
    ],
  };
  const drawn: Drawn = {
    laidOut: true,
    width: 688,
    height: 300,
    layers: ["svg 688×300"],
    marks: ["3 path", "27 text"],
    sized: true,
    html: [],
    labels: ["0", "5,000", "10,000"],
  };

  test("says what was drawn, with its columns as they reached the chart", () => {
    expect(answer(props, [], drawn, { kind: "view" }))
      .toBe(`Drew a 688×300 chart of 20,000 rows in the view.
Columns: x (BIGINT, reached the chart as number), label (VARCHAR, reached the chart as string).
Layers: svg 688×300.
Marks: 3 path, 27 text.
Text: "0", "5,000", "10,000".`);
  });

  test("HTML text too long for an answer is counted instead, and every answer fits", () => {
    const html = props.data.map((row) => row.label);
    const labels = Array.from({ length: 5_000 }, (_, i) => `label ${String(i)}`);
    const view = answer(props, [], { ...drawn, html, labels }, { kind: "view" }) ?? "";
    expect(view.length).toBeLessThanOrEqual(ANSWER_CHARS);
    expect(view).toContain(
      "\nHTML text, outside any svg: 20,000, left out to fit in one answer (100,000 characters).",
    );
    // The labels come after, and fit on their own.
    expect(view).toContain(`"label 4999".`);
    const svg = `<svg>${"x".repeat(80_000)}</svg>`;
    const inline = answer(props, [], { ...drawn, html, labels }, { kind: "inline", svg }) ?? "";
    expect(inline.length).toBeLessThanOrEqual(ANSWER_CHARS);
    expect(inline).toContain("HTML text, outside any svg and so not in the SVG: 20,000, left out");
    expect(inline).not.toContain("Text:");
    expect(inline.endsWith(svg)).toBe(true);
  });

  test("an SVG that cannot fit is not answered inline, and its saved file is named, with the calls that read it", () => {
    const svg = `<svg>${"x".repeat(ANSWER_CHARS)}</svg>`;
    expect(answer(props, [], drawn, { kind: "inline", svg })).toBeUndefined();
    const parts = textParts(svg);
    expect(parts.map(({ length }) => length).reduce((sum, length) => sum + length, 0)).toBe(
      svg.length,
    );
    expect(
      answer(props, [], drawn, {
        kind: "saved",
        name: "chart-1.svg",
        bytes: 2048,
        chars: svg.length,
        parts,
      }),
    ).toContain(
      "\nThe SVG is 100,011 characters, longer than one answer (100,000 characters), so it is saved as chart-1.svg (2,048 bytes), which the view offers as a download where the host does. run_sql reads it in 2 parts:\n" +
        `Next: run_sql {"sql":"select substr(content, 1, 89998) part from read_text('chart-1.svg')"}\n` +
        `Next: run_sql {"sql":"select substr(content, 89999, 10013) part from read_text('chart-1.svg')"}`,
    );
  });

  test("a view the host does not lay out is said to be hidden, not given a height to fix", () => {
    const hidden: Drawn = {
      ...drawn,
      laidOut: false,
      width: 0,
      height: 0,
      sized: false,
      layers: [],
      labels: [],
    };
    const view = answer(props, [], hidden, { kind: "view" }) ?? "";
    expect(view).toMatch(
      /^Drew a chart of 20,000 rows in the view, which the host is not laying out \(it is hidden\)/,
    );
    expect(view).not.toContain("give the parent a height");
    expect(answer(props, [], hidden, { kind: "missing" })).toMatch(
      /^There is no SVG to return: the host is not laying out the view \(it is hidden\)/,
    );
    expect(answer(props, [], { ...drawn, sized: false }, { kind: "view" })).toContain(
      "give the parent a height",
    );
  });
});
