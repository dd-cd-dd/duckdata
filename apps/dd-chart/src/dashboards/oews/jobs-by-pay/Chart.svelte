<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import {
    formatCount,
    formatDollars,
    formatJobs,
    formatK,
    formatPercent,
    textWidth,
  } from "../format";
  import Tip from "../Tip.svelte";
  import type { Pay } from "./load";

  let { pay }: { pay: Pay } = $props();

  let width = $state(0);
  // One row per band, highest pay at the top; the open-ended first one sits apart above a gap.
  const ROW = 18;
  const BAR = 15;
  const BREAK = 8;
  const pad = { top: 24, right: 12, bottom: 44, left: 52 } as const;
  const height = $derived(pad.top + pay.bands.length * ROW + BREAK + pad.bottom);

  // Not niced: the longest bar runs the full width, so more of its blocks have room for a name.
  const most = $derived(Math.max(...pay.bands.map((b) => b.jobs)));
  const x = $derived(scaleLinear([0, most], [pad.left, width - pad.right]));

  // Each band's blocks, laid end to end; a block wide enough to see on its own is cut off from the
  // next by a 1px gap, so the many small occupations run together as their family's colour. The
  // first is at least 2px, so that no band with jobs looks empty.
  const rows = $derived(
    pay.bands.map((band, i) => {
      let sum = 0;
      const blocks = band.occupations.map((o, k) => {
        const x0 = x(sum);
        const x1 = x((sum += o.jobs));
        return { o, x0, x1, w: Math.max(k === 0 ? 2 : 0, x1 - x0 - (x1 - x0 >= 3 ? 1 : 0)) };
      });
      return { band, top: pad.top + i * ROW + (i > 0 ? BREAK : 0), blocks };
    }),
  );

  // What the pointer or keyboard is on: a band, and an occupation in it unless the band is empty.
  let at = $state<{ band: number; occupation: number }>();
  const row = $derived(at && rows[at.band]);
  const block = $derived(at && row?.blocks[at.occupation]);

  function point(e: PointerEvent) {
    const band = rows.findLastIndex((r) => e.offsetY >= r.top);
    const blocks = rows[band]?.blocks ?? [];
    // Past the bar's end the last block is picked, so a short bar is easy to read.
    const k = blocks.findIndex((b) => e.offsetX < b.x1);
    at = band < 0 ? undefined : { band, occupation: k < 0 ? blocks.length - 1 : k };
  }

  function key(e: KeyboardEvent) {
    const from = at ?? { band: pay.bands.findIndex((b) => b.jobs === most), occupation: 0 };
    const within = (i: number, length: number): number => Math.max(0, Math.min(length - 1, i));
    const toBand = (step: number) => ({
      band: within(from.band + step, rows.length),
      occupation: 0,
    });
    const toOccupation = (step: number) => ({
      band: from.band,
      occupation: within(from.occupation + step, rows[from.band]?.blocks.length ?? 0),
    });
    if (e.key === "ArrowUp") at = toBand(-1);
    else if (e.key === "ArrowDown") at = toBand(1);
    else if (e.key === "ArrowLeft") at = toOccupation(-1);
    else if (e.key === "ArrowRight") at = toOccupation(1);
    else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    row === undefined
      ? "Pay bands; up and down step bands, left and right step occupations"
      : `${row.band.label}: ${formatJobs(row.band.jobs)} jobs${block ? `; ${block.o.name}, ${formatJobs(block.o.jobs)} jobs, median ${formatDollars(block.o.median)}` : ""}`,
  );
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Jobs by the median pay of their occupation"
  aria-valuemin={0}
  aria-valuemax={rows.length - 1}
  aria-valuenow={at?.band ?? 0}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (at = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <text x="0" y="12" class="axis-title">Median annual pay</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Jobs</text
      >
      {#each x.ticks(width < 560 ? 3 : 6) as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatJobs(t)}</text
        >
      {/each}

      {#each rows as { band, top, blocks }, i (band.lo)}
        <!-- A label marks its band's lower edge, but the middle of the open-ended one. -->
        {#if i === 0 || i === rows.length - 1 || band.lo % 20_000 === 0}
          {@const y = top + (i === 0 ? ROW / 2 : ROW)}
          <text x={pad.left - 6} {y} dy="0.32em" text-anchor="end" class="tick"
            >{formatK(band.lo)}{i === 0 ? "+" : ""}</text
          >
          <line x1={pad.left - 3} x2={pad.left} y1={y} y2={y} stroke={ink.axis} />
        {/if}
        {#each blocks as { o, x0, w } (o.code)}
          <rect x={x0} y={top + (ROW - BAR) / 2} width={w} height={BAR} fill={o.family.color} />
          {#if textWidth(o.short, TEXT.markLabel) + 4 <= w}
            <text
              x={x0 + 3}
              y={top + ROW / 2}
              dy="0.34em"
              fill={palette.marker_color}
              class="mark-label">{o.short}</text
            >
          {/if}
        {/each}
      {/each}

      {#if row && block}
        <rect
          x={block.x0 - 1}
          y={row.top + (ROW - BAR) / 2 - 1}
          width={block.w + 2}
          height={BAR + 2}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}

      <rect
        {width}
        height={height - pad.bottom}
        fill="transparent"
        role="presentation"
        onpointerdown={point}
        onpointermove={point}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") at = undefined;
        }}
      />
    </svg>

    {#if row}
      {@const below = row.top + ROW + 4}
      {@const flip = below > height - 150}
      <Tip
        width={288}
        top={flip ? undefined : below}
        bottom={flip ? height - row.top + 4 : undefined}
        left={Math.max(pad.left, (block?.x0 ?? 0) - 20)}
      >
        {#if block}
          <p class="font-semibold">{block.o.name}</p>
          <p class="text-secondary">{block.o.family.label}</p>
          <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 tabular-nums">
            <dt class="text-secondary">Jobs</dt>
            <dd class="text-right font-semibold">{formatCount(block.o.jobs)}</dd>
            <dt class="text-secondary">Median pay</dt>
            <dd class="text-right font-semibold">{formatDollars(block.o.median)}</dd>
          </dl>
        {/if}
        <p class="mt-1.5 text-secondary">
          {row.band.label}: {formatJobs(row.band.jobs)} jobs ({formatPercent(
            row.band.jobs / pay.all.jobs,
          )}) in
          {row.blocks.length}
          {row.blocks.length === 1 ? "occupation" : "occupations"}
        </p>
      </Tip>
    {/if}
  {/if}
</div>
