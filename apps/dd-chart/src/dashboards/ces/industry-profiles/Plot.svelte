<script lang="ts">
  // Everything drawn inside the Chart: axes, bubbles, labels and the tooltip.
  import { Axis, Svg, Tooltip, getChartContext } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatDollars, formatJobs } from "../format";
  import Tip, { ROOT } from "../Tip.svelte";
  import { BASE_YEAR, MEASURES, placeLabels, type Measure, type Point } from "./model";

  let {
    points,
    x,
    y,
    xDomain,
    yDomain,
    names,
    group,
    maxJobs,
  }: {
    /** Largest first, so small bubbles are drawn over big ones. */
    points: readonly Point[];
    x: Measure;
    y: Measure;
    xDomain: [number, number];
    yDomain: [number, number];
    /** Plot labels by industry code. */
    names: ReadonlyMap<string, string>;
    /** The name of the group pointed at in the key, or "". */
    group: string;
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
          order.slice(0, context.width < 500 ? 5 : 10),
          context.width,
          context.height,
        )
      : [],
  );
  const dim = (c: (typeof circles)[number]) =>
    group !== "" && c.point.industry.group.name !== group;
</script>

<Svg>
  <Axis
    placement="bottom"
    grid
    rule
    tickMarks={false}
    ticks={ticksOf(sx.log, sx.ticks, xDomain)}
    format={sx.tick}
    classes={{ tickLabel: "tick" }}
  />
  <Axis
    placement="left"
    grid
    rule
    tickMarks={false}
    ticks={ticksOf(sy.log, sy.ticks, yDomain)}
    format={sy.tick}
    classes={{ tickLabel: "tick" }}
  />
  <text x={context.width / 2} y={context.height + 40} text-anchor="middle" class="axis-title"
    >{sx.axis}</text
  >
  <text x={-context.padding.left} y="-16" class="axis-title">{sy.axis}</text>
  {#each circles as c (c.key)}
    <g
      style:transform="translate({c.x}px, {c.y}px)"
      opacity={dim(c) ? 0.12 : 1}
      class="motion-safe:transition-[transform,opacity] motion-safe:duration-500"
    >
      <circle
        r={c.r}
        fill={c.point.industry.group.colour}
        stroke={ink.surface}
        stroke-width="0.75"
      />
    </g>
  {/each}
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
      class="mark-label"
      fill={ink.primary}
      opacity={group === "" ||
      circles.find((c) => c.key === l.key)?.point.industry.group.name === group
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
      swatch={i.group.colour}
      sub={i.sector}
      facts={facts.map((f) => ({ ...f, strong: f.key === x || f.key === y }))}
      width="w-72"
    />
  {/snippet}
</Tooltip.Root>
