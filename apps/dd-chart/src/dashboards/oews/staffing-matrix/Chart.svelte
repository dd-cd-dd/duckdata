<script lang="ts">
  import { labelInk, palette } from "../../../palette";
  import { formatJobs, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import type { Cell, Industry, Matrix, Sector } from "./load";

  let { matrix, open = $bindable() }: { matrix: Matrix; open: string } = $props();

  /** Shares at or above this are printed in their cell. */
  const PRINTED = 0.1;
  /**
   * Between linear and square root: a linear ramp leaves everything but the 79% cell dark, while a
   * square root lights the 1-4% cells nearly as much as the 10-20% ones.
   */
  const EXPONENT = 0.7;
  const fill = (share: number): string => palette.sequential.continuous(10 * share ** EXPONENT);
  /** The key: the ramp against the share itself, so the exponent shows. */
  const RAMP = Array.from({ length: 21 }, (_, i) => fill(i / 20)).join(", ");

  const rows = $derived(
    matrix.sectors.flatMap((sector): { industry: Industry; sector: Sector; part: boolean }[] => [
      { industry: sector, sector, part: false },
      ...(open === sector.code
        ? sector.parts.map((industry) => ({ industry, sector, part: true }))
        : []),
    ]),
  );

  let active = $state.raw<{ readonly row: number; readonly col: number }>();
  let tip = $state.raw<{ readonly x: number; readonly top?: number; readonly bottom?: number }>();
  let box = $state<HTMLElement>();
  const pointed = $derived(active && rows[active.row]);
  const group = $derived(active && matrix.groups[active.col]);
  const cell = $derived<Cell | undefined>(
    active && pointed ? pointed.industry.cells[active.col] : undefined,
  );

  /** Point at a cell, and place the tooltip beside it, inside the chart. */
  function point(row: number, col: number) {
    active = { row, col };
    const el = box?.querySelector(`[data-cell="${String(row)}-${String(col)}"]`);
    if (!box || !el) return;
    const b = box.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const below = r.top - b.top < 150;
    const x = Math.min(Math.max(0, r.left - b.left + r.width / 2 - 128), b.width - 256);
    tip = below ? { x, top: r.bottom - b.top + 6 } : { x, bottom: b.bottom - r.top + 6 };
  }

  /** The first of the groups found in every sector, set apart by a wider gap. */
  const split = $derived(matrix.groups.findIndex((g) => g.everywhere));
  const columns = $derived(
    `minmax(0, clamp(8.5rem, 22%, 14rem)) repeat(${String(matrix.groups.length)}, minmax(0, 1fr))`,
  );
  /** The value of `attribute` on the element under the event, or on its nearest holder of it. */
  const under = (e: Event, attribute: string): string | undefined =>
    (e.target instanceof Element ? e.target.closest(`[${attribute}]`) : null)?.getAttribute(
      attribute,
    ) ?? undefined;

  function toggle(sector: Sector) {
    if (sector.parts.length === 0) return;
    open = open === sector.code ? "" : sector.code;
    active = undefined;
  }

  function onkeydown(e: KeyboardEvent) {
    const at = active ?? { row: 0, col: 0 };
    const move: Readonly<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    const step = move[e.key];
    if (step) {
      e.preventDefault();
      const row = active ? Math.min(rows.length - 1, Math.max(0, at.row + step[0])) : 0;
      const col = active ? Math.min(matrix.groups.length - 1, Math.max(0, at.col + step[1])) : 0;
      point(row, col);
    } else if (e.key === "Enter" || e.key === " ") {
      const here = active && rows[active.row];
      if (!here) return;
      e.preventDefault();
      const code = here.sector.code;
      toggle(here.sector);
      const back = rows.findIndex((r) => !r.part && r.sector.code === code);
      if (back >= 0) point(back, at.col);
    } else if (e.key === "Escape") {
      active = undefined;
    }
  }
</script>

<div
  bind:this={box}
  class="font-chart relative grid gap-[2px] pr-16 outline-offset-4 sm:pr-20"
  style:grid-template-columns={columns}
  role="grid"
  tabindex="0"
  aria-label="Share of each industry's jobs by occupation group; arrow keys move between cells, Enter opens a sector"
  aria-rowcount={rows.length + 1}
  {onkeydown}
  onclick={(e) => {
    // A click anywhere in a sector's row, its label included, opens or closes it.
    const here = rows[Number(under(e, "data-row") ?? -1)];
    if (here && !here.part) toggle(here.sector);
  }}
  onpointermove={(e) => {
    const [row, col] = (under(e, "data-cell") ?? "").split("-").map(Number);
    if (row === undefined || col === undefined || Number.isNaN(col)) active = undefined;
    else if (row !== active?.row || col !== active.col) point(row, col);
  }}
  onpointerleave={() => (active = undefined)}
  onblur={() => (active = undefined)}
>
  <!-- The black field behind the cells: absolute, so it takes its grid area but no cell. -->
  <div
    class="on-black absolute -inset-0.5 rounded-none p-0"
    style:grid-area="2 / 2 / auto / -1"
    aria-hidden="true"
  ></div>
  <div role="row" class="contents">
    <div role="columnheader" class="flex h-24 flex-col justify-end pb-1 sm:h-28">
      <p class="mb-1 text-[11px] leading-tight text-secondary">Share of the industry's jobs</p>
      <div
        class="h-3 w-full max-w-36 border border-ink"
        style:background="linear-gradient(to right, {RAMP})"
        aria-hidden="true"
      ></div>
      <div class="flex w-full max-w-36 justify-between text-[10px] text-secondary tabular-nums">
        <span>0%</span><span>50%</span><span>100%</span>
      </div>
    </div>
    {#each matrix.groups as g, col (g.code)}
      <div
        role="columnheader"
        class={["relative h-24 sm:h-28", col === split ? "ml-1.5" : ""]}
        title={g.name}
      >
        <span
          class={[
            "absolute bottom-1 left-1/2 origin-bottom-left -rotate-45 text-[11px] whitespace-nowrap sm:text-xs",
            active?.col === col ? "font-semibold text-ink" : "text-tinted",
          ]}>{g.short}</span
        >
      </div>
    {/each}
  </div>
  {#each rows as { industry, sector, part }, row (industry.code)}
    {@const here = active?.row === row}
    <div role="row" class="contents" data-row={row}>
      <div
        role="rowheader"
        class={[
          "flex min-w-0 items-center text-xs sm:text-[13px]",
          part ? "pl-4 text-secondary" : "",
          here ? "font-semibold" : "",
          !part && sector.parts.length > 0 ? "cursor-pointer" : "",
        ]}
        title={industry.name}
      >
        {#if !part}
          <span class="w-3 shrink-0 text-[10px] text-secondary"
            >{sector.parts.length === 0 ? "" : open === sector.code ? "▾" : "▸"}</span
          >
        {/if}
        <span class="truncate">{industry.short}</span>
      </div>
      {#each industry.cells as c, col (matrix.groups[col]?.code ?? col)}
        <div
          role="gridcell"
          data-cell="{row}-{col}"
          class={[
            "on-black relative grid place-items-center rounded-[2px] p-0 text-[10px] tabular-nums sm:text-[11px]",
            part ? "h-5" : "h-6",
            col === split ? "ml-1.5" : "",
            here && active?.col === col ? "outline-2 outline-ink" : "",
            !part && sector.parts.length > 0 ? "cursor-pointer" : "",
          ]}
          style:background={c.kind === "share" ? fill(c.share) : undefined}
          style:color={c.kind === "share" ? labelInk(fill(c.share)) : undefined}
        >
          {#if c.kind === "share"}
            {c.share >= PRINTED ? Math.round(c.share * 100) : ""}
          {:else}
            <span class="block h-px w-2 bg-axis"></span>
          {/if}
        </div>
      {/each}
    </div>
  {/each}

  {#if pointed && group && cell && tip}
    <Tip left={tip.x} top={tip.top} bottom={tip.bottom}>
      <p class="font-semibold">{group.name}</p>
      <p class="text-secondary">in {pointed.industry.name}</p>
      {#if cell.kind === "share"}
        <p class="mt-1.5">
          <span class="font-semibold tabular-nums">{formatPercent(cell.share)}</span> of the
          industry's
          {formatJobs(pointed.industry.jobs)} jobs: {formatJobs(cell.jobs)}
        </p>
        {#if cell.top}
          <p class="mt-1 text-tinted">
            Largest occupation: {cell.top.name}, {formatJobs(cell.top.jobs)}
          </p>
        {/if}
      {:else if cell.kind === "withheld"}
        <p class="mt-1.5">BLS withheld this share: the estimate did not meet its standards.</p>
      {:else}
        <p class="mt-1.5">No estimate: BLS published no jobs in this group for this industry.</p>
      {/if}
      {#if !pointed.part && pointed.sector.parts.length > 0}
        <p class="mt-1 text-secondary">
          Click to {open === pointed.sector.code ? "close" : "open"} its {pointed.sector.parts
            .length} industries.
        </p>
      {/if}
    </Tip>
  {/if}
</div>
