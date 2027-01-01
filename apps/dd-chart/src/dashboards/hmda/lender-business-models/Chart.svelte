<script lang="ts">
  import { scaleLinear, scaleSqrt } from "d3-scale";
  import { ink } from "../../../palette";
  import { AGENCIES, LENDER_KIND_ORDER, LENDER_KINDS, formatDenialRate } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, pointing, spoken } from "../ui";
  import { median, type Lender } from "./load";

  // Largest first, so the small dots are drawn over the big ones.
  let { lenders }: { lenders: readonly Lender[] } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const HIST = 64;
  const pad = { top: 36, right: 12, bottom: 50, left: 48 };
  const plotTop = pad.top + HIST + 40;
  const height = $derived(plotTop + (wide ? 420 : 340) + pad.bottom);
  const bottom = $derived(height - pad.bottom);

  // A thousand lenders sold exactly none or all of their loans. On a plain axis each would be one
  // line of dots, so each gets a column to spread across, with the open range between.
  const band = $derived(wide ? 40 : 28);
  const GAP = 10;
  const none = pad.left;
  const all = $derived(width - pad.right - band);
  const x = $derived(scaleLinear().range([none + band + GAP, all - GAP]));
  // Square-root: half the lenders deny under a tenth, and a linear scale would crush them together.
  const y = $derived(scaleSqrt().range([bottom, plotTop]));

  const dots = $derived(
    lenders.map((l, i) => {
      // Multiples of the golden ratio spread evenly, and the same way at every draw.
      const spread = band * (0.1 + ((i * 0.618034) % 1) * 0.8);
      return {
        l,
        cx: l.sold === 0 ? none + spread : l.sold === l.originated ? all + spread : x(l.soldShare),
        cy: y(l.denialRate),
        r: Math.max(
          1.8,
          Math.sqrt(l.originated / (lenders[0]?.originated ?? 1)) * (wide ? 22 : 15),
        ),
      };
    }),
  );

  // The histogram: the lenders that sold none, those in each 5-point step between, and all.
  const STEPS = 20;
  const bins = $derived(
    Array.from({ length: STEPS + 2 }, (_, b) => {
      const inBin = lenders.filter(
        (l) =>
          b ===
          (l.sold === 0
            ? 0
            : l.sold === l.originated
              ? STEPS + 1
              : 1 + Math.floor(l.soldShare * STEPS)),
      );
      const [from, to] = [(b - 1) / STEPS, b / STEPS];
      let hi = 0;
      return {
        ...(b === 0
          ? { name: "Sold none", x0: none, x1: none + band }
          : b > STEPS
            ? { name: "Sold all", x0: all, x1: all + band }
            : {
                name: `Sold ${formatPercent(from)} to ${formatPercent(to)}`,
                x0: x(from) + 1,
                x1: x(to) - 1,
              }),
        total: inBin.length,
        // Too few lenders for a steady median: no step drawn.
        median: inBin.length >= 10 ? median(inBin.map((l) => l.denialRate)) : undefined,
        stack: LENDER_KIND_ORDER.map((kind) => {
          const n = inBin.filter((l) => l.kind === kind).length;
          hi += n;
          return { ...LENDER_KINDS[kind], n, hi };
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
  const h = $derived(
    scaleLinear()
      .domain([0, Math.max(...bins.map((b) => b.total))])
      .range([pad.top + HIST, pad.top]),
  );

  // The pointer's or the keyboard's lender or bar; -1 for none.
  let dot = $state(-1);
  let bar = $state(-1);
  const pointed = $derived(dots[dot]);
  const bin = $derived(bins[bar]);
  const binFacts = $derived(
    bin
      ? [
          { label: "Lenders", value: formatCount(bin.total), strong: true },
          ...bin.stack.map((s) => ({
            label: s.plural,
            value: formatCount(s.n),
            colour: s.fill,
          })),
          ...(bin.median === undefined
            ? []
            : [{ label: "Median denial rate", value: formatPercent(bin.median, 1), strong: true }]),
        ]
      : [],
  );
  const clear = () => ([dot, bar] = [-1, -1]);
  /** The slider's places: the lenders from 1 up, the bars from -1 down, and 0 for neither. */
  const place = $derived(bar < 0 ? dot + 1 : bar - bins.length);
  function step(to: number) {
    // Between the largest lender and the last bar, an arrow steps over the 0.
    const at = to === 0 ? (dot === 0 ? -1 : 1) : to;
    [dot, bar] = at > 0 ? [at - 1, -1] : [-1, bins.length + at];
  }
  function point(px: number, py: number) {
    clear();
    if (py < pad.top + HIST + 10) bar = bins.findLastIndex((b) => px >= b.x0);
    let reach = 12;
    for (const [i, d] of dots.entries()) {
      const away = Math.max(0, Math.hypot(d.cx - px, d.cy - py) - d.r);
      if (away <= reach) [dot, reach] = [i, away];
    }
  }
  // Chromium makes an svg that listens for blur a tab stop of its own, so the slider has that half.
  const { onblur, onkeyup, ...pointer } = pointing(clear, point);
</script>

<!-- The slider is out of sight, so its focus ring is drawn round the chart. -->
<div
  class="font-chart relative outline-offset-2 has-focus-visible:outline-2 has-focus-visible:outline-ink"
  bind:clientWidth={width}
>
  <input
    class="sr-only"
    type="range"
    min={-bins.length}
    max={lenders.length}
    value={place}
    aria-label="Right arrow: lenders, largest first. Left arrow: the bars, from sold all to sold none"
    aria-valuetext={pointed
      ? `${pointed.l.name}, ${formatCount(pointed.l.originated)} loans made, ${formatPercent(pointed.l.soldShare)} sold, ${formatDenialRate(pointed.l)} denied`
      : bin
        ? `${bin.name}: ${spoken(binFacts)}`
        : "nothing picked"}
    oninput={(e) => {
      step(e.currentTarget.valueAsNumber);
    }}
    onfocus={() => {
      if (place === 0) step(1);
    }}
    {onblur}
    {onkeyup}
  />
  {#if width > 0}
    <svg
      {width}
      {height}
      role="img"
      aria-label="Each lender's share of loans sold within the year against its denial rate"
      class="block"
      {...pointer}
    >
      {#each [none, all] as left, i (i)}
        <rect x={left} y={plotTop} width={band} height={bottom - plotTop} fill={ink.wash} />
        <text x={left + band / 2} y={bottom + 18} text-anchor="middle" class="tick"
          >{i === 0 ? "None" : "All"}</text
        >
      {/each}
      {#if bin}
        <rect
          x={bin.x0}
          y={pad.top}
          width={bin.x1 - bin.x0}
          height={bottom - pad.top}
          fill={ink.wash}
        />
      {/if}
      {#each bins as b, i (i)}
        {#each b.stack as s (s.label)}
          <rect
            x={b.x0}
            y={h(s.hi)}
            width={Math.max(0.5, b.x1 - b.x0 - 1)}
            height={h(0) - h(s.n)}
            fill={s.fill}
          />
        {/each}
        {#if i < 2 || i >= STEPS}
          <text
            x={(b.x0 + b.x1) / 2}
            y={h(b.total) - 4}
            text-anchor="middle"
            class="mark-label tabular-nums"
            fill={ink.primary}>{formatCount(b.total)}</text
          >
        {/if}
      {/each}
      <line x1={pad.left} x2={width - pad.right} y1={h(0)} y2={h(0)} stroke={ink.axis} />

      {#each [0, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1] as t (t)}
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
      {#each [0.25, 0.5, 0.75] as t (t)}
        <text x={x(t)} y={bottom + 18} text-anchor="middle" class="tick">{formatPercent(t)}</text>
      {/each}
      <text x={x(0.5)} y={height - 6} text-anchor="middle" class="axis-title"
        >Share of loans sold within the year</text
      >
      <text x="0" y={plotTop - 14} class="axis-title">Denial rate (square-root scale)</text>
      <text x="0" y="12" class="axis-title">Lenders</text>

      {#each dots as d (d.l.lei)}
        <circle
          cx={d.cx}
          cy={d.cy}
          r={d.r}
          fill={LENDER_KINDS[d.l.kind].fill}
          stroke={ink.surface}
          stroke-width={d.r > 4 ? 1 : 0.5}
        />
      {/each}
      <!-- First a gap in the background's colour, to stand clear of the dots. -->
      {#each [{ stroke: ink.surface, w: 5 }, { stroke: ink.primary, w: 2 }] as { stroke, w } (w)}
        <path d={steps} fill="none" {stroke} stroke-width={w} stroke-linecap="round" />
      {/each}
      {#if pointed}
        <circle
          cx={pointed.cx}
          cy={pointed.cy}
          r={pointed.r + 3}
          fill="none"
          stroke={ink.primary}
          stroke-width="2"
        />
      {/if}
    </svg>
    {#if pointed}
      {@const l = pointed.l}
      <Tip
        {...beside(pointed.cx, width, pointed.r + 8)}
        {...pointed.cy > (plotTop + bottom) / 2
          ? { bottom: height - pointed.cy + 14 }
          : { top: pointed.cy + 14 }}
        title={l.name}
        sub="{LENDER_KINDS[l.kind].label}, supervised by {AGENCIES[l.agency]}"
        facts={[
          { label: "Loans made", value: formatCount(l.originated) },
          { label: "Sold within the year", value: formatPercent(l.soldShare), strong: true },
          { label: "Denial rate", value: formatDenialRate(l), strong: true },
          { label: "Denied", value: `${formatCount(l.denied)} of ${formatCount(l.decided)}` },
          { label: "Second-lien share", value: formatPercent(l.secondLiens / l.originated) },
          ...(l.purchase.decided >= 20
            ? [{ label: "First-lien purchase denial rate", value: formatDenialRate(l.purchase) }]
            : []),
        ]}
      />
    {:else if bin}
      <Tip
        {...beside((bin.x0 + bin.x1) / 2, width, 24)}
        top={plotTop}
        title={bin.name}
        facts={binFacts}
      />
    {/if}
  {/if}
</div>
