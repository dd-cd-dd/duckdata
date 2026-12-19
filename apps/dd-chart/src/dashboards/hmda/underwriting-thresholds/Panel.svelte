<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatPercent, formatTick } from "../format";
  import { FOCUS } from "../ui";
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
    /** The ratio's name, for the chart's accessible label. */
    label: string;
  } = $props();

  // The share denied is the page's black step line, as in the lenders' scatter.
  const BLUE = palette.categorical[0];
  const DENIED = ink.primary;
  const OPEN = 44;

  let width = $state(0);
  const bins = $derived(data.bins.filter((b) => b.lo >= domain[0] && b.hi <= domain[1]));
  const open = $derived(data.open);
  const pad = $derived({ left: 44, right: open ? OPEN + 10 : 10 });
  const rows = { top: 34, volume: 170, gap: 26, rate: 110, axis: 22 };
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
  const rate = (b: { applications: number; denied: number }): number =>
    b.applications > 0 ? b.denied / b.applications : 0;
  const yVolume = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...bins.map(density))])
      .nice()
      .range([volumeBase, rows.top]),
  );
  const yRate = scaleLinear().domain([0, 1]).range([rateBase, rateTop]);
  // Each line's label on the lower of two rows unless it would touch the one before it there.
  const labelled = $derived.by(() => {
    const ends = [-Infinity, -Infinity];
    return limits.map((l) => {
      const half = (l.label.length * 6.5) / 2 + 3;
      const row = x(l.at) - half > (ends[0] ?? 0) ? 0 : 1;
      ends[row] = x(l.at) + half;
      return { ...l, y: rows.top - 8 - row * 13 };
    });
  });
  const xTicks = $derived(x.ticks(Math.max(2, Math.floor((width - pad.left - pad.right) / 70))));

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

<!-- The readout: the band under the pointer or the keyboard, above the chart so it covers nothing. -->
<div class="font-chart min-h-10 text-xs" aria-live="polite">
  {#if pointed}
    {@const b = at === undefined ? undefined : bins[at]}
    <p>
      <span class="font-semibold">{pointed.name}</span>:
      <span class="font-semibold tabular-nums">{formatCompact(pointed.applications)}</span>
      {noun}<span class="text-secondary"
        >, {formatPercent(pointed.applications / data.total, 1)} of all{#if b && b.exact > 0}, {formatCompact(
            b.exact,
          )} of them exactly {formatRatio(b.hi)}{/if};</span
      >
      <span class="font-semibold tabular-nums"
        >{formatPercent(pointed.denied / pointed.applications, 1)}</span
      >
      denied.
    </p>
    {#if limit}
      <p class="text-secondary">The line at {limit.label}: {limit.gloss}.</p>
    {/if}
  {:else}
    <p class="text-secondary">
      Hover a band, or focus the chart and use the arrow keys, for its numbers.
    </p>
  {/if}
</div>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- A slider over the bands: arrow keys step, the readout above says where. -->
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

      <!-- Volume row: gridlines, ticks, columns. -->
      {#each yVolume.ticks(4) as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={yVolume(t)}
          y2={yVolume(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={pad.left - 6}
          y={yVolume(t)}
          dy="0.32em"
          text-anchor="end"
          font-size="11"
          fill={ink.secondary}>{formatTick(t)}</text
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
      {#each [0, 0.25, 0.5, 0.75, 1] as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={yRate(t)}
          y2={yRate(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={pad.left - 6}
          y={yRate(t)}
          dy="0.32em"
          text-anchor="end"
          font-size="11"
          fill={ink.secondary}>{t * 100}%</text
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
          font-size="11"
          fill={ink.secondary}>{formatCompact(open.applications)}</text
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
        <text
          x={x0 + OPEN / 2}
          y={height - 6}
          text-anchor="middle"
          font-size="11"
          fill={ink.secondary}>&gt;60</text
        >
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
        <text x={x(l.at)} y={l.y} text-anchor="middle" font-size="11" fill={ink.primary}
          >{l.label}</text
        >
      {/each}

      {#each xTicks as t (t)}
        <text x={x(t)} y={height - 6} text-anchor="middle" font-size="11" fill={ink.secondary}
          >{t}</text
        >
      {/each}

      {#if at !== undefined && pointed}
        {@const b = bins[at]}
        <circle
          cx={b ? x((b.lo + b.hi) / 2) : width - pad.right + 10 + OPEN / 2}
          cy={yRate(rate(pointed))}
          r="4"
          fill={DENIED}
          stroke={ink.surface}
          stroke-width="2"
        />
      {/if}
    </svg>
  {/if}
</div>
