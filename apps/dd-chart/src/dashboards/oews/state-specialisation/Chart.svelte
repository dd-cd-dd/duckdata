<script lang="ts">
  import { change } from "../../../palette";
  import { formatCount, formatPercent, formatTimes } from "../format";
  import Tip from "../Tip.svelte";
  import { FLOOR, type Grid } from "./load";

  let { grid }: { grid: Grid } = $props();

  /**
   * Colour is log2 of the location quotient, so the scale is clearest at half and double the
   * national share. It is clamped at a third and triple: past that DC (legal 7.1×, farming 0.06×)
   * is nearly alone.
   */
  const CLAMP = Math.log2(3);
  const fill = (lq: number): string => change(Math.max(-CLAMP, Math.min(CLAMP, Math.log2(lq))));
  const STOPS = Array.from({ length: 21 }, (_, i) => change((i / 10 - 1) * CLAMP));

  let width = $state(0);
  /** The signature column needs room; below this it lives in the tooltip only. */
  const wide = $derived(width >= 1000);
  /** A phone: the key sits above the grid, and the names' column is as narrow as they allow. */
  const narrow = $derived(width < 560);

  let box = $state<HTMLElement>();
  /** The cell pointed at, and where its tooltip goes. */
  let active = $state.raw<{
    readonly row: number;
    readonly col: number;
    readonly left: number;
    readonly top?: number;
    readonly bottom?: number;
  }>();
  const place = $derived(active && grid.states[active.row]);
  const cell = $derived(active && place?.cells[active.col]);

  /** Point at a cell, with the tooltip below it, or above it near the chart's foot. */
  function point(row: number, col: number, scroll = false) {
    const el = box?.querySelector(`[data-cell="${String(row)}-${String(col)}"]`);
    if (!box || !el) return;
    if (scroll) el.scrollIntoView({ block: "nearest" });
    const b = box.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const at = { row, col, left: r.right - b.left + 4 };
    active =
      b.bottom - r.bottom > 160
        ? { ...at, top: r.bottom - b.top + 4 }
        : { ...at, bottom: b.bottom - r.top + 4 };
  }

  function onkeydown(e: KeyboardEvent) {
    const move: Readonly<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    const step = move[e.key];
    if (step) {
      e.preventDefault();
      const row = active ? Math.min(grid.states.length - 1, Math.max(0, active.row + step[0])) : 0;
      const col = active ? Math.min(grid.groups.length - 1, Math.max(0, active.col + step[1])) : 0;
      point(row, col, true);
    } else if (e.key === "Escape") active = undefined;
  }
</script>

{#snippet key()}
  <p class="axis-title mb-1 leading-tight">Share of jobs against the nation's</p>
  <div
    class="h-3 w-full max-w-32"
    style:background="linear-gradient(to right, {STOPS.join(', ')})"
    aria-hidden="true"
  ></div>
  <div class="tick flex max-w-32 justify-between">
    <span>≤⅓×</span><span>1×</span><span>≥3×</span>
  </div>
{/snippet}

{#if narrow}
  <div class="font-chart">{@render key()}</div>
{/if}
<div
  bind:this={box}
  bind:clientWidth={width}
  class="font-chart relative grid gap-x-[2px] outline-offset-4"
  style:grid-template-columns="{narrow ? '5.5rem' : '8.5rem'} repeat({grid.groups.length}, minmax(0,
  1.75rem)) {wide ? 'minmax(0, 1fr)' : ''}"
  role="grid"
  tabindex="0"
  aria-label="Location quotient of each major occupation group in each state; arrow keys move between cells"
  aria-rowcount={grid.states.length + 1}
  {onkeydown}
  onpointerleave={(e) => {
    // A tapped cell keeps its tooltip until a tap elsewhere takes the focus.
    if (e.pointerType === "mouse") active = undefined;
  }}
  onfocusout={(e) => {
    if (!(e.relatedTarget instanceof Node && box?.contains(e.relatedTarget))) active = undefined;
  }}
>
  <div role="row" class="contents">
    <div role="columnheader" class="flex flex-col justify-end pr-2 pb-2">
      {#if !narrow}
        {@render key()}
      {/if}
    </div>
    {#each grid.groups as group, col (group)}
      <div role="columnheader" class="relative h-32">
        <span
          class={[
            "tick absolute bottom-1.5 left-1/2 -translate-x-1/2 rotate-180 whitespace-nowrap [writing-mode:vertical-rl]",
            active?.col === col && "font-semibold text-ink",
          ]}>{group}</span
        >
      </div>
    {/each}
    {#if wide}
      <div role="columnheader" class="axis-title flex items-end pb-1.5 pl-3 leading-tight">
        Most concentrated occupation with {formatCount(FLOOR)}+ jobs
      </div>
    {/if}
  </div>
  {#each grid.states as s, row (s.name)}
    {@const here = active?.row === row}
    {@const block = grid.blocks.find((b) => b.from === row)}
    {#if block}
      {@const line = row + grid.blocks.indexOf(block) + 3}
      <p
        class={[
          "tick col-span-full truncate leading-4",
          row === 0 ? "" : block.heading === "" ? "mt-4" : "mt-2.5",
        ]}
      >
        {block.heading}
      </p>
      <!-- A white field behind the block's cells: absolute, so it takes its grid area but no cell. -->
      <div
        class="on-white absolute -inset-x-0.5 top-0 -bottom-0.5"
        style:grid-area="{line} / 2 / {line + block.to - block.from} / {grid.groups.length + 2}"
        aria-hidden="true"
      ></div>
    {/if}
    <div role="row" class="contents">
      <div
        role="rowheader"
        class={["tick mt-[2px] truncate pr-1 leading-[15px] text-ink", here && "font-semibold"]}
        title={s.name}
      >
        {narrow && s.name === "District of Columbia" ? "DC" : s.name}
      </div>
      {#each s.cells as c, col (col)}
        <div
          role="gridcell"
          tabindex="-1"
          data-cell="{row}-{col}"
          class={[
            "relative mt-[2px] h-[15px] scroll-my-40 rounded-[2px]",
            here && active?.col === col && "outline-2 outline-black",
          ]}
          style:background={c ? fill(c.lq) : "var(--ink-track)"}
          onpointerenter={() => {
            point(row, col);
          }}
        ></div>
      {/each}
      {#if wide}
        {@const sig = s.signature}
        <div
          role="gridcell"
          tabindex="-1"
          class="mark-label mt-[2px] flex min-w-0 items-baseline gap-2 pl-3 leading-[15px]"
          title={sig && `${sig.name}: ${formatCount(sig.jobs)} jobs`}
          onpointerenter={() => (active = undefined)}
        >
          {#if sig}
            <span class="truncate">{sig.name}</span>
            <span class="shrink-0 text-secondary tabular-nums">{formatTimes(sig.lq, 2)}</span>
          {/if}
        </div>
      {/if}
    </div>
  {/each}

  {#if active && place}
    <Tip width={272} left={active.left} top={active.top} bottom={active.bottom}>
      <p class="font-semibold">{grid.groups[active.col]} in {place.name}</p>
      {#if cell}
        <p class="mt-1.5">
          <span class="font-semibold tabular-nums">{formatTimes(cell.lq, 2)}</span> the national
          share: {formatPercent(cell.share)} of jobs there against
          {formatPercent(cell.share / cell.lq)} nationally ({formatCount(cell.jobs)} jobs).
        </p>
      {:else}
        <p class="mt-1.5">Not published.</p>
      {/if}
      {#if cell?.top}
        <p class="mt-1.5 text-tinted">
          The group's most concentrated occupation here: {cell.top.name},
          {formatTimes(cell.top.lq, 2)} ({formatCount(cell.top.jobs)} jobs).
        </p>
      {/if}
      {#if !wide && place.signature && place.signature !== cell?.top}
        <p class="mt-1.5 text-tinted">
          The most concentrated of all here: {place.signature.name},
          {formatTimes(place.signature.lq, 2)} ({formatCount(place.signature.jobs)} jobs).
        </p>
      {/if}
    </Tip>
  {/if}
</div>
