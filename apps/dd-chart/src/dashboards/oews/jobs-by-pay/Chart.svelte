<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    formatCount,
    formatDollars,
    formatJobs,
    formatK,
    formatPercent,
    textWidth,
  } from "../format";
  import Tip from "../Tip.svelte";
  import { BAND, TAIL, bandLabel, type Band, type Block, type Pay } from "./load";

  let { pay }: { pay: Pay } = $props();

  let width = $state(0);
  // One row per $5k band, highest pay at the top; the open-ended last band sits apart below a gap.
  const ROW = 17;
  const BAR = 13;
  const BREAK = 8;
  const pad = { top: 4, right: 12, bottom: 26, left: 52 } as const;
  const height = $derived(pad.top + pay.bands.length * ROW + BREAK + pad.bottom);
  const rowTop = (i: number): number =>
    pad.top + i * ROW + ((pay.bands[i]?.hi ?? 0) === Infinity ? BREAK : 0);

  // Not niced: the longest bar runs the full width, so the bottom rows have room to name their
  // blocks on a narrow screen.
  const x = $derived(
    scaleLinear()
      .domain([0, Math.max(...pay.bands.map((b) => b.jobs))])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const xTicks = $derived(x.ticks(width < 560 ? 3 : 6));

  // Each band's blocks, laid end to end; a block wide enough to see on its own is cut off from the
  // next by a 1px gap, so the many small occupations run together as their family's colour. A
  // block names itself when its name fits inside; a band's largest occupation with a million jobs
  // or more that does not fit is named just past the bar's end instead.
  const NAMED_AT_END = 1_000_000;
  interface Placed {
    readonly o: Block;
    readonly x0: number;
    readonly x1: number;
    readonly label: boolean;
  }
  const rows = $derived(
    pay.bands.map((band, i) => {
      let at = 0;
      const blocks = band.occupations.map((o): Placed => {
        const [x0, x1] = [x(at), x(at + o.jobs)];
        at += o.jobs;
        return { o, x0, x1, label: textWidth(o.short, 10) + 4 <= x1 - x0 - 1 };
      });
      const largest = blocks.reduce<Placed | undefined>(
        (a, b) => (a === undefined || b.o.jobs > a.o.jobs ? b : a),
        undefined,
      );
      const end = x(band.jobs) + 5;
      const named =
        largest !== undefined &&
        !largest.label &&
        largest.o.jobs >= NAMED_AT_END &&
        end + textWidth(largest.o.short, 10) <= width - pad.right
          ? largest
          : undefined;
      return { band, i, top: rowTop(i) + (ROW - BAR) / 2, blocks, named, end };
    }),
  );
  const gapAfter = (b: Placed): number => (b.x1 - b.x0 >= 3 ? 1 : 0);

  // The all-occupations median falls inside one band; its line crosses that row in proportion.
  const medianY = $derived.by(() => {
    const i = pay.bands.findIndex((b) => pay.all.median >= b.lo && pay.all.median < b.hi);
    const band = pay.bands[i];
    return band ? rowTop(i) + (1 - (pay.all.median - band.lo) / BAND) * ROW : pad.top;
  });
  const below = $derived(
    pay.occupations.filter((o) => o.median < pay.all.median).reduce((sum, o) => sum + o.jobs, 0),
  );

  // What the pointer or keyboard is on: a band, and an occupation in it when on a block.
  let at = $state<{ band: number; occupation: number }>();
  const band = $derived<Band | undefined>(at && pay.bands[at.band]);
  const hovered = $derived<Block | undefined>(
    at && band ? band.occupations[at.occupation] : undefined,
  );
  const hoveredBlock = $derived(
    at === undefined ? undefined : rows[at.band]?.blocks[at.occupation],
  );

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const i = rows.findIndex((r) => py >= rowTop(r.i) && py < rowTop(r.i) + ROW);
    const row = rows[i];
    if (row === undefined) {
      at = undefined;
      return;
    }
    // Past the bar's end the occupation named there is picked, else the last block, so a short
    // bar is easy to read.
    const k = row.blocks.findIndex((b) => px < b.x1);
    const past = row.named === undefined ? row.blocks.length - 1 : row.blocks.indexOf(row.named);
    at = { band: i, occupation: k < 0 ? past : k };
  }

  function key(e: KeyboardEvent) {
    const cur = at ?? {
      band: pay.bands.findIndex((b) => b.jobs === Math.max(...pay.bands.map((c) => c.jobs))),
      occupation: 0,
    };
    const last = (i: number): number => Math.max(0, (pay.bands[i]?.occupations.length ?? 1) - 1);
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      const next = Math.min(
        pay.bands.length - 1,
        Math.max(0, cur.band + (e.key === "ArrowUp" ? -1 : 1)),
      );
      at = { band: next, occupation: 0 };
    } else if (e.key === "ArrowLeft" || e.key === "ArrowRight")
      at = {
        band: cur.band,
        occupation: Math.min(
          last(cur.band),
          Math.max(0, cur.occupation + (e.key === "ArrowLeft" ? -1 : 1)),
        ),
      };
    else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    band === undefined
      ? "Pay bands; up and down step bands, left and right step occupations"
      : `${bandLabel(band)}: ${formatJobs(band.jobs)} jobs${hovered ? `; ${hovered.name}, ${formatJobs(hovered.jobs)} jobs, median ${formatDollars(hovered.median)}` : ""}`,
  );
  const tipTop = $derived(at === undefined ? 0 : rowTop(at.band) + ROW + 4);
  const tipFlip = $derived(at !== undefined && tipTop > height - 150);
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Jobs by the median pay of their occupation"
  aria-valuemin={0}
  aria-valuemax={pay.bands.length - 1}
  aria-valuenow={at?.band ?? 0}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (at = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each xTicks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={x(t)}
          y={height - pad.bottom + 16}
          text-anchor={t === 0 ? "start" : "middle"}
          class="fill-secondary text-[11px] tabular-nums">{t === 0 ? "0 jobs" : formatJobs(t)}</text
        >
      {/each}

      {#each rows as r (r.band.lo)}
        {@const top = rowTop(r.i)}
        {#if r.band.hi === Infinity}
          <text
            x={pad.left - 6}
            y={top + ROW / 2}
            dy="0.32em"
            text-anchor="end"
            class="fill-secondary text-[11px] tabular-nums">{formatK(TAIL)}+</text
          >
        {:else if r.band.lo % 10_000 === 0}
          <text
            x={pad.left - 6}
            y={top + ROW}
            dy="0.32em"
            text-anchor="end"
            class="fill-secondary text-[11px] tabular-nums">{formatK(r.band.lo)}</text
          >
          <line x1={pad.left - 3} x2={pad.left} y1={top + ROW} y2={top + ROW} stroke={ink.axis} />
        {/if}
        {#each r.blocks as b (b.o.code)}
          {#if b.x1 - b.x0 - gapAfter(b) > 0.3}
            <rect
              x={b.x0}
              y={r.top}
              width={b.x1 - b.x0 - gapAfter(b)}
              height={BAR}
              fill={b.o.family.color}
            />
          {/if}
          {#if b.label}
            <text
              x={b.x0 + 3}
              y={r.top + BAR / 2}
              dy="0.34em"
              fill={b.o.family.text}
              class="pointer-events-none text-[10px]">{b.o.short}</text
            >
          {/if}
        {/each}
        <!-- One outline for the bar, as its palest families hardly show on the page. -->
        {#if r.band.jobs > 0}
          <rect
            x={pad.left}
            y={r.top}
            width={x(r.band.jobs) - pad.left}
            height={BAR}
            fill="none"
            stroke={ink.primary}
            stroke-width="0.75"
          />
        {/if}
        {#if r.named}
          <text
            x={r.end}
            y={r.top + BAR / 2}
            dy="0.34em"
            class="pointer-events-none fill-tinted text-[10px]">{r.named.o.short}</text
          >
        {/if}
      {/each}

      <line
        x1={pad.left - 3}
        x2={width - pad.right}
        y1={medianY}
        y2={medianY}
        stroke={ink.primary}
      />
      <text
        x={width - pad.right}
        y={medianY - 5}
        text-anchor="end"
        class="fill-ink stroke-page stroke-[3px] text-[11px] [paint-order:stroke]"
        >Median of all jobs, {formatDollars(pay.all.median)}: {formatPercent(below / pay.all.jobs)} of
        jobs are in occupations paid less</text
      >

      {#if hoveredBlock && at}
        <rect
          x={hoveredBlock.x0 - 1}
          y={(rows[at.band]?.top ?? 0) - 1}
          width={Math.max(2, hoveredBlock.x1 - hoveredBlock.x0 - gapAfter(hoveredBlock) + 2)}
          height={BAR + 2}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}

      <rect
        x={0}
        y={0}
        {width}
        height={height - pad.bottom}
        fill="transparent"
        role="presentation"
        onpointermove={point}
        onpointerleave={() => (at = undefined)}
      />
    </svg>

    {#if band && at}
      <Tip
        width={288}
        top={tipFlip ? undefined : tipTop}
        bottom={tipFlip ? height - rowTop(at.band) + 4 : undefined}
        left={Math.min(
          Math.max(pad.left, (hoveredBlock?.x0 ?? pad.left) - 20),
          Math.max(0, width - 288),
        )}
      >
        {#if hovered}
          <p class="font-semibold">{hovered.name}</p>
          <p class="text-secondary">{hovered.family.label}</p>
          <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 tabular-nums">
            <dt class="text-secondary">Jobs</dt>
            <dd class="text-right font-semibold">{formatCount(hovered.jobs)}</dd>
            <dt class="text-secondary">Median pay</dt>
            <dd class="text-right font-semibold">{formatDollars(hovered.median)}</dd>
          </dl>
        {/if}
        <p class="mt-1.5 text-secondary">
          {bandLabel(band)}: {formatJobs(band.jobs)} jobs ({formatPercent(
            band.jobs / pay.all.jobs,
          )}) in
          {band.occupations.length}
          {band.occupations.length === 1 ? "occupation" : "occupations"}
        </p>
      </Tip>
    {/if}
  {/if}
</div>
