<script lang="ts">
  // The quarter as a treemap drawn by hand on d3's layout: a box a firm, a tile a client name, and
  // under it the firms that filed nil, which have no area to be drawn with.
  import { ink, palette } from "../../../palette";
  import { OUTCOMES } from "../data";
  import { formatCount, formatQuarterMonths, plural } from "../format";
  import { OTHERS } from "../neutral";
  import {
    AREA_HEAD,
    COUNT_GAP,
    INSET,
    LINE,
    RING,
    STRIP,
    arrange,
    share,
    type Box,
    type FirmBox,
    type Grouping,
    type TileBox,
  } from "./layout";
  import { AREAS, AREA_ORDER, type Firm, type Quarter } from "./load";
  import Tip from "./Tip.svelte";

  let { quarter, grouping }: { quarter: Quarter; grouping: Grouping } = $props();

  const id = $props.id();
  let width = $state(0);
  let outer = $state(0);
  let svg = $state<SVGSVGElement>();
  // A narrow frame is taller, so that a tile stays big enough to put a finger on, and labels its
  // ten longest lists alone.
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 1100 : 620);
  const layout = $derived(arrange(quarter, grouping, Math.max(1, width), height, narrow));

  // The fills are light in both schemes, so what is written and ruled on them is black (.on-fill).
  const tint = (colour: string): string => `color-mix(in srgb, ${colour} 38%, ${ink.light})`;
  const FIRM = palette.categorical[0];
  const NAME = tint(FIRM);
  const SHARED = palette.categorical[2];
  const MEMBER = tint(OTHERS);
  const fill = (t: TileBox): string => (t.tile.firms > 1 ? SHARED : t.firm.members ? MEMBER : NAME);
  const key = $derived([
    { label: "A client name on one firm's return", box: FIRM, tile: NAME },
    {
      label: `The same name on two or more firms' returns, a closing Ltd, plc or LLP aside (${plural(quarter.shared.names, "name")}, ${plural(quarter.shared.tiles, "tile")}): a floor, as no other spelling is matched`,
      box: FIRM,
      tile: SHARED,
    },
    {
      label: "Policy Connect's list: by inference the paying members of its parliamentary groups",
      box: OTHERS,
      tile: MEMBER,
    },
    {
      label: `Outlined: the ten longest lists, ${plural(quarter.top.names, "name")}, ${share(quarter.top.names, quarter.names)} of the quarter's`,
      // Black in both schemes, as the line is on the map, where it lies on the boxes' own fill.
      box: "black",
      tile: NAME,
    },
  ]);

  type Hover =
    | { readonly kind: "tile"; readonly box: TileBox }
    | { readonly kind: "firm"; readonly box: FirmBox; readonly at: Box }
    | { readonly kind: "nil"; readonly firm: Firm; readonly at: Box };
  // Where the pointer is on the map, or the nil square it is on: what is under it is found again when
  // the map is laid out anew, so a regrouping leaves no tooltip behind.
  let pointer = $state.raw<{ readonly x: number; readonly y: number }>();
  let square = $state.raw<{ readonly firm: Firm; readonly at: Box }>();
  /** What is at a point of the map: a tile, else the edge or label of a firm's box. */
  function at(x: number, y: number): Hover | undefined {
    const inside = (b: Box, slack: number): boolean =>
      x >= b.x - slack && x < b.x + b.w + slack && y >= b.y - slack && y < b.y + b.h + slack;
    const box = layout.firms.find((f) => inside(f, 1.5));
    const tile = box?.tiles.find((t) => inside(t, 0.5));
    return tile !== undefined
      ? { kind: "tile", box: tile }
      : box !== undefined
        ? { kind: "firm", box, at: { x, y, w: 0, h: 0 } }
        : undefined;
  }
  // From the client point and the SVG's own box, as browsers differ on where offsetX starts when
  // the event's target is a child of the SVG.
  function point(e: PointerEvent & { readonly currentTarget: SVGSVGElement }): void {
    const frame = e.currentTarget.getBoundingClientRect();
    pointer = { x: e.clientX - frame.left, y: e.clientY - frame.top };
    square = undefined;
  }
  // A finger does not leave as a mouse does: a tap anywhere off the map or the squares, or Escape,
  // puts the tooltip away.
  function away(e: PointerEvent): void {
    if (!(e.target instanceof Element)) return;
    if (svg?.contains(e.target) !== true) pointer = undefined;
    if (e.target.closest("[data-nil]") === null) square = undefined;
  }
  function escape(e: KeyboardEvent): void {
    if (e.key !== "Escape") return;
    pointer = undefined;
    square = undefined;
  }
  const hover = $derived<Hover | undefined>(
    square !== undefined
      ? { kind: "nil", ...square }
      : pointer !== undefined
        ? at(pointer.x, pointer.y)
        : undefined,
  );
  /** Every tile of the name pointed at, in whichever boxes it sits. */
  const same = $derived.by((): readonly TileBox[] => {
    if (hover?.kind !== "tile") return [];
    const { key: name } = hover.box.tile;
    return layout.firms.flatMap((f) => f.tiles.filter((t) => t.tile.key === name));
  });
  const where = (firm: Firm): string => `${firm.town} ${firm.district}`.trim();
  /** A firm's address, with which side of the grouping it falls on. */
  const address = (firm: Firm): string =>
    `${where(firm)}, counted as ${firm.area === "london" ? "London" : "elsewhere"}`;
  const nil = $derived(
    grouping === "none"
      ? [{ label: "", firms: quarter.nil }]
      : AREA_ORDER.map((area) => ({
          label: `${AREAS[area].label}: ${formatCount(quarter.areas[area].nil)}`,
          firms: quarter.nil.filter((f) => f.area === area),
        })),
  );
</script>

<svelte:document onpointerdown={away} onkeydown={escape} />

<!-- The key's swatches are tiles in their boxes, as the map draws them. -->
<div class="font-chart space-y-1.5 text-xs">
  <ul class="flex flex-wrap gap-x-4 gap-y-1" aria-label="What a tile is">
    {#each key as item (item.label)}
      <li class="inline-flex items-baseline gap-1.5">
        <span
          class="inline-block size-3 shrink-0 translate-y-0.5 border-[1.5px]"
          style:border-color={item.box}
          style:background-color={item.tile}
        ></span>
        {item.label}
      </li>
    {/each}
  </ul>
  <p class="text-secondary">
    A box is a firm, a tile in it one client name: a box's area = the number of client names on its
    return, not lobbying or money.
  </p>
</div>

<div class="font-chart relative" bind:clientWidth={width} bind:clientHeight={outer}>
  {#if width > 0}
    <svg
      bind:this={svg}
      {width}
      {height}
      role="img"
      aria-label="Treemap of the {formatCount(
        quarter.names,
      )} client names on the returns of {formatCount(
        quarter.firms.length,
      )} firms for {formatQuarterMonths(
        quarter.quarter,
      )}: a box a firm, sized by the names it declared, the largest {quarter.firms[0]?.short ??
        ''} with {formatCount(
        quarter.firms[0]?.tiles.length ?? 0,
      )}. The tables under it list every firm and every client name."
      class="block touch-pan-y"
      onpointermove={point}
      onpointerdown={point}
      onpointerleave={(e) => {
        if (e.pointerType === "mouse") pointer = undefined;
      }}
    >
      <clipPath id="{id}-top">
        {#each layout.firms as f (f.firm.id)}
          {#if f.firm.top}<rect x={f.x} y={f.y} width={f.w} height={f.h} />{/if}
        {/each}
      </clipPath>
      {#each layout.areas as a (a.area)}
        <rect
          x={a.x + 0.5}
          y={a.y + 0.5}
          width={Math.max(0, a.w - 1)}
          height={Math.max(0, a.h - 1)}
          rx="2"
          fill="none"
          stroke={ink.mixed}
        />
        <text x={a.x + 6} y={a.y + AREA_HEAD - 6} class="mark-label" fill={ink.primary}>
          <tspan font-weight="600">{a.label}</tspan>
          {#if a.counts !== ""}<tspan dx="5" fill={ink.secondary}>{a.counts}</tspan>{/if}
        </text>
      {/each}
      <g class="on-fill">
        {#each layout.firms as f (f.firm.id)}
          <rect x={f.x} y={f.y} width={f.w} height={f.h} fill={f.firm.members ? OTHERS : FIRM} />
          {#each f.tiles as t, i (i)}
            <rect x={t.x} y={t.y} width={t.w} height={t.h} fill={fill(t)} />
          {/each}
          {#if f.strip}
            <text x={f.x + INSET} y={f.y + STRIP - 4} class="mark-label" fill={ink.primary}>
              {f.label}<tspan dx={f.label === "" ? 0 : COUNT_GAP} font-weight="600"
                >{formatCount(f.firm.tiles.length)}</tspan
              >
            </text>
            {#each f.note as line, i (i)}
              <text
                x={f.x + INSET}
                y={f.y + STRIP - 4 + (i + 1) * LINE}
                class="mark-label"
                fill={ink.primary}>{line}</text
              >
            {/each}
          {/if}
        {/each}
        <!-- The ten longest lists, which the title counts: one line around them, on their own edges. -->
        <path
          d={layout.ring}
          fill="none"
          stroke={ink.primary}
          stroke-width={RING}
          clip-path="url(#{id}-top)"
        />
        {#if hover?.kind === "firm"}
          {@const f = hover.box}
          <rect
            x={f.x}
            y={f.y}
            width={f.w}
            height={f.h}
            fill="none"
            stroke={ink.primary}
            stroke-width="3"
          />
        {:else if hover?.kind === "tile"}
          <!-- A name on several returns: the rest of the map steps back, and its tiles stay. -->
          {#if same.length > 1}
            <rect {width} {height} fill={ink.surface} opacity="0.55" />
          {/if}
          {#each same as t, i (i)}
            <rect
              x={t.x}
              y={t.y}
              width={t.w}
              height={t.h}
              fill={fill(t)}
              stroke={ink.primary}
              stroke-width={t === hover.box ? 2.5 : 1.5}
            />
          {/each}
        {/if}
      </g>
    </svg>
  {/if}

  <div class="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
    <span>
      <span class="font-semibold">{plural(quarter.nil.length, "firm")} filed nil</span>
      <span class="text-secondary">(a square each): no client names, so no area</span>
    </span>
    {#each nil as group (group.label)}
      <span class="inline-flex flex-wrap items-center gap-[3px]">
        {#if group.label !== ""}<span class="mr-1 text-secondary">{group.label}</span>{/if}
        {#each group.firms as firm (firm.id)}
          <span
            class="size-3 border-[1.5px]"
            style:border-color={OUTCOMES.nil.colour}
            style:background-color={ink.hollow}
            role="presentation"
            data-nil
            onpointerenter={(e) => {
              pointer = undefined;
              square = {
                firm,
                at: {
                  x: e.currentTarget.offsetLeft,
                  y: e.currentTarget.offsetTop,
                  w: e.currentTarget.offsetWidth,
                  h: e.currentTarget.offsetHeight,
                },
              };
            }}
            onpointerleave={(e) => {
              if (e.pointerType === "mouse") square = undefined;
            }}
          ></span>
        {/each}
      </span>
    {/each}
  </div>

  {#if hover?.kind === "tile"}
    {@const { tile, firm } = hover.box}
    {@const by = quarter.namedBy.get(tile.key) ?? []}
    <Tip
      anchor={hover.box}
      gap={8}
      keep={same.filter((t) => t !== hover.box)}
      {width}
      height={outer}
    >
      <p class="max-w-72 text-[13px] font-semibold">{tile.name}</p>
      <p class="max-w-72 text-secondary">
        {#if by.length > 1}
          On {formatCount(by.length)} firms' returns this quarter: {by
            .map((n) => (n.name === tile.name ? n.firm.short : `${n.firm.short} (as ${n.name})`))
            .join(", ")}
        {:else}
          On no other firm's return this quarter under this name, a closing Ltd, plc or LLP aside;
          another spelling of it would not be matched
        {/if}
      </p>
      {#if tile.fundedBy !== ""}
        <p class="mt-1 line-clamp-4 max-w-72">
          <span class="text-secondary">Funded by</span>
          {tile.fundedBy}
        </p>
      {/if}
      <p class="mt-1 max-w-72 border-t border-hairline pt-1">
        <span class="text-secondary">On the return of</span>
        {firm.name}
        <span class="text-secondary"
          >({grouping === "area" ? address(firm) : where(firm)}): {plural(
            firm.tiles.length,
            "client name",
          )}, {share(firm.tiles.length, quarter.names)} of the quarter's</span
        >
      </p>
    </Tip>
  {:else if hover?.kind === "firm"}
    {@const firm = hover.box.firm}
    <Tip anchor={hover.at} gap={14} {width} height={outer}>
      <p class="max-w-72 text-[13px] font-semibold">{firm.name}</p>
      <p class="max-w-72 text-secondary">Register address: {address(firm)}</p>
      <table class="mt-1 w-full tabular-nums">
        <tbody>
          <tr>
            <td class="pr-3">Client names declared</td>
            <td class="text-right font-semibold">{formatCount(firm.tiles.length)}</td>
          </tr>
          <tr>
            <td class="pr-3">Share of the quarter's {formatCount(quarter.names)}</td>
            <td class="text-right">{share(firm.tiles.length, quarter.names)}</td>
          </tr>
          <tr>
            <td class="pr-3">Firms with a longer list, of {formatCount(quarter.firms.length)}</td>
            <td class="text-right">{formatCount(firm.longer)}</td>
          </tr>
          <tr>
            <td class="pr-3">Names on another firm's return too</td>
            <td class="text-right">{formatCount(firm.shared)}</td>
          </tr>
        </tbody>
      </table>
      {#if firm.members}
        <p class="mt-1 max-w-72 text-secondary">
          It runs the secretariats of parliamentary groups and names each organisation as a client:
          by inference their paying members, not a client book.
        </p>
      {/if}
    </Tip>
  {:else if hover?.kind === "nil"}
    <Tip anchor={hover.at} gap={6} {width} height={outer}>
      <p class="max-w-72 text-[13px] font-semibold">{hover.firm.name}</p>
      <p class="max-w-72 text-secondary">Register address: {address(hover.firm)}</p>
      <p class="mt-1 max-w-64">
        Filed a nil return for {formatQuarterMonths(quarter.quarter)}: no lobbying that the law
        counts, so no client names.
      </p>
    </Tip>
  {/if}
</div>
