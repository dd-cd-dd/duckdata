<script lang="ts">
  import { untrack } from "svelte";
  import { cubicOut } from "svelte/easing";
  import { Tween } from "svelte/motion";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, type Fact } from "../ui";
  import {
    columnKey,
    EMPTY,
    interpolate,
    layout,
    type Box,
    type Layout,
    type Pad,
    type Placed,
  } from "./mosaic";
  import { THRESHOLD, type Column, type Measure, type Split } from "./model";

  // The mosaic: one column per year as wide as the year's total, cut top to bottom into the groups
  // of the split, so area is records (or lenders) everywhere. Switching the split or the measure
  // moves every block from where it is to where it goes.
  let { columns, split, measure }: { columns: readonly Column[]; split: Split; measure: Measure } =
    $props();

  let width = $state(0);
  const wide = $derived(width >= 640);
  const height = $derived(wide ? 440 : 380);
  /** True when the area counts lenders: the action split always counts records. */
  const lenderArea = $derived(split !== "action" && measure === "lenders");
  /** The threshold bracket is drawn where the view shows what the threshold changed. */
  const bracketed = $derived(split === "size" || lenderArea);
  // The top holds the totals (narrow, a second row for those that drop a line), and above them
  // the bracket where it is drawn; the bottom the years.
  const pad = $derived<Pad>({
    top: bracketed ? 52 : wide ? 22 : 36,
    right: 2,
    bottom: wide ? 24 : 32,
    left: 2,
  });

  // Motion. `target` is where the blocks go, `from` where they were when the columns last changed,
  // and the tween's progress is how far along. A change of width alone just snaps.
  const tween = new Tween(0, {
    duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 600,
    easing: cubicOut,
  });
  let target = $state.raw<Layout>(EMPTY);
  let from = $state.raw<ReadonlyMap<string, Box>>(EMPTY.boxes);
  let lastColumns: readonly Column[] | undefined;
  const settled = $derived(tween.current === 1);
  const shown = $derived(settled ? target.boxes : interpolate(from, target.boxes, tween.current));

  $effect.pre(() => {
    const next = layout(columns, width, height, pad);
    untrack(() => {
      if (columns !== lastColumns || target.boxes.size === 0) {
        from = interpolate(from, target.boxes, tween.current);
        void tween.set(0, { duration: 0 });
        void tween.set(1);
      }
      lastColumns = columns;
      target = next;
    });
  });

  // The block under the pointer or picked by the keyboard, held by key and looked up in the
  // current layout, so a block that has gone from the layout is not held.
  let at = $state<string>();
  const rows = $derived(target.placed);
  const pointed = $derived(rows.find((p) => p.block.key === at));
  /** What the reader is on: the pointed block, else the last year's top block. */
  const current = $derived(
    pointed ?? rows.find((p) => p.column.year === target.columns.at(-1)?.column.year),
  );

  // Arrows step a year (keeping the group) or a group (keeping the year); the first key press
  // picks the latest year's top block.
  function onkeydown(e: KeyboardEvent) {
    const years = target.columns.map((c) => c.column.year);
    const i = years.indexOf(pointed?.column.year ?? -1);
    const inYear = (year: number | undefined) => rows.filter((p) => p.column.year === year);
    const sameGroup = (year: number | undefined) =>
      inYear(year).find((p) => p.block.group.key === pointed?.block.group.key) ?? inYear(year)[0];
    const mine = inYear(pointed?.column.year);
    const j = mine.findIndex((p) => p === pointed);
    let next: Placed | undefined;
    switch (e.key) {
      case "ArrowLeft":
        next = sameGroup(years[Math.max(0, i - 1)]);
        break;
      case "ArrowRight":
        next = sameGroup(years[Math.min(years.length - 1, i + 1)]);
        break;
      case "ArrowUp":
        next = mine[Math.max(0, j - 1)];
        break;
      case "ArrowDown":
        next = mine[Math.min(mine.length - 1, j + 1)];
        break;
      case "Home":
        next = sameGroup(years[0]);
        break;
      case "End":
        next = sameGroup(years.at(-1));
        break;
      default:
        return;
    }
    e.preventDefault();
    next = pointed === undefined ? current : next;
    if (next !== undefined) at = next.block.key;
  }

  // Labels: when the columns are too narrow for a total or a year beside its neighbours', every
  // other one drops a line.
  const narrowest = $derived(Math.min(...target.columns.map((c) => c.box.w), Infinity));
  const crowded = $derived(narrowest < 40);
  const plotBottom = $derived(height - pad.bottom);

  // The threshold bracket spans the 2020 to 2022 columns, when the view shows what it changed.
  const bracket = $derived.by(() => {
    if (!settled || !bracketed) return undefined;
    const [a, b] = [THRESHOLD.from, THRESHOLD.to].map((y) => target.boxes.get(columnKey(y)));
    return a === undefined || b === undefined ? undefined : { x1: a.x, x2: b.x + b.w };
  });

  /** A figure for the measure: "13.5M" records or "4,782" lenders. */
  const figure = (column: Column): string =>
    lenderArea && column.lenders !== undefined
      ? formatCount(column.lenders)
      : formatCompact(column.records);

  function facts(p: Placed): readonly Fact[] {
    const { block, column } = p;
    const byRecords = !lenderArea;
    const out: Fact[] = [
      {
        label: "Records",
        value: `${formatCompact(block.records)} (${formatPercent(block.records / column.records)})`,
        strong: byRecords,
      },
    ];
    if (block.lenders !== undefined && column.lenders !== undefined) {
      out.push({
        label: "Lenders",
        value: `${formatCount(block.lenders)} (${formatPercent(block.lenders / column.lenders)})`,
        strong: !byRecords,
      });
      if (block.lenders > 0)
        out.push({
          label: "Records per lender",
          value: formatCompact(Math.round(block.records / block.lenders)),
        });
    }
    return out;
  }

  const valueText = $derived.by(() => {
    if (current === undefined) return "";
    const { block, column } = current;
    const records = `${formatCompact(block.records)} records, ${formatPercent(block.records / column.records)} of the year's`;
    const lenders =
      block.lenders !== undefined && column.lenders !== undefined
        ? `; ${formatCount(block.lenders)} lenders, ${formatPercent(block.lenders / column.lenders)}`
        : "";
    return `${block.group.label}, ${String(column.year)}: ${records}${lenders}`;
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Year and group: records by year, cut by the chosen split; left and right arrows step a year, up and down a group"
      aria-valuemin={0}
      aria-valuemax={Math.max(0, rows.length - 1)}
      aria-valuenow={Math.max(0, current === undefined ? 0 : rows.indexOf(current))}
      aria-valuetext={valueText}
      class={FOCUS}
      {onkeydown}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
    >
      {#each rows as p (p.block.key)}
        {@const b = shown.get(p.block.key)}
        {#if b}
          <rect
            role="presentation"
            x={b.x}
            y={b.y}
            width={b.w}
            height={b.h}
            fill={p.block.group.fill}
            onpointerenter={() => (at = p.block.key)}
            onpointermove={() => (at = p.block.key)}
          />
          {#if settled && b.h >= 16 && b.w >= 34}
            <text
              x={b.x + b.w / 2}
              y={b.y + b.h / 2}
              dy="0.32em"
              text-anchor="middle"
              font-size="11"
              class="pointer-events-none tabular-nums"
              fill={p.block.group.text}>{formatPercent(p.block.share)}</text
            >
          {/if}
        {/if}
      {/each}
      <!-- An outline round each year, as some bands are nearly as light as the page. It moves across
           with its blocks, but keeps its full height while they grow into it. -->
      {#each target.columns as c (c.key)}
        {@const b = shown.get(c.key) ?? c.box}
        <rect
          x={b.x}
          y={c.box.y}
          width={b.w}
          height={c.box.h}
          fill="none"
          stroke={ink.primary}
          class="pointer-events-none"
        />
      {/each}
      {#if pointed}
        {@const b = shown.get(pointed.block.key)}
        {#if b}
          <rect
            x={b.x + 1}
            y={b.y + 1}
            width={Math.max(0, b.w - 2)}
            height={Math.max(0, b.h - 2)}
            fill="none"
            stroke={pointed.block.group.text}
            stroke-width="2"
            class="pointer-events-none"
          />
        {/if}
      {/if}
      {#each target.columns as c, i (c.key)}
        {@const b = shown.get(c.key) ?? c.box}
        {@const mid = Math.min(width - 18, Math.max(18, b.x + b.w / 2))}
        {@const drop = crowded && i % 2 === 1}
        {#if settled}
          <text
            x={mid}
            y={pad.top - (drop ? 20 : 6)}
            text-anchor="middle"
            font-size="11"
            font-weight="600"
            class="tabular-nums"
            fill={ink.primary}>{figure(c.column)}</text
          >
        {/if}
        <text
          x={mid}
          y={plotBottom + (drop ? 28 : 15)}
          text-anchor="middle"
          font-size="12"
          fill={pointed?.column === c.column ? ink.primary : ink.secondary}>{c.column.year}</text
        >
      {/each}
      {#if bracket}
        <g>
          <title>{THRESHOLD.gloss}</title>
          <rect
            x={bracket.x1}
            y={0}
            width={bracket.x2 - bracket.x1}
            height={24}
            fill="transparent"
          />
          <path
            d="M{bracket.x1 + 1},22 V17 H{bracket.x2 - 1} V22"
            fill="none"
            stroke={ink.secondary}
          />
          <text
            x={(bracket.x1 + bracket.x2) / 2}
            y={11}
            text-anchor="middle"
            font-size="11"
            fill={ink.secondary}>{THRESHOLD.label}</text
          >
        </g>
      {/if}
    </svg>
    {#if pointed}
      <Tip
        {...beside(pointed.box.x + pointed.box.w / 2, width, pointed.box.w / 2 + 8)}
        top={Math.min(pointed.box.y + 4, height - 150)}
        title={`${pointed.block.group.label}, ${String(pointed.column.year)}`}
        sub={pointed.block.group.gloss}
        facts={facts(pointed)}
      />
    {/if}
  {/if}
</div>
