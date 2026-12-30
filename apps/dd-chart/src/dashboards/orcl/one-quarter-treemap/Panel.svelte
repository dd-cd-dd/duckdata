<script lang="ts">
  // One firm's box again at reading size: a tile a declaration, as on the map, but wide enough
  // for the client name, so in no more columns than keep it so; a longer list takes more rows at a
  // tighter pitch, and what still does not fit is left to the table. On a phone, a plain list of the
  // longest-standing names.
  import { labelInk } from "../../../palette";
  import { COLOUR, TENURE, tenureOf } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import type { List, Tile } from "./load";

  let {
    list,
    quarter,
    phone,
    onenter,
    onleave,
  }: {
    list: List;
    quarter: number;
    /** Whether the page is too narrow for tiles with names in them. */
    phone: boolean;
    /** The pointer is on a tile, or has left it. */
    onenter: (tile: Tile) => void;
    onleave: () => void;
  } = $props();

  /** The rows of tiles in a column at ease, and the tile's height then with the gap under it. */
  const ROWS = 22;
  const PITCH = 23;
  /**
   * The tiles are never taller together than this, the map beside them less the panel's header, and
   * never in more rows than this, at which a tile is still a line of 12 px text.
   */
  const TALLEST = 552;
  const MOST = 31;
  /**
   * A column is this wide or wider, where most names are read whole, and is squeezed under it, never
   * under `SQUEEZED`, only where that keeps the whole list in view. It is not stretched over `WIDEST`.
   */
  const NARROWEST = 170;
  const SQUEEZED = 145;
  const WIDEST = 300;
  /** The line that says how many names are left out, with the room over it. */
  const LINE = 24;
  /** How many names the phone's list shows. */
  const SHOWN = 12;

  let width = $state(0);
  const count = $derived(list.tiles.length);
  /** The columns of `narrowest` px, a pixel apart, that the panel holds. */
  const held = (narrowest: number): number =>
    Math.max(1, Math.floor((width + 1) / (narrowest + 1)));
  const columns = $derived.by(() => {
    if (width === 0) return Math.max(1, Math.ceil(count / ROWS));
    const easy = Math.max(1, Math.min(Math.ceil(count / ROWS), held(NARROWEST)));
    return easy * MOST >= count
      ? easy
      : Math.max(easy, Math.min(Math.ceil(count / MOST), held(SQUEEZED)));
  });
  // What does not fit is left to the table, longest-standing first, and a row is given to saying so.
  const shown = $derived(
    phone ? Math.min(SHOWN, count) : columns * MOST >= count ? count : columns * (MOST - 1),
  );
  const rest = $derived(count - shown);
  const rows = $derived(Math.ceil(shown / columns));
  const height = $derived(Math.min(rows * PITCH - 1, TALLEST - (rest > 0 ? LINE : 0)));
</script>

<section
  class="min-w-0 space-y-2"
  aria-label="The client names of {list.firm.short}"
  bind:clientWidth={width}
>
  <header class="space-y-1 text-xs">
    <div class="flex flex-wrap items-baseline gap-x-2">
      <h4 class="inline-flex items-center gap-1.5 text-sm font-semibold" title={list.firm.name}>
        {#if list.policyConnect}
          <span
            class="inline-block size-2.5 shrink-0 rounded-[2px]"
            style:background-color={COLOUR.policyConnect}
          ></span>
        {/if}
        {list.firm.short}
      </h4>
      <span>{plural(list.tiles.length, "client name")} for {formatQuarter(quarter)}</span>
      <span class="ml-auto text-secondary">
        {phone
          ? "Tap a box to read its names; every firm is in the table"
          : "Select any box to read its names"}
      </span>
    </div>
    <ul class="flex flex-wrap items-center gap-x-3" aria-label="By quarters named">
      {#each TENURE as bin, i (bin.label)}
        {#if (list.split[i] ?? 0) > 0}
          <li class="inline-flex items-center gap-1.5">
            <span
              class="inline-block size-2.5 shrink-0 rounded-[2px]"
              style:background-color={bin.colour}
            ></span>
            {formatCount(list.split[i] ?? 0)}
            {i === 0 ? "" : "at"}
            {bin.label.toLowerCase()}
          </li>
        {/if}
      {/each}
      {#if !phone}<li class="ml-auto text-secondary">q = quarters named</li>{/if}
    </ul>
  </header>
  {#if phone}
    <ul class="border-t border-hairline text-xs">
      {#each list.tiles.slice(0, shown) as tile, i (i)}
        <li class="flex items-center gap-2 border-b border-hairline py-1">
          <span
            class="inline-block size-2.5 shrink-0 rounded-[2px]"
            style:background-color={tenureOf(tile.quarters).colour}
          ></span>
          <span class="min-w-0 truncate">{tile.name}</span>
          <span class="ml-auto shrink-0 text-secondary tabular-nums">
            {plural(tile.quarters, "quarter")}
          </span>
        </li>
      {/each}
    </ul>
  {:else}
    <ul
      class="grid gap-px text-xs"
      style:grid-auto-flow="column"
      style:grid-template-columns="repeat({columns}, minmax(0, 1fr))"
      style:grid-template-rows="repeat({rows}, minmax(0, 1fr))"
      style:height="{height}px"
      style:max-width="{columns * WIDEST}px"
    >
      {#each list.tiles.slice(0, shown) as tile, i (i)}
        {@const fill = tenureOf(tile.quarters).colour}
        <li
          class="flex min-w-0 items-center gap-1.5 px-1.5"
          style:background-color={fill}
          style:color={labelInk(fill)}
          data-held
          onpointerenter={() => {
            onenter(tile);
          }}
          onpointerleave={(e) => {
            if (e.pointerType === "mouse") onleave();
          }}
        >
          <span class="min-w-0 truncate">{tile.name}</span>
          <span class="ml-auto shrink-0 tabular-nums">{formatCount(tile.quarters)} q</span>
        </li>
      {/each}
    </ul>
  {/if}
  {#if rest > 0}
    <p class="text-xs text-secondary">and {formatCount(rest)} more in the table</p>
  {/if}
</section>
