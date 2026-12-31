<script lang="ts">
  import { flushSync } from "svelte";
  import { labelInk, palette } from "../../../palette";
  import { formatJobs, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import type { Industry, Matrix, Sector } from "./load";

  let { matrix }: { matrix: Matrix } = $props();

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
    ["99", "Public admin"],
  ]);
  /** Shares at or above this are printed in their cell. */
  const PRINTED = 0.1;
  /**
   * Between linear and square root: a linear ramp leaves all but the fullest cells pale, while a
   * square root darkens the 1-4% cells nearly as much as the 10-20% ones.
   */
  const EXPONENT = 0.7;
  const fill = (share: number): string => palette.sequential.continuous(1.5 * share ** EXPONENT);
  /** The key: the ramp against the share itself, so the exponent shows. */
  const RAMP = Array.from({ length: 21 }, (_, i) => fill(i / 20)).join(", ");

  /** The code of the sector whose industries are shown under it, or "". */
  let open = $state("");
  const rows = $derived(
    matrix.sectors.flatMap((sector): { industry: Industry; sector: Sector }[] => [
      { industry: sector, sector },
      ...(open === sector.code ? sector.parts.map((industry) => ({ industry, sector })) : []),
    ]),
  );
  /** The first of the groups found in every sector, set apart by a wider gap. */
  const split = $derived(matrix.groups.findIndex((g) => g.everywhere));

  let box = $state<HTMLElement>();
  let width = $state(0);
  /** A phone: names upright over the columns, sectors in a word or two, and colour without numbers. */
  const narrow = $derived(width < 640);

  /** The cell pointed at, or a row's name (col -1), and where its tooltip goes. */
  let active = $state.raw<{
    readonly row: number;
    readonly col: number;
    readonly left: number;
    readonly top?: number;
    readonly bottom?: number;
  }>();

  /** Points at a cell by its place in the grid, whose first row and column hold the names. */
  function point(row: number, col: number) {
    const el = box?.children[row + 1]?.children[col + 1];
    if (!box || !el) return;
    const b = box.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const left = r.left - b.left + r.width / 2 - 128;
    active =
      r.top - b.top < 150
        ? { row, col, left, top: r.bottom - b.top + 6 }
        : { row, col, left, bottom: b.bottom - r.top + 6 };
  }

  function onpointerover({ target }: PointerEvent) {
    const el =
      target instanceof Element ? target.closest("[role=gridcell], [role=rowheader]") : undefined;
    const row = el?.parentElement;
    if (!box || !el || !row) active = undefined;
    else point([...box.children].indexOf(row) - 1, [...row.children].indexOf(el) - 1);
  }

  /** Opens or closes the sector of the row pointed at, and points at the sector's own row. */
  function toggle() {
    const sector = active && rows[active.row]?.sector;
    if (!active || !sector || sector.parts.length === 0) return;
    open = open === sector.code ? "" : sector.code;
    flushSync();
    point(
      rows.findIndex((r) => r.industry === sector),
      active.col,
    );
  }

  const STEPS: Readonly<Record<string, readonly [number, number]>> = {
    ArrowUp: [-1, 0],
    ArrowDown: [1, 0],
    ArrowLeft: [0, -1],
    ArrowRight: [0, 1],
  };
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step) {
      const { row, col } = active ?? { row: -step[0], col: -step[1] };
      point(
        Math.min(rows.length - 1, Math.max(0, row + step[0])),
        Math.min(matrix.groups.length - 1, Math.max(0, col + step[1])),
      );
    } else if (active && (e.key === "Enter" || e.key === " ")) toggle();
    else if (e.key === "Escape") active = undefined;
    else return;
    e.preventDefault();
  }
</script>

{#snippet key()}
  <p class="axis-title mb-1 leading-tight">Share of jobs</p>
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
  style:grid-template-columns={`${narrow ? "5.75rem" : "minmax(0, clamp(8.5rem, 22%, 14rem))"} repeat(${String(matrix.groups.length)}, minmax(0, 1fr))`}
  role="grid"
  tabindex="0"
  aria-label="Share of each industry's jobs by occupation group; arrow keys move between cells, Enter opens a sector"
  aria-rowcount={rows.length + 1}
  {onkeydown}
  {onpointerover}
  onpointerleave={(e) => {
    if (e.pointerType === "mouse") active = undefined;
  }}
  onclick={(e) => {
    // A tap on a cell shows its share, so on a touch screen only the row's name opens the sector.
    const tapped = e instanceof PointerEvent && e.pointerType === "touch";
    if (!active || (tapped && active.col >= 0)) return;
    const here = rows[active.row];
    if (here?.industry === here?.sector) toggle();
  }}
  onblur={() => (active = undefined)}
>
  <div role="row" class="contents">
    <div role="columnheader" class="flex h-30 flex-col justify-end pb-1">
      {#if !narrow}
        {@render key()}
      {/if}
    </div>
    {#each matrix.groups as g, col (g.code)}
      <div role="columnheader" class={["relative h-30", !narrow && col === split && "ml-1.5"]}>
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
  {#each rows as { industry, sector }, row (industry.code)}
    {@const here = active?.row === row}
    {@const part = industry !== sector}
    {@const opens = !part && sector.parts.length > 0}
    <div role="row" class="contents">
      <div
        role="rowheader"
        class={[
          "tick flex min-w-0 items-center",
          part ? "pl-4" : "text-ink",
          // Its name runs to a few words, so on a phone it takes a line of its own above the cells.
          part && narrow && "col-span-full",
          here && "font-semibold",
          opens && "cursor-pointer",
        ]}
        title={industry.name}
      >
        {#if !part}
          <span class="w-3 shrink-0">{opens ? (open === sector.code ? "▾" : "▸") : ""}</span>
        {/if}
        <span class="truncate"
          >{narrow && !part ? (PHONE.get(sector.code) ?? industry.short) : industry.short}</span
        >
      </div>
      {#each matrix.groups as g, col (g.code)}
        {@const cell = industry.cells.get(g.code)}
        <div
          role="gridcell"
          class={[
            "mark-label grid place-items-center rounded-[2px] tabular-nums",
            part ? "h-5" : "h-6",
            narrow ? part && col === 0 && "col-start-2" : col === split && "ml-1.5",
            opens && "cursor-pointer",
          ]}
          style:background={cell && fill(cell.share)}
          style:color={cell && labelInk(fill(cell.share))}
          style:outline={here && active?.col === col
            ? `2px solid ${palette.marker_color}`
            : undefined}
        >
          {#if !cell}
            <span class="block h-px w-full max-w-2 bg-axis"></span>
          {:else if !narrow && cell.share >= PRINTED}
            {Math.round(cell.share * 100)}
          {/if}
        </div>
      {/each}
    </div>
  {/each}

  {#if active}
    {@const pointed = rows[active.row]}
    {@const group = matrix.groups[active.col]}
    {#if pointed && group}
      {@const { industry, sector } = pointed}
      {@const cell = industry.cells.get(group.code)}
      <Tip left={active.left} top={active.top} bottom={active.bottom}>
        <p class="font-semibold">{group.short}</p>
        <p class="text-secondary">in {industry.name}</p>
        {#if cell}
          <p class="mt-1.5">
            <span class="font-semibold tabular-nums">{formatPercent(cell.share)}</span> of the
            industry's {formatJobs(industry.jobs)} jobs: {formatJobs(cell.jobs)}
          </p>
          {#if cell.top}
            <p class="mt-1 text-tinted">
              Largest occupation: {cell.top}, {formatJobs(cell.top_jobs)}
            </p>
          {/if}
        {:else}
          <p class="mt-1.5">BLS withheld this estimate or published none.</p>
        {/if}
        {#if industry === sector && sector.parts.length > 0}
          <p class="mt-1 text-secondary">
            Click its name to {open === sector.code ? "close" : "open"} its {sector.parts.length} industries.
          </p>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
