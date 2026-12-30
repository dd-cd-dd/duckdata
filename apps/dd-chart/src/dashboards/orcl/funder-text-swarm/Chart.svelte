<script lang="ts">
  // A beeswarm: one dot for each different text, at its length on a log scale, its area the client
  // rows that carry it, pushed up or down only as far as it must go to touch no other. The swarm,
  // the labels and the keys are laid out here in pixels; LayerChart lays the chart out and shows
  // the tooltip.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatQuarters, plural, textWidth } from "../format";
  import { ROOT } from "../Tip.svelte";
  import {
    ERAS,
    PATTERNS,
    SEPARATORS,
    type ColourBy,
    type Era,
    type FunderText,
    type Funders,
    type Separator,
  } from "./load";

  let { funders, colourBy }: { funders: Funders; colourBy: ColourBy } = $props();

  /**
   * The grey of a text that matches no pattern, and of the mass in the other view: most of the
   * palette's ink in its background. Like `OTHERS` it keeps its value in a white tooltip.
   */
  const GREY = "color-mix(in srgb, var(--palette-ink) 62%, var(--figure-background))";
  // The separators are this chart's own categories and take the palette's first hues; the view by
  // first return is a few against the mass, so the few take a hue of their own and the rest go grey.
  const SEPARATOR_PAINT: Readonly<Record<Separator, string>> = {
    commas: palette.categorical[0],
    list: palette.categorical[1],
    none: GREY,
  };
  const ERA_PAINT: Readonly<Record<Era, string>> = {
    before: palette.categorical[4],
    since: GREY,
  };
  const paint = (t: FunderText): string =>
    colourBy === "separator" ? SEPARATOR_PAINT[t.separator] : ERA_PAINT[t.era];
  const key = $derived(
    colourBy === "separator"
      ? {
          title: "Separator found",
          items: (["commas", "list", "none"] as const).map((s) => ({
            label: SEPARATORS[s].label,
            colour: SEPARATOR_PAINT[s],
            count: funders.bySeparator[s],
          })),
        }
      : {
          title: "Earliest return it stands on is for",
          items: (["before", "since"] as const).map((e) => ({
            label: ERAS[e].label,
            colour: ERA_PAINT[e],
            count: funders.byEra[e],
          })),
        },
  );

  const OPACITY = 0.85;
  /** Clear space between two dots, and round a label. */
  const GAP = 1;
  const LINE = 16;
  /** The radius of a text on one client row, at most and at least: the swarm takes the largest that fits. */
  const K_MAX = 5.5;
  const K_MIN = 1.75;
  /** A quote on the chart is cut at this many characters, or fewer where the plot is narrow. */
  const CUT = 44;
  const CUT_NARROW = 36;
  /** What a tooltip shows of a text before it says how much more there is. */
  const SHOWN = 300;
  const padding = { left: 8, right: 22, top: 6, bottom: 64 };

  let width = $state(0);
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 520 : 440);
  const W = $derived(Math.max(0, width - padding.left - padding.right));
  const H = $derived(height - padding.top - padding.bottom);
  /** Room kept above and below the swarm for the labels. */
  const reserve = $derived(narrow ? { top: 62, bottom: 84 } : { top: 40, bottom: 40 });
  const mid = $derived(reserve.top + (H - reserve.top - reserve.bottom) / 2);
  const [lo, hi] = $derived([funders.shortest.characters, funders.longest.characters]);
  const x = $derived(scaleLog().domain([lo, hi]).range([6, W]));
  const ticks = $derived([
    lo,
    ...[10, 30, 100, 300, 1000, 3000, 10_000].filter(
      (t) => t > lo * 1.8 && t < hi / (narrow ? 2.5 : 1.8),
    ),
    hi,
  ]);
  /**
   * How long such a length is, under the stretch of the scale it is said of: a length, not what a
   * text of that length holds.
   */
  const captions = $derived(
    (
      [
        ["as long as a name", lo, 30],
        ["a line or two", 30, 300],
        ["a paragraph", 300, hi],
      ] as const
    ).map(([label, from, to]) => ({ label, at: x(Math.sqrt(from * to)) })),
  );
  /** The patterns a text matches, in words. */
  const found = (t: FunderText): string =>
    t.found.length === 0 ? "none" : t.found.map((p) => PATTERNS[p].label).join("; ");

  type Box = readonly [number, number, number, number];
  interface Dot {
    readonly text: FunderText;
    readonly cx: number;
    readonly cy: number;
    readonly r: number;
  }
  const apart = (a: Box, b: Box): boolean =>
    a[2] < b[0] || a[0] > b[2] || a[3] < b[1] || a[1] > b[3];
  /** How far a dot's edge is from a box: negative where they overlap. */
  const off = ([x0, y0, x1, y1]: Box, d: Dot): number =>
    Math.hypot(Math.max(x0 - d.cx, 0, d.cx - x1), Math.max(y0 - d.cy, 0, d.cy - y1)) - d.r;

  /** The key to the dots' sizes for a radius `k` on one client row: in the corner the longest texts leave free. */
  const sizes = (k: number) => {
    const most = funders.commonest.rows;
    const [R, right, base] = [k * Math.sqrt(most), W + padding.right - 3, H - 5];
    const labels = [`on ${formatCount(most)} client rows`, "on 1"] as const;
    const textX = right - 2 * R - 7;
    const box: Box = [textX - textWidth(labels[0]) - 2, base - 2 * R - 9, right, base + 2];
    return { R, k, cx: right - R, base, labels, textX, box };
  };
  /**
   * The swarm for a radius `k` on one client row, about a middle line at 0. The largest dots are
   * placed first, each as near the line as the ones before it allow, on the side that is nearer.
   */
  const swarm = (k: number): Dot[] => {
    const placed: Dot[] = [];
    for (const [i, text] of funders.texts
      .toSorted((a, b) => b.rows - a.rows || a.id - b.id)
      .entries()) {
      const [cx, r] = [x(text.characters), k * Math.sqrt(text.rows)];
      const near = placed.filter((p) => Math.abs(p.cx - cx) < p.r + r + GAP);
      const cy =
        [
          0,
          ...near.flatMap((p) => {
            const dy = Math.sqrt((p.r + r + GAP) ** 2 - (p.cx - cx) ** 2);
            return [p.cy - dy, p.cy + dy];
          }),
        ]
          .toSorted((a, b) => Math.abs(a) - Math.abs(b) || (i % 2 === 0 ? a - b : b - a))
          .find((y) =>
            near.every((p) => Math.hypot(p.cx - cx, p.cy - y) >= p.r + r + GAP - 1e-6),
          ) ?? 0;
      placed.push({ text, cx, cy, r });
    }
    return placed;
  };
  /** The largest dots that leave the labels their room and the size key its corner. */
  const fitted = $derived.by(() => {
    if (W <= 0) return { dots: [], legend: sizes(K_MIN) };
    const tried = Array.from({ length: (K_MAX - K_MIN) / 0.25 + 1 }, (_, i) => K_MAX - i * 0.25);
    const at = (k: number) => ({
      dots: swarm(k).map((d): Dot => ({ ...d, cy: d.cy + mid })),
      legend: sizes(k),
    });
    for (const k of tried) {
      const fit = at(k);
      if (
        fit.dots.every(
          (d) =>
            d.cy - d.r >= reserve.top &&
            d.cy + d.r <= H - reserve.bottom &&
            off(fit.legend.box, d) >= 6,
        )
      )
        return fit;
    }
    return at(K_MIN);
  });
  const dots = $derived(fitted.dots);
  const legend = $derived(fitted.legend);

  /** A text between quotation marks, cut within `n` characters where a word ends. */
  const quote = (text: string, n: number): string => {
    const flat = text.replaceAll(/\s+/g, " ");
    if (flat.length <= n) return `‘${flat}’`;
    const head = flat.slice(0, n);
    const whole = /\w/.test(flat.charAt(n))
      ? head.slice(0, Math.max(head.lastIndexOf(" "), 8))
      : head;
    return `‘${whole.trimEnd()} …’`;
  };

  /** The median: a rule down the plot, named at its top on the side with the room. */
  const median = $derived.by(() => {
    const at = x(funders.median);
    const label = `Median ${formatCount(Math.round(funders.median))} characters`;
    const w = textWidth(label);
    const right = at + 5 + w <= W + padding.right - 2;
    const box: Box = right ? [at + 3, 0, at + 7 + w, LINE] : [at - 7 - w, 0, at - 3, LINE];
    return { at, label, right, box };
  });

  type Line = readonly [number, number, number, number];
  interface Label {
    readonly dot: Dot;
    readonly quote: string;
    readonly fact: string;
    /** The text's left end and its middle line. */
    readonly x: number;
    readonly y: number;
    /** The line from the dot's edge to the text. */
    readonly line: Line;
  }
  /** How far a point is from a line. */
  const away = (px: number, py: number, [x0, y0, x1, y1]: Line): number => {
    const [dx, dy] = [x1 - x0, y1 - y0];
    const along =
      dx === 0 && dy === 0 ? 0 : ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy);
    const t = Math.max(0, Math.min(1, along));
    return Math.hypot(px - x0 - t * dx, py - y0 - t * dy);
  };
  /** Whether two lines cross. */
  const cross = (a: Line, b: Line): boolean => {
    const side = (l: Line, px: number, py: number): number =>
      Math.sign((l[2] - l[0]) * (py - l[1]) - (l[3] - l[1]) * (px - l[0]));
    return (
      side(a, b[0], b[1]) !== side(a, b[2], b[3]) && side(b, a[0], a[1]) !== side(b, a[2], a[3])
    );
  };
  /** Whether a line enters a box. */
  const enters = (l: Line, [x0, y0, x1, y1]: Box): boolean =>
    (l[0] >= x0 && l[0] <= x1 && l[1] >= y0 && l[1] <= y1) ||
    (l[2] >= x0 && l[2] <= x1 && l[3] >= y0 && l[3] <= y1) ||
    cross(l, [x0, y0, x1, y0]) ||
    cross(l, [x1, y0, x1, y1]) ||
    cross(l, [x0, y1, x1, y1]) ||
    cross(l, [x0, y0, x0, y1]);
  /**
   * A line over a dot costs as much as this many pixels of line, and more the nearer the dot's
   * middle it runs, so a longer way round is taken, and a small dot is run over before a large one.
   */
  const CROSSING = 60;
  // The six texts the chart quotes. Each label goes wherever near its dot it touches no dot, the
  // median's name, the size key or a label placed before it, and a line joins the two: straight up
  // or down where the label can sit over its dot, aslant where it must stand aside. A spot costs
  // the length of its line and much more for each dot the line runs over, and the cheapest is
  // taken. Who is placed first decides who has the room, so every order is tried, and the one that
  // places the most labels, the cheapest, is drawn.
  const labels = $derived.by((): Label[] => {
    if (W <= 0) return [];
    const [left, right] = [-padding.left + 2, W + padding.right - 2];
    // For each text, the spots clear of every dot, cheapest first. Only the other labels can still
    // rule one out. On a narrow plot the shortest and the longest go without their lengths, which
    // the ends of the scale name.
    const spots = funders.notable.flatMap(({ text, fact }) => {
      const dot = dots.find((d) => d.text === text);
      if (dot === undefined) return [];
      const added =
        fact === "rows"
          ? narrow
            ? ` ${formatCount(text.rows)} rows`
            : ` on ${formatCount(text.rows)} client rows`
          : fact === "characters" && !narrow
            ? ` ${plural(text.characters, "character")}`
            : "";
      const cut = narrow ? CUT_NARROW : CUT;
      const quoted =
        Array.from({ length: (cut - 12) / 2 + 1 }, (_, i) => quote(text.text, cut - i * 2)).find(
          (q) => textWidth(q + added) <= right - left,
        ) ?? quote(text.text, 12);
      const w = textWidth(quoted + added);
      const starts = [
        ...new Set(
          [
            dot.cx - w / 2,
            dot.cx - 8,
            dot.cx - w + 8,
            ...Array.from({ length: Math.ceil((w + 160) / 8) }, (_, i) => dot.cx - w - 80 + i * 8),
          ].map((start) => Math.round(Math.max(left, Math.min(start, right - w)))),
        ),
      ];
      return [
        starts
          .flatMap((x0) =>
            Array.from({ length: Math.floor((H - LINE) / 2) }, (_, i) => LINE / 2 + i * 2).flatMap(
              (y) => {
                const box: Box = [x0 - 2, y - LINE / 2, x0 + w + 2, y + LINE / 2];
                if (dots.some((q) => off(box, q) < 3)) return [];
                // The line ends under or over the text where the dot is below or above it, and at
                // the text's nearer end where the two are level.
                const level = dot.cy > box[1] && dot.cy < box[3];
                const [tx, ty] = level
                  ? [dot.cx < x0 ? box[0] - 1 : box[2] + 1, y]
                  : [
                      Math.max(x0 + 4, Math.min(dot.cx, x0 + w - 4)),
                      dot.cy < y ? box[1] + 2 : box[3] - 2,
                    ];
                const reach = Math.hypot(tx - dot.cx, ty - dot.cy);
                const length = reach - dot.r - 2;
                if (length < 8) return [];
                const line: Line = [
                  dot.cx + ((tx - dot.cx) * (dot.r + 2)) / reach,
                  dot.cy + ((ty - dot.cy) * (dot.r + 2)) / reach,
                  tx,
                  ty,
                ];
                // Each dot the line runs over, by how far across it the line is.
                const over = dots
                  .filter((q) => q !== dot)
                  .map((q) => q.r + 1.5 - away(q.cx, q.cy, line))
                  .filter((depth) => depth > 0)
                  .reduce((sum, depth) => sum + CROSSING + 4 * depth, 0);
                const aslant = Math.min(Math.abs(tx - dot.cx), Math.abs(ty - dot.cy));
                const label: Label = { dot, quote: quoted, fact: added, x: x0, y, line };
                return [{ cost: length + over + aslant / 2, box, line, label }];
              },
            ),
          )
          .toSorted((a, b) => a.cost - b.cost),
      ];
    });
    const orders = (rest: readonly number[]): number[][] =>
      rest.length < 2
        ? [[...rest]]
        : rest.flatMap((i) => orders(rest.filter((j) => j !== i)).map((o) => [i, ...o]));
    let best: { readonly placed: Label[]; readonly cost: number } = { placed: [], cost: Infinity };
    for (const order of orders(spots.map((_, i) => i))) {
      const taken: Box[] = [median.box, legend.box];
      const lines: Line[] = [];
      const placed: Label[] = [];
      let cost = 0;
      for (const i of order) {
        const spot = (spots[i] ?? []).find(
          ({ box, line }) =>
            taken.every((b) => apart(box, b) && !enters(line, b)) &&
            lines.every((l) => !enters(l, box) && !cross(l, line)),
        );
        cost += spot?.cost ?? 10_000;
        if (cost >= best.cost) break;
        if (spot === undefined) continue;
        placed.push(spot.label);
        taken.push(spot.box);
        lines.push(spot.line);
      }
      if (cost < best.cost) best = { placed, cost };
    }
    return best.placed;
  });

  /** The dot under the pointer, or the nearest whose edge is within reach of it. */
  const pointed = (px: number, py: number): Dot | undefined => {
    const [nearest] = dots
      .map((dot) => ({ dot, away: Math.hypot(dot.cx - px, dot.cy - py) - dot.r }))
      .toSorted((a, b) => a.away - b.away);
    return nearest !== undefined && nearest.away <= 6 ? nearest.dot : undefined;
  };
</script>

{#snippet swatch(text: FunderText)}
  <span
    class="mr-1 inline-block size-2 rounded-full"
    style:background-color={paint(text)}
    style:opacity={OPACITY}
  ></span>
{/snippet}
<ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs" aria-label={key.title}>
  <li class="text-secondary">{key.title}</li>
  {#each key.items as item (item.label)}
    <li class="inline-flex items-center gap-1.5">
      <svg width="10" height="10" viewBox="-5 -5 10 10" class="shrink-0" aria-hidden="true">
        <circle r="5" fill={item.colour} fill-opacity={OPACITY} />
      </svg>
      {item.label} ({formatCount(item.count)})
    </li>
  {/each}
</ul>

<div
  class="font-chart"
  style:height="{height}px"
  bind:clientWidth={width}
  role="img"
  aria-label="Beeswarm of {funders.texts.length} different funder texts by length, from {funders
    .shortest.characters} to {formatCount(
    funders.longest.characters,
  )} characters on a log scale, each dot sized by the client rows that carry it; the table view has every text."
>
  {#if W > 0}
    <Chart {padding} tooltipContext={{ mode: "manual" }}>
      {#snippet children({ context })}
        {@const hovered = dots.find((d) => d === context.tooltip.data)}
        <Svg>
          <!-- The length axis: a rule, a tick at each length named, and what such a length is like. -->
          <line x1="0" x2={W} y1={H} y2={H} stroke={ink.axis} />
          {#each ticks as t (t)}
            <line x1={x(t)} x2={x(t)} y1={H} y2={H + 4} stroke={ink.axis} />
            <text x={x(t)} y={H + 17} text-anchor="middle" class="tick">{formatCount(t)}</text>
          {/each}
          {#each captions as c (c.label)}
            <text
              x={c.at}
              y={H + 34}
              text-anchor="middle"
              class="tick"
              font-style="italic"
              fill={ink.mixed}>{c.label}</text
            >
          {/each}
          <text x={W / 2} y={H + 56} text-anchor="middle" class="axis-title"
            >Length of the text{narrow ? "" : " as a return shows it"} (characters, log scale)</text
          >

          <line
            x1={median.at}
            x2={median.at}
            y1="0"
            y2={H}
            stroke={ink.mixed}
            stroke-dasharray="2 3"
          />
          <text
            x={median.right ? median.at + 5 : median.at - 5}
            y={LINE / 2}
            dy="0.32em"
            text-anchor={median.right ? "start" : "end"}
            class="mark-label"
            fill={ink.secondary}>{median.label}</text
          >

          {#each dots as d (d.text.id)}
            <circle cx={d.cx} cy={d.cy} r={d.r} fill={paint(d.text)} fill-opacity={OPACITY} />
          {/each}

          <!-- The key to size: the largest dot and the smallest, on one base line. -->
          <g fill="none" stroke={ink.mixed}>
            <circle cx={legend.cx} cy={legend.base - legend.R} r={legend.R} />
            <circle cx={legend.cx} cy={legend.base - legend.k} r={legend.k} />
            <line
              x1={legend.cx}
              x2={legend.textX + 3}
              y1={legend.base - 2 * legend.R}
              y2={legend.base - 2 * legend.R}
            />
            <line
              x1={legend.cx}
              x2={legend.textX + 3}
              y1={legend.base - 2 * legend.k}
              y2={legend.base - 2 * legend.k}
            />
          </g>
          {#each legend.labels as label, i (label)}
            <text
              x={legend.textX}
              y={legend.base - 2 * (i === 0 ? legend.R : legend.k)}
              dy="0.32em"
              text-anchor="end"
              class="mark-label"
              fill={ink.secondary}>{label}</text
            >
          {/each}

          {#each labels as l (l.dot.text.id)}
            <circle cx={l.dot.cx} cy={l.dot.cy} r={l.dot.r} fill="none" stroke={ink.primary} />
            <line
              x1={l.line[0]}
              y1={l.line[1]}
              x2={l.line[2]}
              y2={l.line[3]}
              stroke={ink.surface}
              stroke-width="3"
            />
            <line
              x1={l.line[0]}
              y1={l.line[1]}
              x2={l.line[2]}
              y2={l.line[3]}
              stroke={ink.primary}
            />
            <text
              x={l.x}
              y={l.y}
              dy="0.32em"
              class="mark-label"
              fill={ink.primary}
              paint-order="stroke"
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round">{l.quote}<tspan fill={ink.secondary}>{l.fact}</tspan></text
            >
          {/each}
          {#if hovered}
            <circle
              cx={hovered.cx}
              cy={hovered.cy}
              r={hovered.r + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="2"
            />
          {/if}
          <!-- The whole plot takes the pointer, so a small dot is found from just beside it. -->
          <rect
            x={-padding.left}
            y={-padding.top}
            {width}
            height={H + padding.top}
            fill="transparent"
            role="presentation"
            onpointermove={(e) => {
              const box = e.currentTarget.getBoundingClientRect();
              const dot = pointed(
                e.clientX - box.left - padding.left,
                e.clientY - box.top - padding.top,
              );
              if (dot === undefined) context.tooltip.hide();
              else context.tooltip.show(e, dot);
            }}
            onpointerleave={() => {
              context.tooltip.hide();
            }}
          />
        </Svg>
        <Tooltip.Root contained="container" classes={ROOT}>
          {#snippet children({ data: { text } }: { data: Dot })}
            <p
              class="max-w-72 border-l-2 border-axis pl-2 text-[13px] [overflow-wrap:anywhere] whitespace-pre-line"
            >
              {text.text.length > SHOWN ? `${text.text.slice(0, SHOWN)}…` : text.text}
            </p>
            <p class="mt-0.5 text-secondary">
              {text.text.length > SHOWN
                ? `The first ${formatCount(SHOWN)} of ${formatCount(text.characters)} characters`
                : plural(text.characters, "character")}, as a return shows it
            </p>
            <p class="mt-1 max-w-72 border-t border-hairline pt-1 whitespace-normal">
              First stands under <span class="font-semibold">{text.client}</span>, declared by
              {text.firm}
            </p>
            <table class="mt-1 w-full tabular-nums">
              <tbody>
                <tr class="align-top">
                  <td class="pr-3">Separator found</td>
                  <td class="max-w-40 text-right whitespace-normal">
                    {#if colourBy === "separator"}{@render swatch(text)}{/if}{found(text)}
                  </td>
                </tr>
                <tr>
                  <td class="pr-3">On returns for</td>
                  <td class="text-right">
                    {#if colourBy === "era"}{@render swatch(text)}{/if}{formatQuarters(
                      text.first,
                      text.last,
                    )}
                  </td>
                </tr>
                <tr>
                  <td class="pr-3">Client rows carrying it</td>
                  <td class="text-right font-semibold">{formatCount(text.rows)}</td>
                </tr>
                {#if text.returns !== text.rows}
                  <tr>
                    <td class="pr-3">Returns they are on</td>
                    <td class="text-right">{formatCount(text.returns)}</td>
                  </tr>
                {/if}
                <tr>
                  <td class="pr-3">Client names using it</td>
                  <td class="text-right">{formatCount(text.clientNames)}</td>
                </tr>
                {#if text.firms > 1}
                  <tr>
                    <td class="pr-3">Firms declaring it</td>
                    <td class="text-right">{formatCount(text.firms)}</td>
                  </tr>
                {/if}
              </tbody>
            </table>
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  {/if}
</div>
