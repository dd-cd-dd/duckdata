<script lang="ts">
  import { scaleBand, scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatPercent } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { AGE_LABEL, AGE_TICK, EQUITY, PRODUCTS, type Age, type AgeProduct } from "./load";

  let { data }: { data: AgeProduct } = $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 400 : 340);
  const pad = $derived({ top: 26, right: wide ? 176 : 8, bottom: 40, left: 40 });
  const GAP = 2;

  const y = $derived(
    scaleLinear()
      .domain([0, 1])
      .range([height - pad.bottom, pad.top]),
  );
  const TICKS = [0, 0.25, 0.5, 0.75, 1];

  // The bands are unequal spans of age, so they stand apart as separate columns, not on an axis.
  const x = $derived(
    scaleBand<Age>()
      .domain(data.bands.map((b) => b.age))
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)])
      .paddingInner(0.2)
      .paddingOuter(0.1),
  );

  /** Each band's column, its segments bottom up with 2 px gaps. */
  const columns = $derived.by(() => {
    const w = x.bandwidth();
    return data.bands.map((band) => {
      const left = x(band.age) ?? 0;
      let below = 0;
      const top = band.counts.findLastIndex((n) => n > 0);
      const segments = PRODUCTS.map((product, p) => {
        const n = band.counts[p] ?? 0;
        const share = n / band.total;
        const lo = y(below) - (below === 0 ? 0 : GAP / 2);
        below += share;
        const hi = y(below) + (p === top ? 0 : GAP / 2);
        return { product, n, share, lo, hi };
      });
      const equity = segments.filter((s) => EQUITY.includes(s.product.key));
      const purchase = segments.find((s) => s.product.key === "purchase");
      return {
        band,
        left,
        w,
        segments,
        equity: {
          n: equity.reduce((sum, s) => sum + s.n, 0),
          lo: Math.max(...equity.map((s) => s.lo)),
        },
        purchase: { n: purchase?.n ?? 0, lo: purchase?.lo ?? y(0), hi: purchase?.hi ?? y(0) },
      };
    });
  });

  // The band under the pointer or picked by the keyboard.
  let at = $state<Age>();
  const pointed = $derived(columns.find((c) => c.band.age === at));
  function onkeydown(e: KeyboardEvent) {
    const list = columns.map((c) => c.band.age);
    const i = at === undefined ? -1 : list.indexOf(at);
    const moves: Partial<Record<string, Age>> = {
      ArrowLeft: list[Math.max(0, i - 1)],
      ArrowRight: list[Math.min(list.length - 1, i + 1)],
      Home: list[0],
      End: list.at(-1),
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }

  // Direct labels beside the oldest band's column: each product's name at its segment's middle,
  // pushed apart where two are closer than a line; a bracket gathers the three equity products.
  const last = $derived(columns.at(-1));
  const labels = $derived.by(() => {
    if (last === undefined || !wide) return [];
    const placed = last.segments.map((s) => ({ product: s.product, y: (s.lo + s.hi) / 2 }));
    for (let i = placed.length - 2; i >= 0; i--) {
      const [here, above] = [placed[i], placed[i + 1]];
      if (here && above && here.y - above.y < 14) here.y = above.y + 14;
    }
    return placed.map((p) => ({ ...p, x: last.left + last.w + 16 }));
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg
      {width}
      {height}
      role="application"
      tabindex="0"
      aria-label="Originated loans by the first applicant's age band, each band's column split by what the loan is for; arrow keys step through the bands"
      class={FOCUS}
      {onkeydown}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
    >
      {#each TICKS as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={pad.left - 6}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          font-size="11"
          fill={ink.secondary}>{Math.round(t * 100)}%</text
        >
      {/each}
      {#each columns as c (c.band.age)}
        <g opacity={at === undefined || at === c.band.age ? 1 : 0.45}>
          {#each c.segments as s (s.product.key)}
            {#if s.lo - s.hi > 0}
              <rect x={c.left} y={s.hi} width={c.w} height={s.lo - s.hi} fill={s.product.fill} />
            {/if}
          {/each}
          <rect
            x={c.left}
            y={y(1)}
            width={c.w}
            height={y(0) - y(1)}
            fill="none"
            stroke={ink.primary}
            class="pointer-events-none"
          />
          {#if c.w >= 28 && c.purchase.lo - c.purchase.hi > 18}
            <text
              x={c.left + c.w / 2}
              y={c.purchase.lo - 8}
              text-anchor="middle"
              font-size="12"
              font-weight="600"
              fill={palette.marker_color}>{formatPercent(c.purchase.n / c.band.total)}</text
            >
          {/if}
          <text
            x={c.left + c.w / 2}
            y={pad.top - 8}
            text-anchor="middle"
            font-size="12"
            font-weight="600"
            fill={ink.primary}>{formatPercent(c.equity.n / c.band.total)}</text
          >
        </g>
        <text
          x={c.left + c.w / 2}
          y={height - pad.bottom + 15}
          text-anchor="middle"
          font-size="12"
          fill={at === c.band.age ? ink.primary : ink.secondary}
          >{c.w >= 72 ? AGE_LABEL[c.band.age] : AGE_TICK[c.band.age]}</text
        >
        <text
          x={c.left + c.w / 2}
          y={height - pad.bottom + 30}
          text-anchor="middle"
          font-size="11"
          fill={ink.secondary}>{formatCompact(c.band.total)}</text
        >
        <rect
          role="presentation"
          x={c.left - (x.step() - c.w) / 2}
          y={pad.top}
          width={x.step()}
          height={height - pad.top}
          fill="transparent"
          onpointerenter={() => (at = c.band.age)}
        />
      {/each}
      {#if wide && last}
        {@const bx = last.left + last.w + 6}
        <path d="M{bx},{y(1) + 1}h4V{last.equity.lo - 1}h-4" fill="none" stroke={ink.mixed} />
        <text x={bx + 10} y={pad.top - 8} font-size="12" fill={ink.secondary}>Against the home</text
        >
      {/if}
      {#each labels as l (l.product.key)}
        <text x={l.x} y={l.y} dy="0.32em" font-size="12" fill={ink.primary}>{l.product.label}</text>
      {/each}
    </svg>
    {#if pointed}
      <Tip
        {...beside(pointed.left + pointed.w / 2, width, pointed.w / 2 + 8)}
        top={8}
        title="First applicant aged {AGE_LABEL[pointed.band.age].toLowerCase()}"
      >
        <table>
          <tbody>
            {#each pointed.segments.toReversed() as s (s.product.key)}
              <tr>
                <td class="pr-3">
                  <span
                    class="on-page mr-1.5 inline-block size-2.5 rounded-[2px] border border-ink align-[-1px]"
                    style:background-color={s.product.fill}
                  ></span>{s.product.label}
                </td>
                <td class="pr-2 text-right">{formatCompact(s.n)}</td>
                <td class="text-right text-secondary">{formatPercent(s.share)}</td>
              </tr>
            {/each}
            <tr class="font-semibold">
              <td class="pt-1">Originated</td>
              <td class="pt-1 pr-2 text-right">{formatCompact(pointed.band.total)}</td>
            </tr>
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
