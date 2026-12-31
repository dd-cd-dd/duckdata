<script lang="ts">
  import { ink, labelInk } from "../../../palette";
  import { formatCompact, formatCount, formatPercent, formatTick } from "../format";
  import Tip from "../Tip.svelte";
  import { beside, FOCUS, pointing, type Fact } from "../ui";
  import type { Column, Measure } from "./model";

  // The mosaic: one column per year as wide as the year's total, cut top to bottom into the groups
  // of the split, so area is records (or lenders) everywhere.
  let { columns, measure }: { columns: readonly Column[]; measure: Measure } = $props();

  /** The top holds the totals, the bottom the years; columns stand GAP apart. */
  const [TOP, BOTTOM, SIDE, GAP] = [22, 24, 2, 3];
  /** Blocks and their figures slide to their new places when the split or the measure changes. */
  const SLIDE =
    "motion-safe:transition-[x,y,width,height,transform] motion-safe:duration-600 motion-safe:ease-out";

  let width = $state(0);
  const height = $derived(width >= 640 ? 440 : 380);
  const laid = $derived.by(() => {
    const total = columns.reduce((sum, c) => sum + c[measure], 0);
    const room = width - 2 * SIDE - GAP * (columns.length - 1);
    let right = SIDE;
    return columns.map((column) => {
      const x = right;
      const w = (column[measure] / total) * room;
      right += w + GAP;
      let bottom = TOP;
      const blocks = column.blocks.map((block) => {
        const y = bottom;
        const share = block[measure] / column[measure];
        // Blocks stand 1 px apart.
        bottom += share * (height - TOP - BOTTOM + 1);
        return { ...block, share, y, h: Math.max(0, bottom - y - 1) };
      });
      return { ...column, x, w, blocks };
    });
  });
  /** Too narrow for a full total and year over and under each column: both are cut to two figures. */
  const crowded = $derived(laid.some((c) => c.w < 40));

  /** The column and block under the pointer or picked by the keyboard. */
  let at = $state.raw<{ readonly i: number; readonly j: number }>();
  /** What the reader is on: the picked block, else the latest year's top one. */
  const here = $derived(at ?? { i: columns.length - 1, j: 0 });
  const column = $derived(laid[here.i]);
  const block = $derived(column?.blocks[here.j]);
  const title = $derived(column && block ? `${block.group.label}, ${String(column.year)}` : "");
  const facts = $derived.by((): readonly Fact[] => {
    if (column === undefined || block === undefined) return [];
    const records = {
      label: "Records",
      value: formatCompact(block.records),
      aside: formatPercent(block.records / column.records),
      strong: measure === "records",
    };
    if (block.lenders === 0) return [records];
    return [
      records,
      {
        label: "Lenders",
        value: formatCount(block.lenders),
        aside: formatPercent(block.lenders / column.lenders),
        strong: measure === "lenders",
      },
      { label: "Records per lender", value: formatCompact(block.records / block.lenders) },
    ];
  });

  /** Years, then groups, each key moves by. */
  const STEPS: Readonly<Record<string, readonly [number, number]>> = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
    Home: [-Infinity, 0],
    End: [Infinity, 0],
  };
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step === undefined || column === undefined) return;
    e.preventDefault();
    const within = (n: number, length: number) => Math.min(length - 1, Math.max(0, n));
    // The first key press picks the latest year's top block.
    at =
      at === undefined
        ? here
        : {
            i: within(at.i + step[0], laid.length),
            j: within(at.j + step[1], column.blocks.length),
          };
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Year and group; left and right arrows step a year, up and down a group"
      aria-valuemin={0}
      aria-valuemax={laid.length * (column?.blocks.length ?? 0) - 1}
      aria-valuenow={here.i * (column?.blocks.length ?? 0) + here.j}
      aria-valuetext="{title}: {facts
        .map((f) => `${f.label} ${f.value}${f.aside === undefined ? '' : ` (${f.aside})`}`)
        .join('; ')}"
      class={FOCUS}
      {onkeydown}
      {...pointing(() => (at = undefined))}
    >
      {#each laid as c, i (c.year)}
        <!-- By place, not group, so that a change of split slides the blocks too. -->
        {#each c.blocks as b, j (j)}
          {@const pick = () => (at = { i, j })}
          <rect
            role="presentation"
            x={c.x}
            y={b.y}
            width={c.w}
            height={b.h}
            fill={b.group.colour}
            class={SLIDE}
            onpointerdown={pick}
            onpointermove={pick}
          />
          {#if b.h >= 16 && c.w >= 25}
            <text
              style:transform="translate({c.x + c.w / 2}px, {b.y + b.h / 2}px)"
              dy="0.32em"
              text-anchor="middle"
              class={["mark-label pointer-events-none tabular-nums", SLIDE]}
              fill={labelInk(b.group.colour)}>{formatPercent(b.share)}</text
            >
          {/if}
        {/each}
        <g
          style:transform="translate({c.x + c.w / 2}px)"
          text-anchor="middle"
          class={["tabular-nums", SLIDE]}
        >
          <text y={TOP - 6} font-weight="600" class="mark-label" fill={ink.primary}
            >{(crowded ? formatTick : measure === "lenders" ? formatCount : formatCompact)(
              c[measure],
            )}</text
          >
          <text y={height - BOTTOM + 16} class={["tick", at?.i === i && "fill-ink"]}
            >{crowded ? `’${String(c.year).slice(2)}` : c.year}</text
          >
        </g>
      {/each}
      {#if at && column && block}
        <rect
          x={column.x + 1}
          y={block.y + 1}
          width={Math.max(0, column.w - 2)}
          height={Math.max(0, block.h - 2)}
          fill="none"
          stroke={labelInk(block.group.colour)}
          stroke-width="2"
          class="pointer-events-none"
        />
      {/if}
    </svg>
    {#if at && column && block}
      <Tip
        {...beside(column.x + column.w / 2, width, column.w / 2 + 8)}
        top={Math.min(block.y + 4, height - 150)}
        {title}
        sub={block.group.gloss}
        {facts}
      />
    {/if}
  {/if}
</div>
