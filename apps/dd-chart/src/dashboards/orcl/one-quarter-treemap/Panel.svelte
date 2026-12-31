<script lang="ts">
  // One firm's box again at reading size: a tile a declaration, as on the map, but wide enough for
  // the client name. A list too long for the map's height scrolls.
  import { labelInk } from "../../../palette";
  import { COLOUR, POLICY_CONNECT, tenureOf } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import { splitOf, type List, type Tile } from "./load";

  let {
    list,
    quarter,
    onenter,
    onleave,
  }: {
    list: List;
    quarter: number;
    /** The pointer is on a tile, or has left it. */
    onenter: (tile: Tile) => void;
    onleave: (e: PointerEvent) => void;
  } = $props();

  /** The tiles in a column before there is a second, if the panel has the width for one. */
  const ROWS = 22;
  const columns = $derived(Math.ceil(list.tiles.length / ROWS));
</script>

<section class="min-w-0 space-y-2" aria-label="The client names of {list.firm.short}">
  <header class="space-y-1 text-xs">
    <div class="flex flex-wrap items-baseline gap-x-2">
      <h4 class="inline-flex items-center gap-1.5 text-sm font-semibold" title={list.firm.name}>
        {#if list.firm.id === POLICY_CONNECT.id}
          <span class="size-2.5 rounded-[2px]" style:background-color={COLOUR.policyConnect}></span>
        {/if}
        {list.firm.short}
      </h4>
      <span>{plural(list.tiles.length, "client name")} for {formatQuarter(quarter)}</span>
      <span class="ml-auto text-secondary">Select any box to read its names</span>
    </div>
    <ul class="flex flex-wrap items-center gap-x-3" aria-label="By quarters named">
      {#each splitOf(list.tiles).filter((bin) => bin.count > 0) as bin (bin.label)}
        <li class="inline-flex items-center gap-1.5">
          <span class="size-2.5 rounded-[2px]" style:background-color={bin.colour}></span>
          {bin.label}: {formatCount(bin.count)}
        </li>
      {/each}
      <li class="ml-auto text-secondary">q = quarters named</li>
    </ul>
  </header>
  <div class="max-h-72 overflow-y-auto lg:max-h-[540px]">
    <ul class="gap-px text-xs" style:columns="180px {columns}" style:max-width="{columns * 300}px">
      {#each list.tiles as tile (tile.name)}
        {@const fill = tenureOf(tile.quarters).colour}
        <li
          class="mb-px flex h-[22px] break-inside-avoid items-center gap-1.5 px-1.5"
          style:background-color={fill}
          style:color={labelInk(fill)}
          data-held
          onpointerenter={() => {
            onenter(tile);
          }}
          onpointerleave={onleave}
        >
          <span class="truncate">{tile.name}</span>
          <span class="ml-auto shrink-0 tabular-nums">{formatCount(tile.quarters)} q</span>
        </li>
      {/each}
    </ul>
  </div>
</section>
