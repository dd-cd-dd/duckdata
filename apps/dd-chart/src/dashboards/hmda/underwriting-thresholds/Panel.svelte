<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import Tip from "../Tip.svelte";
  import { FOCUS, beside, type Fact } from "../ui";
  import { formatRatio, type Bin, type Distribution, type Limit } from "./load";

  // One ratio's two rows on one x scale: applications per percentage point above, the share of
  // them denied below, and the lines loan programs draw through both.
  let {
    data,
    domain,
    limits,
    noun,
    label,
  }: {
    data: Distribution;
    /** The stretch of the ratio drawn, in percent; bins outside it still count in shares. */
    domain: readonly [number, number];
    limits: readonly Limit[];
    /** What one bin holds: "decided applications". */
    noun: string;
    /** The ratio's name: the x axis's title, and in the chart's accessible label. */
    label: string;
  } = $props();

  // The share denied is a black step line, as in the lenders' scatter.
  const BLUE = palette.categorical[0];
  const DENIED = ink.primary;
  const OPEN = 44;

  let width = $state(0);
  const bins = $derived(data.bins.filter((b) => b.lo >= domain[0] && b.hi <= domain[1]));
  const open = $derived(data.open);
  const pad = $derived({ left: 44, right: open ? OPEN + 10 : 10 });
  const rows = { top: 54, volume: 170, gap: 42, rate: 110, axis: 46 };
  const volumeBase = rows.top + rows.volume;
  const rateTop = volumeBase + rows.gap;
  const rateBase = rateTop + rows.rate;
  const height = rateBase + rows.axis;

  const x = $derived(
    scaleLinear()
      .domain(domain)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const density = (b: Bin): number => b.applications / (b.hi - b.lo);
  const capital = (s: string): string => `${s.charAt(0).toUpperCase()}${s.slice(1)}`;
  const rate = (b: { applications: number; denied: number }): number =>
    b.applications > 0 ? b.denied / b.applications : 0;
  const yVolume = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...bins.map(density))])
      .nice()
      .range([volumeBase, rows.top]),
  );
  const yRate = scaleLinear().domain([0, 1]).range([rateBase, rateTop]);
  // Each line's label on the lower of two rows, else the upper; none where it would touch on both.
  const labelled = $derived.by(() => {
    const ends = [-Infinity, -Infinity];
    return limits.map((l) => {
      const half = (l.label.length * 6.5) / 2 + 2;
      const row = ends.findIndex((end) => x(l.at) - half > end);
      if (row >= 0) ends[row] = x(l.at) + half;
      return { ...l, named: row >= 0, y: rows.top - 8 - Math.max(0, row) * 13 };
    });
  });
  const xTicks = $derived(x.ticks(5));

  /** The denial rate as steps, one flat run per bin; a gap between bins breaks the line. */
  const steps = $derived.by(() => {
    let d = "";
    let last: number | undefined;
    for (const b of bins) {
      const y = yRate(rate(b));
      d += `${last === b.lo ? "L" : "M"}${String(x(b.lo))},${String(y)}H${String(x(b.hi))}`;
      last = b.hi;
    }
    return d;
  });

  // The bin under the pointer or picked by the keyboard: an index into bins, bins.length for the
  // open band.
  let at = $state<number>();
  const count = $derived(bins.length + (open ? 1 : 0));
  const pointed = $derived(
    at === undefined ? undefined : (bins[at] ?? (at === bins.length ? open : undefined)),
  );
  // The line a bin ends on: the DTI bar just under it, the CLTV bin that holds it.
  const limit = $derived.by(() => {
    const b = at === undefined ? undefined : bins[at];
    return b && limits.find((l) => l.at === b.hi);
  });

  /** The band's figures: how many applications, what share of all, and what share of them denied. */
  const facts = $derived.by((): Fact[] => {
    if (pointed === undefined) return [];
    const b = at === undefined ? undefined : bins[at];
    return [
      { label: capital(noun), value: formatCompact(pointed.applications) },
      { label: "Share of all", value: formatPercent(pointed.applications / data.total, 1) },
      ...(b && b.exact > 0
        ? [{ label: `At exactly ${formatRatio(b.hi)}`, value: formatCompact(b.exact) }]
        : []),
      { label: "Denied", value: formatPercent(rate(pointed), 1), strong: true },
    ];
  });

  function onpointermove(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const px = e.clientX - svg.getBoundingClientRect().left;
    if (open && px > width - pad.right) {
      at = bins.length;
      return;
    }
    const v = x.invert(px);
    const i = bins.findIndex((b) => v > b.lo && v <= b.hi);
    at = i < 0 ? undefined : i;
  }
  function onkeydown(e: KeyboardEvent) {
    const i = at ?? -1;
    const moves: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, i - 1),
      ArrowRight: Math.min(count - 1, i + 1),
      Home: 0,
      End: count - 1,
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }
</script>

<p class="sr-only" aria-live="polite">
  {#if pointed}{pointed.name}: {facts.map((f) => `${f.label} ${f.value}`).join(", ")}{/if}
</p>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- A slider over the bands: arrow keys step, the tooltip says where. -->
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-valuemin={0}
      aria-valuemax={count - 1}
      aria-valuenow={at ?? 0}
      aria-valuetext={pointed?.name ?? "none"}
      aria-label="{label}: {noun} per percentage point above, share denied below; arrow keys step through the bands"
      class="{FOCUS} touch-pan-y"
      {onpointermove}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
      {onkeydown}
    >
      {#if at !== undefined}
        {@const b = bins[at]}
        <rect
          x={b ? x(b.lo) : width - pad.right + 6}
          width={b ? x(b.hi) - x(b.lo) : OPEN}
          y={rows.top}
          height={rateBase - rows.top}
          fill={ink.wash}
        />
      {/if}

      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">{label}</text
      >

      <!-- Volume row: gridlines, ticks, columns. -->
      <text x="0" y="12" class="axis-title">Applications per percentage point</text>
      {#each yVolume.ticks(2) as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={yVolume(t)}
          y2={yVolume(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={pad.left - 6} y={yVolume(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatTick(t)}</text
        >
      {/each}
      {#each bins as b (b.lo)}
        {@const x0 = x(b.lo) + 0.5}
        {@const x1 = x(b.hi) - 0.5}
        {#if b.applications > 0 && x1 > x0}
          <rect
            x={x0}
            y={yVolume(density(b))}
            width={x1 - x0}
            height={volumeBase - yVolume(density(b))}
            fill={BLUE}
          />
        {/if}
      {/each}

      <!-- Rate row. -->
      <text x="0" y={rateTop - 14} class="axis-title">Share denied</text>
      {#each [0, 0.5, 1] as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={yRate(t)}
          y2={yRate(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={pad.left - 6} y={yRate(t)} dy="0.32em" text-anchor="end" class="tick"
          >{t * 100}%</text
        >
      {/each}
      <path
        d={steps}
        fill="none"
        stroke={DENIED}
        stroke-width="2"
        stroke-linejoin="round"
        stroke-linecap="round"
      />

      <!-- The open band, after a break: no width, so no column; its count and its rate. -->
      {#if open}
        {@const x0 = width - pad.right + 10}
        <text
          x={x0 + OPEN / 2}
          y={volumeBase - 6}
          text-anchor="middle"
          class="mark-label tabular-nums"
          fill={ink.primary}>{formatCompact(open.applications)}</text
        >
        <line x1={x0} x2={x0 + OPEN} y1={volumeBase} y2={volumeBase} stroke={ink.axis} />
        <line x1={x0} x2={x0 + OPEN} y1={rateBase} y2={rateBase} stroke={ink.axis} />
        <line
          x1={x0 + 4}
          x2={x0 + OPEN - 4}
          y1={yRate(rate(open))}
          y2={yRate(rate(open))}
          stroke={DENIED}
          stroke-width="2"
          stroke-linecap="round"
        />
        <text x={x0 + OPEN / 2} y={rateBase + 18} text-anchor="middle" class="tick">&gt;60</text>
      {/if}

      <!-- The programs' lines, over both rows. -->
      {#each labelled as l (l.at)}
        <line
          x1={x(l.at)}
          x2={x(l.at)}
          y1={l.y + 4}
          y2={rateBase}
          stroke={ink.primary}
          stroke-opacity="0.35"
        />
        {#if l.named}
          <text x={x(l.at)} y={l.y} text-anchor="middle" class="mark-label" fill={ink.primary}
            >{l.label}</text
          >
        {/if}
      {/each}

      {#each xTicks as t (t)}
        <text x={x(t)} y={rateBase + 18} text-anchor="middle" class="tick">{t}</text>
      {/each}

      {#if at !== undefined && pointed}
        {@const b = bins[at]}
        <circle
          cx={b ? x((b.lo + b.hi) / 2) : width - pad.right + 10 + OPEN / 2}
          cy={yRate(rate(pointed))}
          r="4"
          fill={ink.hollow}
          stroke={DENIED}
          stroke-width="2"
        />
      {/if}
    </svg>
    {#if at !== undefined && pointed}
      {@const b = bins[at]}
      <Tip
        {...beside(b ? x((b.lo + b.hi) / 2) : width - pad.right + 10 + OPEN / 2, width, 16)}
        top={rows.top}
        title={pointed.name}
        sub={limit ? `The line at ${limit.label}: ${limit.gloss}` : ""}
        {facts}
      />
    {/if}
  {/if}
</div>
