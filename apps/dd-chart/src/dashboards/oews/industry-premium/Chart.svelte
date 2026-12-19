<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import {
    formatChange,
    formatDollars,
    formatJobs,
    formatK,
    formatPercent,
    textWidth,
  } from "../format";
  import Tip from "../Tip.svelte";
  import type { Premium, Sector } from "./load";

  let { premium, pointed = $bindable("") }: { premium: Premium; pointed: string } = $props();

  /** Premium and discount: the two poles of the palette's diverging scale. */
  const UP = palette.categorical[0];
  const DOWN = palette.categorical[2];

  let width = $state(0);
  const narrow = $derived(width < 760);
  const ROW = 26;
  // The row labels' column is as wide as the longest name at the size it is drawn, and on a wide
  // screen no narrower than the strips' below, so the two plots line up.
  const labels = $derived(
    Math.ceil(Math.max(...premium.sectors.map((s) => textWidth(s.name, narrow ? 11 : 12)))),
  );
  const pad = $derived({
    top: 22,
    right: 48,
    bottom: 28,
    left: narrow ? labels + 16 : Math.max(236, labels + 20),
  });
  const height = $derived(pad.top + premium.sectors.length * ROW + pad.bottom);
  const rowY = (i: number): number => pad.top + i * ROW + ROW / 2;

  const x = $derived(
    scaleLog()
      .domain(premium.domains.pay)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    [30, 40, 50, 60, 70, 80, 90, 100, 120]
      .map((k) => k * 1000)
      .filter((t) => t >= premium.domains.pay[0] && t <= premium.domains.pay[1])
      .filter((t) => !narrow || t <= 60_000 || t % 20_000 === 0),
  );

  const at = $derived(premium.sectors.findIndex((s) => s.code === pointed));
  const hovered = $derived<Sector | undefined>(premium.sectors[at]);

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const i = Math.floor((e.clientY - box.top - pad.top) / ROW);
    pointed = premium.sectors[i]?.code ?? "";
  }

  function key(e: KeyboardEvent) {
    const last = premium.sectors.length - 1;
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      const next = at < 0 ? 0 : Math.min(last, Math.max(0, at + (e.key === "ArrowUp" ? -1 : 1)));
      pointed = premium.sectors[next]?.code ?? "";
    } else if (e.key === "Home") pointed = premium.sectors[0]?.code ?? "";
    else if (e.key === "End") pointed = premium.sectors[last]?.code ?? "";
    else if (e.key === "Escape") pointed = "";
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    hovered === undefined
      ? "Sectors; up and down step through them"
      : `${hovered.name}: pays ${formatDollars(hovered.paid)} for an occupation mix that earns ${formatDollars(hovered.mix)} nationally, ${formatChange(hovered.premium)}`,
  );
  // The tooltip sits on the side of the plot away from the row's marks, which the diagonal of rows
  // leaves empty.
  const tipFlip = $derived(at >= 0 && rowY(at) > height - 170);
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Sector pay against the pay its occupations earn nationally"
  aria-valuemin={0}
  aria-valuemax={premium.sectors.length - 1}
  aria-valuenow={Math.max(0, at)}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (pointed = "")}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each ticks as t (t)}
        <line x1={x(t)} x2={x(t)} y1={pad.top - 4} y2={height - pad.bottom} stroke={ink.hairline} />
        <text
          x={x(t)}
          y={height - pad.bottom + 16}
          text-anchor="middle"
          class="fill-secondary text-[11px] tabular-nums">{formatK(t)}</text
        >
      {/each}
      <text x={width - 4} y={pad.top - 11} text-anchor="end" class="fill-secondary text-[11px]"
        >Premium</text
      >

      {#each premium.sectors as s, i (s.code)}
        {@const y = rowY(i)}
        {@const color = s.premium >= 1 ? UP : DOWN}
        {#if i === at}
          <rect x={0} y={y - ROW / 2} {width} height={ROW} fill={ink.wash} />
        {/if}
        <text
          x={pad.left - 12}
          {y}
          dy="0.32em"
          text-anchor="end"
          class={[
            narrow ? "text-[11px]" : "text-[12px]",
            i === at ? "fill-ink font-medium" : "fill-tinted",
          ]}>{s.name}</text
        >
        <line x1={x(s.mix)} x2={x(s.paid)} y1={y} y2={y} stroke={color} stroke-width="2" />
        <circle
          cx={x(s.mix)}
          cy={y}
          r="4"
          fill={ink.surface}
          stroke={ink.secondary}
          stroke-width="1.5"
        />
        <circle cx={x(s.paid)} cy={y} r="5" fill={color} stroke={ink.surface} stroke-width="2" />
        <text
          x={width - 4}
          {y}
          dy="0.32em"
          text-anchor="end"
          class="fill-ink text-[12px] tabular-nums">{formatChange(s.premium)}</text
        >
      {/each}

      <rect
        x={0}
        y={pad.top}
        {width}
        height={premium.sectors.length * ROW}
        fill="transparent"
        role="presentation"
        onpointermove={point}
        onpointerleave={() => (pointed = "")}
      />
    </svg>

    {#if hovered}
      <Tip
        top={tipFlip ? undefined : rowY(at) + ROW / 2 + 4}
        bottom={tipFlip ? height - rowY(at) + ROW / 2 + 4 : undefined}
        left={x(Math.max(hovered.mix, hovered.paid)) > (pad.left + width) / 2
          ? Math.min(pad.left + 8, Math.max(0, width - 256))
          : Math.max(0, width - pad.right - 256)}
      >
        <p class="font-semibold">{hovered.name}</p>
        <p class="text-secondary">
          {formatJobs(hovered.jobs)} jobs in {hovered.occupations} occupations
        </p>
        <dl class="mt-1 grid grid-cols-[1fr_auto] gap-x-3 tabular-nums">
          <dt class="text-secondary">Its occupations nationally</dt>
          <dd class="text-right">{formatDollars(hovered.mix)}</dd>
          <dt class="text-secondary">What it pays them</dt>
          <dd class="text-right">{formatDollars(hovered.paid)}</dd>
          <dt class="text-secondary">Premium, same occupation</dt>
          <dd class="text-right font-semibold">{formatChange(hovered.premium)}</dd>
        </dl>
        <p class="mt-1.5 text-secondary">
          {formatPercent(hovered.above)} of its jobs are paid above their occupation's national median.
        </p>
      </Tip>
    {/if}
  {/if}
</div>
