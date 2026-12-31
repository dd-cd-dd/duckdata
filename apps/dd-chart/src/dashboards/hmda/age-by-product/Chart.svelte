<script lang="ts">
  import { scaleBand, scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing } from "../ui";
  import type { AgeProduct } from "./load";

  let { data }: { data: AgeProduct } = $props();

  let width = $state(0);
  const height = $derived(width >= 640 ? 430 : 370);
  const pad = { top: 36, right: 2, bottom: 66, left: 40 };

  const y = $derived(scaleLinear().range([height - pad.bottom, pad.top]));
  // The bands are unequal spans of age, so they stand apart as separate columns, not on an axis.
  const x = $derived(
    scaleBand()
      .domain(data.bands.map((b) => b.key))
      .range([pad.left, width - pad.right])
      .paddingInner(0.2)
      .paddingOuter(0.1),
  );

  /** Each band's column, its segments bottom up, 1 px apart so that the thinnest still show. */
  const columns = $derived(
    data.bands.map((band) => {
      let below = 0;
      const segments = band.parts.map((part) => {
        const bottom = y(below) - (below === 0 ? 0 : 1);
        below += part.share;
        return { ...part, top: y(below), height: bottom - y(below) };
      });
      return { ...band, left: x(band.key) ?? 0, segments };
    }),
  );

  // The band under the pointer or picked by the keyboard.
  let at = $state<number>();
  const pointed = $derived(at === undefined ? undefined : columns[at]);
  function onkeydown(e: KeyboardEvent) {
    const last = columns.length - 1;
    const moves: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(0, (at ?? 0) - 1),
      ArrowRight: Math.min(last, (at ?? -1) + 1),
      Home: 0,
      End: last,
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <svg
      {width}
      {height}
      role="application"
      tabindex="0"
      aria-label="Originated loans by the first applicant's age band, each band's column split by what the loan is for; arrow keys step through the bands"
      class={FOCUS}
      {onkeydown}
      {...pointing(() => (at = undefined))}
    >
      <text x="0" y="12" class="axis-title">Share of loans</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">First applicant's age</text
      >
      {#each [0, 0.25, 0.5, 0.75, 1] as t (t)}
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
      {#each columns as c, i (c.key)}
        {@const middle = c.left + x.bandwidth() / 2}
        <g opacity={at === undefined || at === i ? 1 : 0.45}>
          {#each c.segments as s (s.product.key)}
            {#if s.height > 0}
              <rect
                x={c.left}
                y={s.top}
                width={x.bandwidth()}
                height={s.height}
                fill={s.product.fill}
              />
            {/if}
          {/each}
        </g>
        <text
          x={middle}
          y={height - pad.bottom + 17}
          text-anchor="middle"
          class={["tick", at === i && "fill-ink"]}>{x.bandwidth() >= 72 ? c.label : c.tick}</text
        >
        <text x={middle} y={height - pad.bottom + 33} text-anchor="middle" class="tick"
          >{formatCompact(c.total)}</text
        >
        <rect
          role="presentation"
          x={middle - x.step() / 2}
          y={pad.top}
          width={x.step()}
          height={height - pad.top}
          fill="transparent"
          onpointerenter={() => (at = i)}
        />
      {/each}
    </svg>
    {#if pointed}
      <Tip
        {...beside(pointed.left + x.bandwidth() / 2, width, x.bandwidth() / 2 + 8)}
        top={8}
        title="First applicant aged {pointed.label.toLowerCase()}"
        facts={[
          ...pointed.segments.toReversed().map((s) => ({
            label: s.product.label,
            colour: s.product.fill,
            value: formatCompact(s.n),
            aside: formatPercent(s.share),
          })),
          { label: "Originated", value: formatCompact(pointed.total), strong: true },
        ]}
      />
    {/if}
  {/if}
</div>
