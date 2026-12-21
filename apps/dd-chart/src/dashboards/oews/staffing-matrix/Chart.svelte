<script lang="ts">
  import { labelInk, palette } from "../../../palette";
  import { formatJobs, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import type { Cell, Industry, Matrix, Sector } from "./load";

  let { matrix, open = $bindable() }: { matrix: Matrix; open: string } = $props();

  /** Sector names short enough for a phone's row labels, where the shared ones are not. */
  const PHONE: ReadonlyMap<string, string> = new Map([
    ["11", "Agriculture"],
    ["21", "Mining"],
    ["42", "Wholesale"],
    ["48-49", "Transport"],
    ["52", "Finance"],
    ["53", "Real estate"],
    ["54", "Professional"],
    ["55", "Head offices"],
    ["56", "Admin"],
    ["62", "Health"],
    ["71", "Arts"],
    ["72", "Hotels, food"],
  ]);
  /** Shares at or above this are printed in their cell. */
  const PRINTED = 0.1;
  /**
   * Between linear and square root: a linear ramp leaves everything but the 79% cell pale, while a
   * square root darkens the 1-4% cells nearly as much as the 10-20% ones.
   */
  const EXPONENT = 0.7;
  const fill = (share: number): string => palette.sequential.continuous(1.5 * share ** EXPONENT);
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
  let width = $state(0);
  /** A phone: names upright over the columns, sectors in a word or two, and colour without numbers. */
  const narrow = $derived(width < 640);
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
    `${narrow ? "5.75rem" : "minmax(0, clamp(8.5rem, 22%, 14rem))"} repeat(${String(matrix.groups.length)}, minmax(0, 1fr))`,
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

{#snippet key()}
  <p class="axis-title mb-1 leading-tight">Share of the sector's jobs</p>
  <div
    class="h-3 w-full max-w-40"
    style:background="linear-gradient(to right, {RAMP})"
    aria-hidden="true"
  ></div>
  <div class="tick flex w-full max-w-40 justify-between">
    <span>0%</span><span>50%</span><span>100%</span>
  </div>
{/snippet}

{#if narrow}
  <div class="font-chart">{@render key()}</div>
{/if}
<div
  bind:this={box}
  bind:clientWidth={width}
  class={["font-chart relative grid gap-[2px] outline-offset-4", narrow ? "" : "pr-20"]}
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
  <div role="row" class="contents">
    <div role="columnheader" class="flex h-30 flex-col justify-end pb-1">
      {#if !narrow}
        {@render key()}
      {/if}
    </div>
    {#each matrix.groups as g, col (g.code)}
      <div
        role="columnheader"
        class={["relative h-30", !narrow && col === split && "ml-1.5"]}
        title={g.name}
      >
        <span
          class={[
            "tick absolute bottom-1 left-1/2 whitespace-nowrap",
            narrow
              ? "-translate-x-1/2 rotate-180 [writing-mode:vertical-rl]"
              : "origin-bottom-left -rotate-45",
            active?.col === col && "font-semibold text-ink",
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
          "tick flex min-w-0 items-center",
          part ? "pl-4" : "text-ink",
          // Its name runs to a few words, so on a phone it takes a line of its own above the cells.
          part && narrow && "col-span-full",
          here && "font-semibold",
          !part && sector.parts.length > 0 ? "cursor-pointer" : "",
        ]}
        title={industry.name}
      >
        {#if !part}
          <span class="w-3 shrink-0"
            >{sector.parts.length === 0 ? "" : open === sector.code ? "▾" : "▸"}</span
          >
        {/if}
        <span class="truncate"
          >{narrow && !part ? (PHONE.get(sector.code) ?? industry.short) : industry.short}</span
        >
      </div>
      {#each industry.cells as c, col (matrix.groups[col]?.code ?? col)}
        <div
          role="gridcell"
          data-cell="{row}-{col}"
          class={[
            "mark-label grid place-items-center rounded-[2px] tabular-nums",
            part ? "h-5" : "h-6",
            narrow ? part && col === 0 && "col-start-2" : col === split && "ml-1.5",
            here && active?.col === col ? "outline-2 outline-ink" : "",
            !part && sector.parts.length > 0 ? "cursor-pointer" : "",
          ]}
          style:background={c.kind === "share" ? fill(c.share) : undefined}
          style:color={c.kind === "share" ? labelInk(fill(c.share)) : undefined}
        >
          {#if c.kind === "share"}
            {!narrow && c.share >= PRINTED ? Math.round(c.share * 100) : ""}
          {:else}
            <span class="block h-px w-full max-w-2 bg-axis"></span>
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
