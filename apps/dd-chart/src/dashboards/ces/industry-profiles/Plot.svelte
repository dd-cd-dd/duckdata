<script lang="ts">
  // Everything drawn inside the Chart: axes, weekly-pay curves, bubbles, labels and the tooltip.
  import { Axis, Svg, Tooltip, getChartContext } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatDollars, formatJobs } from "../format";
  import Tip, { ROOT } from "../Tip.svelte";
  import {
    BASE_YEAR,
    FONT_SIZE,
    MEASURES,
    placeLabels,
    type Measure,
    type Point,
    type Sector,
  } from "./model";

  let {
    points,
    x,
    y,
    xDomain,
    yDomain,
    colour,
    names,
    total,
    sector,
    maxJobs,
  }: {
    /** Largest first, so small bubbles are drawn over big ones. */
    points: readonly Point[];
    x: Measure;
    y: Measure;
    xDomain: [number, number];
    yDomain: [number, number];
    colour: ReadonlyMap<string, Sector>;
    /** Plot labels by industry code. */
    names: ReadonlyMap<string, string>;
    /** Total private, drawn as a cross where it has both values. */
    total: Point | undefined;
    /** The supersector the legend points at, or "". */
    sector: string;
    maxJobs: number;
  } = $props();

  const context = getChartContext<Point>();
  const sx = $derived(MEASURES[x]);
  const sy = $derived(MEASURES[y]);
  const xs = $derived(
    (sx.log ? scaleLog() : scaleLinear()).domain(xDomain).range([0, context.width]),
  );
  const ys = $derived(
    (sy.log ? scaleLog() : scaleLinear()).domain(yDomain).range([context.height, 0]),
  );
  const ticksOf = (log: boolean, list: readonly number[], domain: [number, number]) =>
    log
      ? list.filter((t) => t >= domain[0] && t <= domain[1])
      : scaleLinear().domain(domain).ticks(6);
  const maxRadius = $derived(Math.max(14, Math.min(30, context.width / 28)));
  const radius = (jobs: number) => Math.max(2.5, maxRadius * Math.sqrt(jobs / maxJobs));

  const circles = $derived(
    points.map((p) => ({
      point: p,
      key: p.industry.code,
      x: xs(p.x),
      y: ys(p.y),
      r: radius(p.industry.jobs),
      text: names.get(p.industry.code) ?? p.industry.name,
    })),
  );
  const hovered = $derived(circles.find((c) => c.point === context.tooltip.data));

  // Weekly pay is hours times hourly pay: on these axes each level is a curve.
  const weekly = $derived(
    x === "hours" && y === "pay"
      ? [1000, 1500, 2000, 2500].flatMap((w) => {
          const steps = Array.from(
            { length: 41 },
            (_, k) => xDomain[0] + ((xDomain[1] - xDomain[0]) * k) / 40,
          ).filter((h) => w / h >= yDomain[0] && w / h <= yDomain[1]);
          const last = steps.at(-1);
          if (steps.length < 2 || last === undefined) return [];
          return [
            {
              w,
              d: steps
                .map((h, k) => `${k === 0 ? "M" : "L"}${String(xs(h))},${String(ys(w / h))}`)
                .join(""),
              end: { x: xs(last), y: ys(w / last) },
            },
          ];
        })
      : [],
  );
  const cross = $derived(total && { x: xs(total.x), y: ys(total.y) });

  // Label priority: the two largest industries, the extremes on each axis and diagonal, then more
  // of the largest and the runners-up at each extreme.
  const order = $derived.by(() => {
    const by = (f: (c: (typeof circles)[number]) => number) =>
      circles.toSorted((a, b) => f(a) - f(b));
    const norm = (c: (typeof circles)[number]) => ({
      u: c.x / Math.max(1, context.width),
      v: 1 - c.y / Math.max(1, context.height),
    });
    const ends = [
      by((c) => c.y),
      by((c) => -c.y),
      by((c) => -c.x),
      by((c) => c.x),
      by((c) => -(norm(c).u + norm(c).v)),
      by((c) => norm(c).u + norm(c).v),
    ];
    const large = by((c) => -c.point.industry.jobs);
    const keys = [
      ...large.slice(0, 2).map((c) => c.key),
      ...ends.map((list) => list[0]?.key ?? ""),
      ...large.slice(2, 6).map((c) => c.key),
      ...ends.map((list) => list[1]?.key ?? ""),
      ...large.slice(6, 12).map((c) => c.key),
    ];
    return [...new Set(keys)].filter((k) => k !== "");
  });
  const labels = $derived(
    context.width > 0
      ? placeLabels(
          circles,
          order.slice(0, context.width < 500 ? 8 : 18),
          context.width,
          context.height,
          cross ? [{ x: cross.x - 7, y: cross.y - 18, w: 80, h: 25 }] : [],
        )
      : [],
  );
  const dim = (c: (typeof circles)[number]) =>
    sector !== "" && c.point.industry.sectorCode !== sector;
</script>

<Svg>
  <Axis
    placement="bottom"
    grid
    rule
    ticks={ticksOf(sx.log, sx.ticks, xDomain)}
    format={sx.tick}
    label={sx.axis}
  />
  <Axis
    placement="left"
    grid
    rule
    ticks={ticksOf(sy.log, sy.ticks, yDomain)}
    format={sy.tick}
    label={sy.axis}
  />
  {#each weekly as curve (curve.w)}
    <path d={curve.d} fill="none" stroke={ink.axis} stroke-width="1" stroke-dasharray="3 3" />
    <text
      x={curve.end.x - 4}
      y={curve.end.y - 4}
      text-anchor="end"
      font-size="10"
      fill={ink.secondary}
      paint-order="stroke"
      stroke={ink.surface}
      stroke-width="3"
      pointer-events="none">{formatDollars(curve.w, false)} a week</text
    >
  {/each}
  {#each circles as c (c.key)}
    {@const paint = colour.get(c.point.industry.sectorCode)?.colour ?? ink.mixed}
    <g
      style:transform="translate({c.x}px, {c.y}px)"
      opacity={dim(c) ? 0.12 : 1}
      class="motion-safe:transition-[transform,opacity] motion-safe:duration-500"
    >
      <circle r={c.r} fill={paint} fill-opacity="0.85" stroke={ink.surface} stroke-width="1" />
    </g>
  {/each}
  {#if cross}
    <g stroke={ink.primary} stroke-width="1.5" pointer-events="none">
      <line x1={cross.x - 6} x2={cross.x + 6} y1={cross.y} y2={cross.y} />
      <line x1={cross.x} x2={cross.x} y1={cross.y - 6} y2={cross.y + 6} />
    </g>
    <text
      x={cross.x + 8}
      y={cross.y - 6}
      font-size={FONT_SIZE}
      fill={ink.primary}
      paint-order="stroke"
      stroke={ink.surface}
      stroke-width="3"
      pointer-events="none">All private</text
    >
  {/if}
  {#if hovered}
    <circle
      cx={hovered.x}
      cy={hovered.y}
      r={hovered.r + 3}
      fill="none"
      stroke={ink.primary}
      stroke-width="2"
      pointer-events="none"
    />
  {/if}
  {#each labels as l (l.key)}
    <text
      x={l.x}
      y={l.y}
      dy="0.35em"
      text-anchor={l.anchor}
      font-size={FONT_SIZE}
      fill={ink.primary}
      opacity={sector === "" ||
      circles.find((c) => c.key === l.key)?.point.industry.sectorCode === sector
        ? 1
        : 0.15}
      paint-order="stroke"
      stroke={ink.surface}
      stroke-width="3"
      stroke-linejoin="round"
      pointer-events="none">{l.text}</text
    >
  {/each}
</Svg>
<Tooltip.Root x="data" y="data" xOffset={14} yOffset={14} classes={ROOT}>
  {#snippet children({ data }: { data: Point })}
    {@const i = data.industry}
    {@const facts: readonly { label: string; value: string; key: Measure | "" }[] = [
      { label: "Hourly pay", value: formatDollars(i.pay), key: "pay" },
      { label: "Weekly hours", value: MEASURES.hours.format(i.hours), key: "hours" },
      { label: "Weekly pay", value: formatDollars(i.weekly), key: "" },
      { label: "Jobs", value: formatJobs(i.jobs), key: "jobs" },
      { label: "Women", value: i.women === null ? "not published" : MEASURES.women.format(i.women), key: "women" },
      {
        label: "Production workers",
        value: i.production === null ? "not published" : MEASURES.production.format(i.production),
        key: "production",
      },
      { label: `Jobs since ${String(BASE_YEAR)}`, value: MEASURES.jobGrowth.format(i.jobs / i.jobsBase - 1), key: "jobGrowth" },
      {
        label: `Real pay since ${String(BASE_YEAR)}`,
        value: MEASURES.realPayGrowth.format(i.realPay / i.realPayBase - 1),
        key: "realPayGrowth",
      },
    ]}
    <Tip
      title={i.name}
      swatch={colour.get(i.sectorCode)?.colour ?? ink.mixed}
      sub={i.sector}
      facts={facts.map((f) => ({ ...f, strong: f.key === x || f.key === y }))}
      width="w-72"
    />
  {/snippet}
</Tooltip.Root>
