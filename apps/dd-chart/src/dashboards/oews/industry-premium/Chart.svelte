<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import {
    formatChange,
    formatDollars,
    formatJobs,
    formatK,
    formatPercent,
    textWidth,
  } from "../format";
  import Tip from "../Tip.svelte";
  import { premiumColor, type Premium } from "./load";

  let { premium, pointed = $bindable("") }: { premium: Premium; pointed: string } = $props();

  let width = $state(0);
  const narrow = $derived(width < 760);
  const ROW = 26;
  // The row labels' column fits the longest name; on a wide screen it is as wide as the strips'
  // below, so the two plots line up.
  const labels = $derived(
    Math.ceil(Math.max(...premium.sectors.map((s) => textWidth(s.name, TEXT.tick, 600)))),
  );
  const pad = $derived({ top: 24, right: 48, bottom: 44, left: narrow ? labels + 16 : 236 });
  const height = $derived(pad.top + premium.sectors.length * ROW + pad.bottom);
  const rowY = (i: number): number => pad.top + i * ROW + ROW / 2;

  const pays = $derived(premium.sectors.flatMap((s) => [s.mix, s.paid]));
  const x = $derived(
    scaleLog()
      .domain([Math.min(...pays) * 0.94, Math.max(...pays) * 1.06])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    (width - pad.left - pad.right < 250 ? [40, 80] : [40, 60, 80, 100, 120])
      .map((k) => k * 1000)
      .filter((t) => x(t) >= pad.left && x(t) <= width - pad.right),
  );

  const at = $derived(premium.sectors.findIndex((s) => s.code === pointed));
  const hovered = $derived(premium.sectors[at]);
  // The sector picked in this chart: one picked in the strips or the table is marked, with no tooltip.
  let picked = $state("");

  function pick(i: number) {
    pointed = picked = premium.sectors[i]?.code ?? "";
  }

  function key(e: KeyboardEvent) {
    const last = premium.sectors.length - 1;
    if (e.key === "ArrowUp") pick(Math.max(0, at - 1));
    else if (e.key === "ArrowDown") pick(Math.min(last, at + 1));
    else if (e.key === "Home") pick(0);
    else if (e.key === "End") pick(last);
    else if (e.key === "Escape") pick(-1);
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
  onblur={() => {
    // Not when a tap in the strips, which takes the focus, has just pointed at another sector.
    if (picked === pointed) pick(-1);
  }}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <!-- The green and blue are about as light as a dark figure, so the marks are on white. -->
      <rect
        class="on-white"
        x={pad.left}
        y={pad.top}
        width={Math.max(0, width - pad.right - pad.left)}
        height={height - pad.bottom - pad.top}
        fill={ink.surface}
      />
      {#each ticks as t (t)}
        <line
          class="on-white"
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={ink.hairline}
        />
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatK(t)}</text
        >
      {/each}
      <text x={width - 4} y="12" text-anchor="end" class="axis-title">Premium</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Typical annual pay (log scale)</text
      >

      {#each premium.sectors as s, i (s.code)}
        {@const y = rowY(i)}
        {@const color = premiumColor(s.premium)}
        <g
          role="presentation"
          onpointerenter={() => {
            pick(i);
          }}
          onpointerleave={(e) => {
            if (e.pointerType === "mouse") pick(-1);
          }}
        >
          <!-- The picked row's wash, mixed for the figure and again for the field on it. -->
          {#each [{ on: "", from: 0, to: width }, { on: "on-white", from: pad.left, to: width - pad.right }] as { on, from, to } (on)}
            <rect
              class={on}
              x={from}
              y={y - ROW / 2}
              width={Math.max(0, to - from)}
              height={ROW}
              fill={i === at ? ink.wash : "transparent"}
            />
          {/each}
          <text
            x={pad.left - 12}
            {y}
            dy="0.32em"
            text-anchor="end"
            class={["tick", i === at && "fill-ink font-semibold"]}>{s.name}</text
          >
          <g class="on-white">
            <line x1={x(s.mix)} x2={x(s.paid)} y1={y} y2={y} stroke={color} stroke-width="2" />
            <circle
              cx={x(s.mix)}
              cy={y}
              r="4"
              fill={ink.hollow}
              stroke={ink.primary}
              stroke-width="1.5"
            />
            <circle cx={x(s.paid)} cy={y} r="5" fill={color} />
          </g>
          <text
            x={width - 4}
            {y}
            dy="0.32em"
            text-anchor="end"
            class="mark-label fill-ink tabular-nums">{formatChange(s.premium)}</text
          >
        </g>
      {/each}
    </svg>

    {#if hovered && picked === pointed}
      <Tip
        top={tipFlip ? undefined : rowY(at) + ROW / 2 + 4}
        bottom={tipFlip ? height - rowY(at) + ROW / 2 + 4 : undefined}
        left={x(Math.max(hovered.mix, hovered.paid)) > (pad.left + width) / 2
          ? pad.left + 8
          : width - pad.right - 256}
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
          {formatPercent(hovered.above)} of its jobs are in occupations it pays above their national median.
        </p>
      </Tip>
    {/if}
  {/if}
</div>
