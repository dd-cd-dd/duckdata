<script lang="ts">
  // The quarter as a treemap, drawn by hand: a box a firm, a tile a declaration in the shade of how
  // long the firm has named it. Beside it one firm's box again at reading size, and under it the
  // firms that filed nil, which have no area to be drawn with.
  import { ink, labelInk } from "../../../palette";
  import { COLOUR, POLICY_CONNECT, TENURE, tenureOf, type Firm } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { HEAD, SMALL, STRIP, arrange, type Box } from "./layout";
  import { splitOf, type List, type Quarter, type Tile } from "./load";
  import Panel from "./Panel.svelte";

  let { quarter }: { quarter: Quarter } = $props();

  let width = $state(0);
  let frameWidth = $state(0);
  let frameHeight = $state(0);
  const buttons = $state<(HTMLButtonElement | undefined)[]>([]);
  const phone = $derived(frameWidth < 600);
  const height = $derived(phone ? 360 : 560);
  const layout = $derived(arrange(quarter.lists, Math.max(1, width), height, phone));
  const small = $derived(quarter.lists.filter((l) => l.tiles.length <= SMALL));

  const isPolicyConnect = (list: List): boolean => list.firm.id === POLICY_CONNECT.id;
  // The firm whose names the panel writes out: the one picked, or at rest the longest list that is
  // a client list (Policy Connect's is a membership list).
  let picked = $state<string>();
  const chosen = $derived(
    quarter.lists.find((l) => l.firm.id === picked) ??
      quarter.lists.find((l) => !isPolicyConnect(l)) ??
      quarter.lists[0],
  );

  type Hover =
    | { readonly kind: "tile"; readonly tile: Tile }
    | { readonly kind: "firm"; readonly list: List }
    | { readonly kind: "nil"; readonly firm: Firm };
  let hover = $state.raw<Hover>();
  /** Where the pointer is in the whole chart, whose top left is the map's too. */
  let pointer = $state.raw({ x: 0, y: 0 });
  function move(e: PointerEvent & { readonly currentTarget: HTMLElement }): void {
    const box = e.currentTarget.getBoundingClientRect();
    pointer = { x: e.clientX - box.left, y: e.clientY - box.top };
    if (!(e.target instanceof HTMLButtonElement)) return;
    // On the map: a tile, else the label or the edge of a firm's box.
    const under = (b: Box): boolean =>
      pointer.x >= b.x - 1 &&
      pointer.x <= b.x + b.w &&
      pointer.y >= b.y - 1 &&
      pointer.y <= b.y + b.h;
    const firm = layout.firms.find(under);
    const tile = firm?.tiles.find(under);
    if (tile !== undefined) hover = { kind: "tile", tile: tile.item };
    else if (firm !== undefined) hover = { kind: "firm", list: firm.list };
  }
  /** A finger does not leave as a mouse does: a tap elsewhere, or Escape, puts its tooltip away. */
  const leave = (e: PointerEvent): void => {
    if (e.pointerType === "mouse") hover = undefined;
  };

  /** The boxes ringed: the firm in the panel, and every tile of the client name under the pointer. */
  const ringed = $derived<Box[]>([
    ...layout.firms.filter((f) => f.list === chosen),
    ...layout.firms.flatMap((f) =>
      f.tiles.filter((t) => hover?.kind === "tile" && t.item.name === hover.tile.name),
    ),
  ]);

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

  function rows(on: Hover): TipRow[] {
    if (on.kind === "nil")
      return [{ label: `Nil return for ${formatQuarter(quarter.quarter)}: no client named` }];
    if (on.kind === "firm")
      return [
        { label: "Client names", value: formatCount(on.list.tiles.length) },
        ...splitOf(on.list.tiles).map((bin) => ({ ...bin, value: formatCount(bin.count) })),
        ...(isPolicyConnect(on.list)
          ? [{ label: "Appears to name the members of parliamentary groups as clients" }]
          : []),
      ];
    const { firm, quarters, first, also, fundedBy } = on.tile;
    return [
      { label: `On the return of ${firm.short}` },
      {
        label: "Named for",
        value: plural(quarters, "quarter"),
        colour: tenureOf(quarters).colour,
      },
      { label: "First named", value: formatQuarter(first) },
      ...(also === "" ? [] : [{ label: `Also named by ${also}` }]),
      ...(fundedBy === ""
        ? []
        : [
            {
              label: `Funded by: ${fundedBy.length > 140 ? `${fundedBy.slice(0, 139)}…` : fundedBy}`,
            },
          ]),
    ];
  }
</script>

<svelte:document
  onpointerdown={(e: PointerEvent) => {
    if (!(e.target instanceof Element && e.target.closest("[data-held]"))) hover = undefined;
  }}
  onkeydown={(e: KeyboardEvent) => {
    if (e.key === "Escape") hover = undefined;
  }}
/>

<div class="font-chart space-y-3">
  <Key
    label="For how many quarters the firm has named the client name"
    items={[...TENURE, { label: "Nil return", colour: COLOUR.nil }]}
  />
  <div
    class="relative grid gap-x-5 gap-y-4 lg:grid-cols-[52fr_48fr]"
    role="presentation"
    bind:clientWidth={frameWidth}
    bind:clientHeight={frameHeight}
    onpointermove={move}
    onpointerdown={move}
  >
    <div class="min-w-0 space-y-2">
      <div
        bind:clientWidth={width}
        class="relative touch-pan-y"
        style:height="{height}px"
        role="group"
        aria-label="Treemap of the {plural(quarter.declarations, 'declaration')} for {formatQuarter(
          quarter.quarter,
        )}: a box a firm, sized by the client names on its return, a tile a name, darker the longer the firm has named it. A box is a button that writes out its names."
        data-held
        onpointerleave={leave}
      >
        {#if width > 0}
          <svg {width} {height} class="absolute inset-0 block" aria-hidden="true">
            {#each layout.firms.flatMap((f) => f.tiles) as t, i (i)}
              <rect
                x={t.x}
                y={t.y}
                width={t.w}
                height={t.h}
                fill={tenureOf(t.item.quarters).colour}
              />
            {/each}
          </svg>
          <p
            class="mark-label pointer-events-none absolute w-full truncate"
            style:top="{layout.block}px"
            style:line-height="{HEAD - 3}px"
          >
            <span class="font-semibold">Firms naming 1 to {SMALL}:</span>
            <span class="text-secondary">
              {plural(small.length, "firm")}, {plural(small.flatMap((l) => l.tiles).length, "name")}
            </span>
          </p>
          {#each layout.firms as f, i (f.list.firm.id)}
            {@const coral = isPolicyConnect(f.list)}
            <button
              bind:this={buttons[i]}
              type="button"
              class="firm absolute cursor-pointer"
              style:left="{f.x}px"
              style:top="{f.y}px"
              style:width="{f.w}px"
              style:height="{f.h}px"
              style:box-shadow={coral
                ? `inset 0 0 0 2px ${COLOUR.policyConnect}`
                : `inset 0 0 0 1px ${ink.axis}`}
              tabindex={f.list === chosen ? 0 : -1}
              aria-pressed={f.list === chosen}
              aria-label="{f.list.firm.short}: {plural(
                f.list.tiles.length,
                'client name',
              )}. {splitOf(f.list.tiles)
                .map((bin) => `${bin.label}: ${formatCount(bin.count)}`)
                .join(', ')}"
              onfocus={() => (picked = f.list.firm.id)}
              onclick={() => (picked = f.list.firm.id)}
              onkeydown={(e) => {
                step(e, i);
              }}
            >
              {#if f.strip}
                <span
                  class="mark-label pointer-events-none absolute inset-x-0 top-0 flex gap-1 px-1"
                  style:line-height="{STRIP}px"
                  style:background-color={coral ? COLOUR.policyConnect : undefined}
                  style:color={coral ? labelInk(COLOUR.policyConnect) : ink.primary}
                >
                  <span class="truncate">{f.list.firm.short}</span>
                  <span class="font-semibold">{formatCount(f.list.tiles.length)}</span>
                </span>
              {/if}
            </button>
          {/each}
          {#each ringed as b, i (i)}
            <span
              class="pointer-events-none absolute"
              style:left="{b.x}px"
              style:top="{b.y}px"
              style:width="{b.w}px"
              style:height="{b.h}px"
              style:outline="2px solid {ink.primary}"
            ></span>
          {/each}
        {/if}
      </div>
      <p class="text-xs">{plural(quarter.nil.length, "more firm")} filed a nil return</p>
      <div class="flex flex-wrap" role="presentation">
        {#each quarter.nil as firm (firm.id)}
          <!-- The clear border widens what the pointer can hit. -->
          <span
            class="h-3 w-2 border-x border-y-3 border-transparent bg-clip-padding"
            style:background-color={COLOUR.nil}
            role="presentation"
            data-held
            onpointerenter={() => (hover = { kind: "nil", firm })}
            onpointerleave={leave}
          ></span>
        {/each}
      </div>
    </div>
    {#if chosen !== undefined}
      <Panel
        list={chosen}
        quarter={quarter.quarter}
        onenter={(tile: Tile) => (hover = { kind: "tile", tile })}
        onleave={leave}
      />
    {/if}
    {#if hover !== undefined}
      <Tip {...pointer} gap={14} width={frameWidth} height={frameHeight}>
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

<style>
  .firm:focus-visible {
    outline: 2px solid var(--ink);
    outline-offset: 3px;
  }
</style>
