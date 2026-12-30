<script lang="ts">
  // The quarter as a treemap on d3's layout, drawn by hand: a box a firm, a tile a declaration in
  // the shade of how long the firm has named it. Beside it one firm's box again at reading size,
  // and under it the firms that filed nil, which have no area to be drawn with.
  import { ink, labelInk } from "../../../palette";
  import { COLOUR, TENURE, tenureOf, type Firm } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { SQUARE, SQUARE_STEP } from "../ZeroBand.svelte";
  import { HEAD, INSET, STRIP, arrange, byName, type Box, type FirmBox } from "./layout";
  import type { List, Quarter, Tile } from "./load";
  import Panel from "./Panel.svelte";

  let { quarter }: { quarter: Quarter } = $props();

  let innerWidth = $state(0);
  let width = $state(0);
  let frameWidth = $state(0);
  let frameHeight = $state(0);
  let map = $state<HTMLDivElement>();
  const buttons = $state<(HTMLButtonElement | undefined)[]>([]);
  // A phone's map is shorter, and its panel a list; the two sit side by side from 1024 px.
  const phone = $derived(innerWidth < 640);
  const height = $derived(phone ? 360 : 560);
  const layout = $derived(arrange(quarter, Math.max(1, width), height, phone));
  /** Every tile of a client name, in whichever boxes it sits. */
  const tilesOf = $derived(byName(layout.firms));

  // The firm whose names the panel writes out: the one picked, or at rest the longest list that is
  // a client list (Policy Connect's is a membership list).
  let picked = $state<string>();
  const chosen = $derived(
    quarter.lists.find((l) => l.firm.id === picked) ??
      quarter.lists.find((l) => !l.policyConnect) ??
      quarter.lists[0],
  );
  const chosenBox = $derived(layout.firms.find((f) => f.list === chosen));

  type Hover =
    | { readonly kind: "tile"; readonly tile: Tile }
    | { readonly kind: "firm"; readonly list: List }
    | { readonly kind: "nil"; readonly firm: Firm };
  // Where the pointer is in the whole chart, for the tooltip, and on the map, where what is under it
  // is found again when the map is laid out anew. `held` is what it is on outside the map: a tile
  // of the panel or a nil square.
  let pointer = $state.raw<{ readonly x: number; readonly y: number }>();
  let spot = $state.raw<{ readonly x: number; readonly y: number }>();
  let held = $state.raw<Hover>();
  /** What is at a point of the map: a tile, else the label or the edge of a firm's box. */
  function at(x: number, y: number): Hover | undefined {
    const inside = (b: Box, slack: number): boolean =>
      x >= b.x - slack && x < b.x + b.w + slack && y >= b.y - slack && y < b.y + b.h + slack;
    const box = layout.firms.find((f) => inside(f, 1));
    const tile = box?.tiles.find((t) => inside(t, 0.5));
    return tile !== undefined
      ? { kind: "tile", tile: tile.tile }
      : box !== undefined
        ? { kind: "firm", list: box.list }
        : undefined;
  }
  const hover = $derived(held ?? (spot === undefined ? undefined : at(spot.x, spot.y)));
  const same = $derived(hover?.kind === "tile" ? (tilesOf.get(hover.tile.name) ?? []) : []);

  type Pointed = PointerEvent & { readonly currentTarget: HTMLElement };
  const within = (e: Pointed): { readonly x: number; readonly y: number } => {
    const box = e.currentTarget.getBoundingClientRect();
    return { x: e.clientX - box.left, y: e.clientY - box.top };
  };
  // A finger does not leave as a mouse does: a tap anywhere off the map, the panel's tiles and the
  // squares, or Escape, puts the tooltip away.
  function away(e: PointerEvent): void {
    if (!(e.target instanceof Element)) return;
    if (map?.contains(e.target) !== true) spot = undefined;
    if (e.target.closest("[data-held]") === null) held = undefined;
  }
  function escape(e: KeyboardEvent): void {
    if (e.key !== "Escape") return;
    spot = undefined;
    held = undefined;
  }
  /** The arrow keys move through the boxes, longest list first; the box in focus is the one shown. */
  function step(e: KeyboardEvent, index: number): void {
    const last = layout.firms.length - 1;
    const moves: Readonly<Record<string, number>> = {
      ArrowRight: index + 1,
      ArrowDown: index + 1,
      ArrowLeft: index - 1,
      ArrowUp: index - 1,
      Home: 0,
      End: last,
    };
    const to = moves[e.key];
    if (to === undefined) return;
    e.preventDefault();
    buttons[Math.max(0, Math.min(last, to))]?.focus();
  }

  const KEY = [...TENURE, { label: "Nil return", colour: COLOUR.nil }];
  const split = (
    counts: readonly number[],
  ): { readonly label: string; readonly value: string; readonly colour: string }[] =>
    TENURE.map((bin, i) => ({
      label: bin.label,
      value: formatCount(counts[i] ?? 0),
      colour: bin.colour,
    }));
  /** A text of any length, cut for a tooltip. */
  const clip = (text: string): string =>
    text.length > 140 ? `${text.slice(0, 139).trimEnd()}…` : text;
  const rows = (found: Hover): TipRow[] =>
    found.kind === "tile"
      ? [
          { label: `On the return of ${found.tile.firm.short}` },
          {
            label: "Named for",
            value: plural(found.tile.quarters, "quarter"),
            colour: tenureOf(found.tile.quarters).colour,
          },
          { label: "First for", value: formatQuarter(found.tile.first) },
          ...(found.tile.also.length === 0
            ? []
            : [{ label: `Also named by ${found.tile.also.map((f) => f.short).join(", ")}` }]),
          ...(found.tile.fundedBy === ""
            ? []
            : [{ label: `Funded by: ${clip(found.tile.fundedBy)}` }]),
        ]
      : found.kind === "firm"
        ? [
            { label: "Client names", value: formatCount(found.list.tiles.length) },
            ...split(found.list.split),
            ...(found.list === quarter.lists[0]
              ? [{ label: `The longest list for ${formatQuarter(quarter.quarter)}` }]
              : []),
          ]
        : [{ label: `Nil return for ${formatQuarter(quarter.quarter)}: no client named` }];
  const said = (list: List): string =>
    `${list.firm.short}: ${plural(list.tiles.length, "client name")}, ${TENURE.map(
      (bin, i) =>
        `${formatCount(list.split[i] ?? 0)} for ${i === 0 ? "the " : ""}${bin.label.toLowerCase()}`,
    ).join(", ")}`;
</script>

<svelte:window bind:innerWidth />
<svelte:document onpointerdown={away} onkeydown={escape} />

{#snippet label(f: FirmBox)}
  {#if f.strip}
    {@const coral = f.list.policyConnect}
    <span
      class="mark-label pointer-events-none absolute inset-x-0 top-0 overflow-hidden whitespace-nowrap"
      style:height="{STRIP}px"
      style:line-height="{STRIP}px"
      style:padding-left="{INSET}px"
      style:background-color={coral ? COLOUR.policyConnect : undefined}
      style:color={coral ? labelInk(COLOUR.policyConnect) : ink.primary}
    >
      {f.label}
      {#if f.counted}<span class="font-semibold">{formatCount(f.list.tiles.length)}</span>{/if}
    </span>
  {/if}
{/snippet}

<div class="font-chart space-y-3">
  <Key label="For how many quarters the firm has named the client name" items={KEY} />
  <div
    class="relative grid gap-x-5 gap-y-4 lg:grid-cols-[52fr_48fr]"
    role="presentation"
    bind:clientWidth={frameWidth}
    bind:clientHeight={frameHeight}
    onpointermove={(e) => (pointer = within(e))}
    onpointerdown={(e) => (pointer = within(e))}
  >
    <div class="min-w-0 space-y-2">
      <div
        bind:this={map}
        bind:clientWidth={width}
        class="relative touch-pan-y"
        style:height="{height}px"
        role="group"
        aria-label="Treemap of the {formatCount(
          quarter.declarations,
        )} declarations for {formatQuarter(
          quarter.quarter,
        )}: a box a firm, sized by the client names on its return, a tile a name, darker the longer the firm has named it. A box is a button that writes out its names."
        onpointermove={(e) => {
          spot = within(e);
          held = undefined;
        }}
        onpointerdown={(e) => {
          spot = within(e);
          held = undefined;
        }}
        onpointerleave={(e) => {
          if (e.pointerType === "mouse") spot = undefined;
        }}
      >
        {#if width > 0}
          <svg {width} {height} class="absolute inset-0 block" aria-hidden="true">
            {#each layout.firms as f (f.list.firm.id)}
              {#each f.tiles as t, i (i)}
                <rect
                  x={t.x}
                  y={t.y}
                  width={t.w}
                  height={t.h}
                  fill={tenureOf(t.tile.quarters).colour}
                />
              {/each}
            {/each}
          </svg>
          {#if layout.block !== undefined}
            {@const b = layout.block}
            <p
              class="mark-label pointer-events-none absolute overflow-hidden whitespace-nowrap"
              style:left="{b.x}px"
              style:top="{b.y}px"
              style:width="{b.w}px"
              style:line-height="{HEAD - 3}px"
            >
              <span class="font-semibold">{b.label}</span>
              {#if b.counts !== ""}<span class="text-secondary">{b.counts}</span>{/if}
            </p>
          {/if}
          {#each layout.firms as f, i (f.list.firm.id)}
            <button
              bind:this={buttons[i]}
              type="button"
              class="firm absolute block cursor-pointer text-left"
              style:left="{f.x}px"
              style:top="{f.y}px"
              style:width="{f.w}px"
              style:height="{f.h}px"
              style:box-shadow={f.list.policyConnect
                ? `inset 0 0 0 2px ${COLOUR.policyConnect}`
                : `inset 0 0 0 1px ${ink.axis}`}
              tabindex={f.list === chosen ? 0 : -1}
              aria-pressed={f.list === chosen}
              aria-label={said(f.list)}
              onfocus={() => (picked = f.list.firm.id)}
              onclick={() => (picked = f.list.firm.id)}
              onkeydown={(e) => {
                step(e, i);
              }}
            >
              {@render label(f)}
            </button>
          {/each}
          {#if chosenBox !== undefined}
            {@render ring(chosenBox, 2)}
          {/if}
          {#each same as t, i (i)}
            {@render ring(t, 2)}
          {/each}
        {/if}
      </div>
      <div class="space-y-1 text-xs">
        <p>
          {plural(quarter.nil.length, "more firm")} filed a nil return
        </p>
        <div class="flex flex-wrap" role="presentation">
          {#each quarter.nil as firm (firm.id)}
            <span
              class="grid h-3 place-items-center"
              style:width="{SQUARE_STEP}px"
              role="presentation"
              data-held
              onpointerenter={() => {
                spot = undefined;
                held = { kind: "nil", firm };
              }}
              onpointerleave={(e) => {
                if (e.pointerType === "mouse") held = undefined;
              }}
            >
              <span
                class="block"
                style:width="{SQUARE}px"
                style:height="{SQUARE}px"
                style:background-color={COLOUR.nil}
              ></span>
            </span>
          {/each}
        </div>
      </div>
    </div>
    {#if chosen !== undefined}
      <Panel
        list={chosen}
        quarter={quarter.quarter}
        {phone}
        onenter={(tile: Tile) => {
          spot = undefined;
          held = { kind: "tile", tile };
        }}
        onleave={() => (held = undefined)}
      />
    {/if}
    {#if hover !== undefined && pointer !== undefined}
      <Tip x={pointer.x} y={pointer.y} gap={14} width={frameWidth} height={frameHeight}>
        <TipRows
          title={hover.kind === "tile"
            ? hover.tile.name
            : hover.kind === "firm"
              ? hover.list.firm.short
              : hover.firm.short}
          rows={rows(hover)}
        />
      </Tip>
    {/if}
  </div>
</div>

{#snippet ring(b: Box, line: number)}
  <span
    class="pointer-events-none absolute"
    style:left="{b.x - line}px"
    style:top="{b.y - line}px"
    style:width="{b.w + 2 * line}px"
    style:height="{b.h + 2 * line}px"
    style:border="{line}px solid {ink.primary}"
  ></span>
{/snippet}

<style>
  .firm:focus-visible {
    outline: 2px solid var(--ink);
    outline-offset: 3px;
  }
</style>
