<script lang="ts">
  import { scaleLinear, scaleSqrt } from "d3-scale";
  import { ink } from "../../../palette";
  import { AGENCIES, formatDenialRate } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { GROUPS, median, type Lender } from "./load";

  // Largest first, so the small dots are drawn over the big ones.
  let { lenders }: { lenders: readonly Lender[] } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const HIST = 64;
  const pad = { top: 36, right: 12, bottom: 50, left: 48 };
  const plotTop = pad.top + HIST + 40;
  const height = $derived(plotTop + (wide ? 420 : 340) + pad.bottom);
  const bottom = $derived(height - pad.bottom);

  // The x axis has three parts: a column for the lenders that sold none of their loans, the open
  // range between, and a column for those that sold all of them. A thousand lenders sit exactly on
  // 0% or 100%; on a plain axis they would be one line of dots each, here they are spread across
  // their column so their number shows.
  const band = $derived(wide ? 40 : 28);
  const GAP = 10;
  const none = $derived<readonly [number, number]>([pad.left, pad.left + band]);
  const all = $derived<readonly [number, number]>([width - pad.right - band, width - pad.right]);
  const x = $derived(
    scaleLinear()
      .domain([0, 1])
      .range([
        pad.left + band + GAP,
        Math.max(pad.left + band + GAP + 1, width - pad.right - band - GAP),
      ]),
  );
  /** A fixed spread in [0.1, 0.9) from the lender's id, so the jitter does not move between draws. */
  function spread(lei: string): number {
    let hash = 2166136261;
    for (let i = 0; i < lei.length; i++) hash = Math.imul(hash ^ lei.charCodeAt(i), 16777619);
    return 0.1 + ((hash >>> 0) / 2 ** 32) * 0.8;
  }
  const cx = $derived((l: Lender) =>
    l.sold === 0
      ? none[0] + (none[1] - none[0]) * spread(l.lei)
      : l.sold === l.originated
        ? all[0] + (all[1] - all[0]) * spread(l.lei)
        : x(l.soldShare),
  );

  const maxRate = $derived(Math.ceil(Math.max(0.1, ...lenders.map((l) => l.denialRate)) * 10) / 10);
  // Square-root: half the lenders deny under a tenth, and a linear scale would crush them together.
  const y = $derived(scaleSqrt().domain([0, maxRate]).range([bottom, plotTop]));
  const yTicks = $derived([0, 0.2, 0.4, 0.6, 0.8, 1].filter((t) => t <= maxRate));
  const xTicks = [0.25, 0.5, 0.75];

  const maxOriginated = $derived(lenders[0]?.originated ?? 1);
  const radius = $derived((n: number) =>
    Math.max(1.8, Math.sqrt(n / maxOriginated) * (wide ? 22 : 15)),
  );
  const dots = $derived(
    lenders.map((l) => ({ l, cx: cx(l), cy: y(l.denialRate), r: radius(l.originated) })),
  );

  // The marginal histogram: lenders in each column, and per 5-point bin between, stacked by group.
  const BINS = 20;
  const bins = $derived(
    [
      { key: "none", x0: none[0], x1: none[1], pick: (l: Lender) => l.sold === 0 },
      ...Array.from({ length: BINS }, (_, b) => ({
        key: String(b),
        x0: x(b / BINS) + 1,
        x1: x((b + 1) / BINS) - 1,
        pick: (l: Lender) =>
          l.sold > 0 &&
          l.sold < l.originated &&
          Math.min(BINS - 1, Math.floor(l.soldShare * BINS)) === b,
      })),
      { key: "all", x0: all[0], x1: all[1], pick: (l: Lender) => l.sold === l.originated },
    ].map((bin) => {
      const inBin = lenders.filter(bin.pick);
      let lo = 0;
      return {
        ...bin,
        total: inBin.length,
        // Too few lenders for a steady median: no step drawn.
        median: inBin.length >= 10 ? median(inBin.map((l) => l.denialRate)) : undefined,
        stack: GROUPS.map((g) => {
          const n = inBin.filter((l) => l.group === g).length;
          lo += n;
          return { g, lo: lo - n, n };
        }),
      };
    }),
  );
  /** The median denial rate across each bin, as a step line; a gap where a bin has no median. */
  const steps = $derived(
    bins
      .map((b, i) =>
        b.median === undefined
          ? ""
          : `${bins[i - 1]?.median === undefined ? "M" : "L"}${String(b.x0)},${String(y(b.median))}H${String(b.x1)}`,
      )
      .join(""),
  );
  const maxBin = $derived(Math.max(1, ...bins.map((b) => b.total)));
  const h = $derived(
    scaleLinear()
      .domain([0, maxBin])
      .range([pad.top + HIST, pad.top]),
  );

  // The pointer's or the keyboard's lender.
  let at = $state.raw<Lender>();
  const pointed = $derived(dots.find((d) => d.l === at));
  function onpointermove(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: (typeof dots)[number] | undefined;
    let bestD = Infinity;
    for (const d of dots) {
      const dist = Math.max(0, Math.hypot(d.cx - px, d.cy - py) - d.r);
      if (dist <= bestD) [best, bestD] = [d, dist];
    }
    at = best !== undefined && bestD <= 12 ? best.l : undefined;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  <input
    class="sr-only"
    type="range"
    min="0"
    max={Math.max(0, lenders.length - 1)}
    step="1"
    value={at === undefined ? 0 : lenders.indexOf(at)}
    aria-label="Lenders, largest first: arrow keys step through them"
    aria-valuetext={at
      ? `${at.name}, ${formatCount(at.originated)} originated, ${formatPercent(at.soldShare)} sold, ${formatDenialRate(at)} denied`
      : "no lender"}
    oninput={(e) => (at = lenders[e.currentTarget.valueAsNumber])}
    onfocus={() => (at ??= lenders[0])}
    onblur={() => (at = undefined)}
  />
  {#if width > 0}
    <svg
      {width}
      {height}
      role="img"
      aria-label="Each lender's share of originations sold within the year against its denial rate"
      class="block"
      {onpointermove}
      onpointerleave={() => (at = undefined)}
    >
      {#each bins as bin (bin.key)}
        {#each bin.stack as s (s.g.key)}
          {#if s.n > 0}
            <rect
              x={bin.x0}
              y={h(s.lo + s.n)}
              width={Math.max(0.5, bin.x1 - bin.x0 - 1)}
              height={h(s.lo) - h(s.lo + s.n)}
              fill={s.g.fill}
            />
          {/if}
        {/each}
        {#if bin.key === "none" || bin.key === "all" || bin.key === "0" || bin.key === String(BINS - 1)}
          <text
            x={(bin.x0 + bin.x1) / 2}
            y={h(bin.total) - 4}
            text-anchor="middle"
            class="mark-label tabular-nums"
            fill={ink.primary}>{formatCount(bin.total)}</text
          >
        {/if}
      {/each}
      <line
        x1={pad.left}
        x2={width - pad.right}
        y1={pad.top + HIST}
        y2={pad.top + HIST}
        stroke={ink.axis}
      />

      {#each yTicks as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatPercent(t)}</text
        >
      {/each}
      {#each [none, all] as [x0, x1], i (i)}
        <rect x={x0} y={plotTop} width={x1 - x0} height={bottom - plotTop} fill={ink.wash} />
        <text x={(x0 + x1) / 2} y={bottom + 18} text-anchor="middle" class="tick"
          >{i === 0 ? "None" : "All"}</text
        >
      {/each}
      {#each xTicks as t (t)}
        <text x={x(t)} y={bottom + 18} text-anchor="middle" class="tick">{formatPercent(t)}</text>
      {/each}
      <text x={x(0.5)} y={height - 6} text-anchor="middle" class="axis-title"
        >Share of loans sold within the year</text
      >
      <text x="0" y={plotTop - 14} class="axis-title">Denial rate</text>
      <text x="0" y="12" class="axis-title">Lenders</text>

      {#each dots as d (d.l.lei)}
        <circle
          cx={d.cx}
          cy={d.cy}
          r={d.r}
          fill={d.l.group.fill}
          stroke={ink.surface}
          stroke-width={d.r > 4 ? 1 : 0.5}
        />
      {/each}
      <!-- A gap in the background's colour, to stand clear of the dots. -->
      <path
        d={steps}
        fill="none"
        stroke={ink.surface}
        stroke-width="5"
        stroke-linecap="round"
        pointer-events="none"
      />
      <path
        d={steps}
        fill="none"
        stroke={ink.primary}
        stroke-width="2"
        stroke-linecap="round"
        pointer-events="none"
      />
      {#if pointed}
        <circle
          cx={pointed.cx}
          cy={pointed.cy}
          r={pointed.r + 3}
          fill="none"
          stroke={ink.primary}
          stroke-width="2"
          pointer-events="none"
        />
      {/if}
    </svg>
    {#if pointed}
      {@const l = pointed.l}
      <Tip
        {...beside(pointed.cx, width, pointed.r + 8)}
        top={pointed.cy > plotTop + 170 ? pointed.cy - 160 : pointed.cy + 14}
        title={l.name}
        sub="Supervised by {AGENCIES[l.agency]}"
        facts={[
          { label: "Originated", value: formatCount(l.originated) },
          { label: "Sold within the year", value: formatPercent(l.soldShare), strong: true },
          { label: "Denial rate", value: formatDenialRate(l), strong: true },
          { label: "Denied", value: `${formatCount(l.denied)} of ${formatCount(l.decided)}` },
          { label: "Second-lien share", value: formatPercent(l.secondLiens / l.originated) },
          ...(l.purchase.decided >= 20
            ? [
                {
                  label: "First-lien purchase denial rate",
                  value: formatDenialRate(l.purchase),
                },
              ]
            : []),
        ]}
      />
    {/if}
  {/if}
</div>
