<script lang="ts">
  import { ink } from "../../../palette";
  import { MARKED } from "../marked.svelte";
  import { formatChange, formatCount, formatPercent, formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import { HEIGHT, WIDTH, type Atlas, type Comparison, type County, type Figure } from "./load";
  import { BARS, CLASSES, SPLIT, binColor, colorOf, type Model } from "./model";

  // The map and its legend, a histogram of the same counties by the same colour classes. Hovering
  // a county names it and marks its bar; hovering a bar picks out its counties on the map.
  let {
    atlas,
    comparison,
    model,
    mark = "",
  }: {
    atlas: Atlas;
    comparison: Comparison;
    model: Model;
    /** The two-digit FIPS code of a state to outline, "" for none. */
    mark?: string;
  } = $props();

  const fill = (county: County) =>
    county.outcome.kind === "change"
      ? colorOf(county.outcome.change, model.step)
      : "url(#cjc-none)";
  const binOf = $derived(new Map(model.counted.map((c) => [c.county.id, c.bin])));

  let width = $state(0);
  let tall = $state(0);
  /** The county under the pointer, and where the pointer is in the container. */
  let pointed = $state.raw<{ county: County; x: number; y: number }>();
  /** The histogram bar under the pointer. */
  let bar = $state<number>();
  const pointedBin = $derived(pointed && binOf.get(pointed.county.id));

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    const index = e.target instanceof SVGPathElement ? Number(e.target.dataset["i"] ?? "") : NaN;
    const county = comparison.counties[index];
    pointed = county && box && { county, x: e.clientX - box.left, y: e.clientY - box.top };
  }

  // Histogram geometry, in pixels of its own width.
  const H = { top: 30, plot: 84, axis: 30, gap: 6 } as const;
  const histWidth = $derived(Math.min(width, 640));
  const unit = $derived((histWidth - 2 * H.gap) / BARS);
  const xOfBar = (i: number) => i * unit + (i === 0 ? 0 : i === BARS - 1 ? 2 * H.gap : H.gap);
  const xOfEdge = (k: number) => xOfBar(1 + (k + CLASSES) * SPLIT);
  const tallest = $derived(Math.max(1, ...model.bins));
  const yOf = (n: number) => H.top + H.plot - (n / tallest) * H.plot;
  const zero = $derived(xOfEdge(0));
  const comparable = $derived(model.counted.length);
  const tickEvery = $derived(histWidth < 480 ? 2 : 1);

  const figure = (f: Figure) =>
    f.kind === "jobs" ? formatCount(f.jobs) : f.kind === "withheld" ? "withheld" : "no county";
  /** A class edge: "+20%", "−2.5%"; one decimal on a scale of 2.5% classes. */
  const tick = (v: number) => formatChange(v, model.step < 0.05 ? 1 : 0);
  const describe = (i: number) =>
    `${formatCount(model.bins[i] ?? 0)} counties ${
      i === 0
        ? `fell more than ${formatPercent(CLASSES * model.step, model.step < 0.05 ? 1 : 0)}`
        : i === BARS - 1
          ? `grew ${tick(CLASSES * model.step)} or more`
          : `changed ${tick(((i - 1) / SPLIT - CLASSES) * model.step)} to ${tick((i / SPLIT - CLASSES) * model.step)}`
    }`;
</script>

<div bind:clientWidth={width} bind:clientHeight={tall} class="font-chart relative">
  <div class="on-white overflow-hidden rounded">
    <svg
      viewBox="0 0 {WIDTH} {HEIGHT}"
      class="block h-auto w-full"
      role="img"
      aria-label="Map of US counties coloured by change in jobs from {comparison.from} to {comparison.to}"
      onpointermove={point}
      onpointerleave={() => (pointed = undefined)}
    >
      <defs>
        <pattern
          id="cjc-none"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect width="4" height="4" fill={ink.surface} />
          <line x1="0" y1="0" x2="0" y2="4" stroke={ink.mixed} stroke-width="1.2" />
        </pattern>
      </defs>
      <g stroke={ink.surface} stroke-width="0.25" stroke-linejoin="round">
        {#each comparison.counties as county, i (county.id)}
          {@const dim = bar !== undefined && binOf.get(county.id) !== bar}
          <path d={county.d} data-i={i} fill={dim ? ink.track : fill(county)} />
        {/each}
      </g>
      <path
        d={atlas.borders}
        fill="none"
        stroke={ink.surface}
        stroke-width="1"
        stroke-linejoin="round"
      />
      <path d={atlas.outline} fill="none" stroke={ink.axis} stroke-width="0.6" />
      <!-- Yellow has too little contrast on white, so it is edged in black. -->
      {#each [{ stroke: ink.primary, w: 4 }, { stroke: MARKED, w: 2 }] as line (line.w)}
        <path
          d={atlas.states.get(mark) ?? ""}
          fill="none"
          stroke={line.stroke}
          vector-effect="non-scaling-stroke"
          stroke-width={line.w}
          stroke-linejoin="round"
          pointer-events="none"
        />
      {/each}
      {#if pointed}
        <path
          d={pointed.county.d}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
          pointer-events="none"
        />
      {/if}
    </svg>
  </div>

  {#if pointed}
    {@const c = pointed.county}
    {@const below = pointed.y > (width * HEIGHT) / WIDTH / 2}
    <Tip
      title={c.name}
      facts={[
        { label: `Jobs in ${String(comparison.from)}`, value: figure(c.from) },
        { label: `Jobs in ${String(comparison.to)}`, value: figure(c.to) },
        ...(c.outcome.kind === "change"
          ? [{ label: "Change", value: formatChange(c.outcome.change), strong: true }]
          : []),
      ]}
      note={c.outcome.kind === "none" ? c.outcome.why : undefined}
      left={Math.max(0, Math.min(pointed.x + 14, width - 264))}
      top={below ? undefined : pointed.y + 14}
      bottom={below ? tall - pointed.y + 14 : undefined}
    />
  {/if}

  {#if width > 0}
    <svg
      width={histWidth}
      height={H.top + H.plot + H.axis}
      class="mt-2 block overflow-visible"
      role="group"
      aria-label="Counties by change in jobs, coloured as on the map"
    >
      <text x={zero - 6} y={12} text-anchor="end" class="fill-ink text-[12px]"
        >{formatCount(model.fewer)} counties ({formatShare(model.fewer, comparable)}) fewer jobs</text
      >
      <text x={zero + 6} y={12} class="fill-ink text-[12px]"
        >{formatCount(comparable - model.fewer)} ({formatShare(
          comparable - model.fewer,
          comparable,
        )}) more</text
      >
      <line x1={zero} x2={zero} y1={2} y2={H.top - 4} stroke={ink.primary} />
      <g class="on-white">
        <rect y={H.top - 4} width={histWidth} height={H.plot + 4} fill={ink.surface} />
        <line x1={zero} x2={zero} y1={H.top - 4} y2={H.top + H.plot} stroke={ink.primary} />
      </g>
      {#each model.bins as n, i (i)}
        {@const x = xOfBar(i) + 1}
        <rect
          class="on-white"
          {x}
          y={yOf(n)}
          width={Math.max(1, unit - 2)}
          height={H.top + H.plot - yOf(n)}
          fill={binColor(i)}
          stroke={i === pointedBin || i === bar ? ink.primary : "none"}
          stroke-width="1.5"
        />
        <rect
          x={x - 1}
          y={0}
          width={unit}
          height={H.top + H.plot}
          fill="transparent"
          role="img"
          aria-label={describe(i)}
          onpointerenter={() => (bar = i)}
          onpointerleave={() => (bar = undefined)}
        />
      {/each}
      <line x1={0} x2={histWidth} y1={H.top + H.plot} y2={H.top + H.plot} stroke={ink.axis} />
      {#each Array.from({ length: 2 * CLASSES + 1 }, (_, j) => j - CLASSES) as k (k)}
        {#if k % tickEvery === 0}
          <text
            x={xOfEdge(k)}
            y={H.top + H.plot + 14}
            text-anchor="middle"
            class="fill-secondary text-[11px] tabular-nums">{tick(k * model.step)}</text
          >
        {/if}
      {/each}
      {#if CLASSES * model.step < 1}
        <text
          x={xOfBar(0) + unit / 2}
          y={H.top + H.plot + 27}
          text-anchor="start"
          class="fill-secondary text-[11px]">beyond</text
        >
      {/if}
      <text
        x={xOfBar(BARS - 1) + unit / 2}
        y={H.top + H.plot + 27}
        text-anchor="end"
        class="fill-secondary text-[11px]">beyond</text
      >
    </svg>
    <p class="h-4 text-xs text-secondary">
      {bar === undefined
        ? "Point at a bar to pick out its counties on the map."
        : `${describe(bar)}.`}
    </p>
  {/if}
</div>
