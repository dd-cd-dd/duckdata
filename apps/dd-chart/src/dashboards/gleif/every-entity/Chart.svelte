<script lang="ts">
  // A treemap seen one group at a time, with two levels of it drawn: its groups, and lightly the
  // groups inside each. Areas are the counts and nothing else: the gaps are drawn over the edges of
  // the tiles, and there is no header or least size to take room from them. So the small are small:
  // a click or Enter opens a group, the arrow keys reach every one, and those with no label are
  // listed under the chart. The tiles are rects, laid out by d3-hierarchy.
  import { hierarchy, treemap } from "d3-hierarchy";
  import { ink, labelInk } from "../../../palette";
  import { COLOUR } from "../data";
  import { formatCompact, formatCount, formatPercent, plural, textWidth } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import { REMAINDER, type Group, type Tone } from "./load";
  import { formatShare } from "./words";

  let {
    root,
    key,
  }: {
    root: Group;
    /** The colours of this split; none where all is one. */
    key: readonly KeyItem[];
  } = $props();

  const INKS = {
    entity: labelInk(COLOUR.entity),
    fund: labelInk(COLOUR.fund),
    parent: labelInk(COLOUR.parent),
    foreign: labelInk(COLOUR.foreign),
    // The grey is as light as the colours on either background.
    context: labelInk(COLOUR.entity),
  } as const satisfies Record<Tone, string>;

  /** The groups opened one inside the other, the root left out. */
  let opened = $state.raw<readonly Group[]>([]);
  const path = $derived([root, ...opened]);
  const open = $derived(opened.at(-1) ?? root);

  /** What was asked about lies elsewhere in a new width, so a change of it puts that away. */
  let width = $state(0);
  function resize(to: number): void {
    width = to;
    at = undefined;
  }
  const HEIGHT = 480;

  interface Box {
    readonly x: number;
    readonly y: number;
    readonly w: number;
    readonly h: number;
  }
  interface Tile extends Box {
    readonly group: Group;
  }
  /**
   * The groups inside one, in their order, over its box. A remainder has an end of the box to itself:
   * squarify wants the largest first, and leaves slivers beside one that is large and last.
   */
  function layOut(group: Group, { x, y, w, h }: Box): Tile[] {
    const rest = group.inside.find((g) => g.id === REMAINDER);
    if (rest !== undefined) {
      const share = rest.entities / group.entities;
      const [across, down] = w > h ? [w * (1 - share), h] : [w, h * (1 - share)];
      return [
        ...layOut(
          { ...group, inside: group.inside.filter((g) => g !== rest) },
          { x, y, w: across, h: down },
        ),
        w > h
          ? { group: rest, x: x + across, y, w: w - across, h }
          : { group: rest, x, y: y + down, w, h: h - down },
      ];
    }
    if (group.inside.length === 0) return [];
    const tree = hierarchy(group, (g) => (g === group ? g.inside : [])).sum((g) =>
      g === group ? 0 : g.entities,
    );
    return treemap<Group>()
      .size([w, h])(tree)
      .leaves()
      .map((d) => ({
        group: d.data,
        x: x + d.x0,
        y: y + d.y0,
        w: d.x1 - d.x0,
        h: d.y1 - d.y0,
      }));
  }

  const LEADING = 15;
  const INSET = 5;
  /** `text` in as few lines as `room` px allow, broken between words; none if a word is too wide. */
  function wrapped(text: string, room: number): string[] {
    const lines: string[] = [];
    for (const word of text.split(" ")) {
      const last = lines.at(-1);
      if (last !== undefined && textWidth(`${last} ${word}`) <= room)
        lines[lines.length - 1] = `${last} ${word}`;
      else lines.push(word);
    }
    return lines.every((line) => textWidth(line) <= room) ? lines : [];
  }
  /** The fullest label of `group` a box has room for: its name, and its count and share or either in brief. */
  function label(group: Group, { w, h }: Box, bold: boolean): readonly string[] {
    // Bold is a little wider than the text measured.
    const room = (w - 2 * INSET) / (bold ? 1.05 : 1);
    const count = formatCount(group.entities);
    const share = formatPercent(group.entities / open.entities);
    const name = wrapped(group.label, room);
    return (
      [
        ...(bold ? [[group.label, `${count} (${share})`]] : []),
        [group.label, count],
        ...(name.length > 0 ? [[...name, formatCompact(group.entities)], name] : []),
      ].find(
        (lines) =>
          lines.length * LEADING + INSET <= h && lines.every((line) => textWidth(line) <= room),
      ) ?? []
    );
  }

  /**
   * The groups in view, each with its label and the parts it is drawn in. The label goes on the first
   * part, with that part's own under it. Where only the group has room for it, and it is all one
   * colour, the group is drawn whole.
   */
  const tiles = $derived(
    layOut(open, { x: 0, y: 0, w: width, h: HEIGHT }).map((tile) => {
      const parts = layOut(tile.group, tile);
      const [first] = parts;
      const heading = label(tile.group, first ?? tile, true);
      const whole = first === undefined || parts.every((p) => p.group.tone === tile.group.tone);
      if (heading.length === 0 && whole)
        return { ...tile, heading: label(tile.group, tile, true), parts: [] };
      const taken = heading.length * LEADING + 4;
      return {
        ...tile,
        heading,
        parts: parts.map((part, i) => {
          const top = i === 0 ? taken : 0;
          return {
            ...part,
            top,
            text:
              heading.length === 0
                ? []
                : label(part.group, { ...part, h: Math.max(0, part.h - top) }, false),
          };
        }),
      };
    }),
  );
  type Drawn = (typeof tiles)[number];
  const unlabelled = $derived(tiles.filter((t) => t.heading.length === 0));
  /** How many of them are listed. */
  const LISTED = 6;

  /** A square of a round number of entities, some 9 to 20 px wide: the scale of the view. */
  const scale = $derived.by(() => {
    const side = (n: number): number => Math.sqrt((n / open.entities) * width * HEIGHT);
    const n =
      [5e5, 2e5, 1e5, 5e4, 2e4, 1e4, 5e3, 2e3, 1e3, 500, 200, 100, 50, 20, 10, 5, 2].find(
        (many) => side(many) <= 20,
      ) ?? 1;
    return { n, side: side(n) };
  });

  /** The group asked about, and the part of it under the pointer, with the point if there is one. */
  let at = $state.raw<{
    readonly tile: Drawn;
    readonly part?: Tile;
    readonly by: "mouse" | "finger" | "keys" | "list";
    readonly x: number;
    readonly y: number;
  }>();
  const middle = (tile: Drawn, by: "keys" | "list") => ({
    tile,
    by,
    x: tile.x + tile.w / 2,
    y: tile.y + tile.h / 2,
  });

  let box = $state<HTMLElement>();
  let finger = false;
  /** What is at the pointer: a tile too small to hit if one is within 4 px, else the one under it. */
  function hit(e: MouseEvent): typeof at {
    if (box === undefined) return undefined;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left, e.clientY - bounds.top];
    const within = (t: Box, slack: number): boolean =>
      x >= t.x - slack && x < t.x + t.w + slack && y >= t.y - slack && y < t.y + t.h + slack;
    const tile =
      tiles.find((t) => Math.min(t.w, t.h) < 8 && within(t, 0)) ??
      tiles.find((t) => Math.min(t.w, t.h) < 8 && within(t, 4)) ??
      tiles.find((t) => within(t, 0));
    if (tile === undefined) return undefined;
    const part = tile.parts.find((p) => within(p, 0));
    return { tile, ...(part === undefined ? {} : { part }), by: finger ? "finger" : "mouse", x, y };
  }

  /** Opens a group, or goes back to one of `path`; by keyboard, on to the tile that is next asked about. */
  function show(next: readonly Group[], keys: boolean): void {
    const left = opened[next.length];
    opened = next;
    const tile = tiles.find((t) => t.group === left) ?? tiles[0];
    at = keys && tile !== undefined ? middle(tile, "keys") : undefined;
  }
  /** Opens the group of `tile`, if it is split. */
  function enter(tile: Drawn, keys: boolean): void {
    if (tile.group.inside.length > 0) show([...opened, tile.group], keys);
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) at = undefined;
  }
  function onkeydown(e: KeyboardEvent) {
    // Those of the browser, such as Alt and Left to go back a page.
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const now = at === undefined ? -1 : tiles.indexOf(at.tile);
    const last = tiles.length - 1;
    const steps: Partial<Record<string, number>> = {
      ArrowDown: now + 1,
      ArrowRight: now + 1,
      ArrowUp: now - 1,
      ArrowLeft: now - 1,
      PageDown: now + 10,
      PageUp: now - 10,
      Home: 0,
      End: last,
    };
    const to = steps[e.key];
    if (to !== undefined) {
      const tile = tiles[Math.max(0, Math.min(last, to))];
      if (tile !== undefined) at = middle(tile, "keys");
    } else if ((e.key === "Enter" || e.key === " ") && at !== undefined) enter(at.tile, true);
    else if (e.key === "Escape" && at !== undefined) at = undefined;
    else if ((e.key === "Escape" || e.key === "Backspace") && opened.length > 0)
      show(opened.slice(0, -1), true);
    else return;
    e.preventDefault();
  }

  const tip = $derived.by(
    (): {
      title: string;
      sub?: string;
      rows: readonly { readonly label: string; readonly value?: string }[];
    } => {
      if (at === undefined) return { title: "", rows: [] };
      const { tile, part, by } = at;
      const { label: title, entities, meaning } = part?.group ?? tile.group;
      const holder = part === undefined ? open : tile.group;
      const parts = tile.group.inside.length;
      return {
        title,
        ...(part === undefined ? {} : { sub: `in “${tile.group.label}”` }),
        rows: [
          ...(meaning === undefined ? [] : [{ label: meaning }]),
          { label: "Entities", value: formatCount(entities) },
          ...(holder === root
            ? []
            : [
                {
                  label: `Share of “${holder.label}”`,
                  value: formatShare(entities / holder.entities),
                },
              ]),
          { label: "Share of all entities", value: formatShare(entities / root.entities) },
          ...(parts === 0
            ? []
            : [
                {
                  label: `${{ mouse: "Click", finger: "Tap again", keys: "Press Enter", list: "Select" }[by]} to open ${part === undefined ? "its" : "all"} ${plural(parts, "part")}`,
                },
              ]),
        ],
      };
    },
  );
  const spoken = $derived(
    at?.by === "keys"
      ? `${tip.title}: ${tip.rows.map((r) => (r.value === undefined ? r.label : `${r.label} ${r.value}`)).join(", ")}`
      : "",
  );
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

{#snippet lines(text: readonly string[], x: number, y: number, tone: Tone, weight: number)}
  <text class="mark-label tabular-nums" fill={INKS[tone]} font-weight={weight}>
    {#each text as line, i (i)}
      <tspan x={x + INSET} y={y + 16 + i * LEADING}>{line}</tspan>
    {/each}
  </text>
{/snippet}

<div class="font-chart space-y-3">
  {#if key.length > 0}<Key label="What a tile's entities are" items={key} />{/if}

  <div class="space-y-1.5">
    <div class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-sm">
      <nav aria-label="Groups opened">
        <ol class="flex flex-wrap items-center gap-x-1.5">
          {#each path as group, i (i)}
            <li>
              {#if i > 0}<span class="mr-1 text-secondary" aria-hidden="true">›</span>{/if}
              <!-- The last stays a button, so that the one pressed to come back keeps the focus. -->
              <button
                type="button"
                class={[
                  "rounded-sm py-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink",
                  i === opened.length ? "font-semibold" : "cursor-pointer underline",
                ]}
                aria-current={i === opened.length ? "true" : undefined}
                onclick={() => {
                  show(opened.slice(0, i), false);
                }}>{group.label}</button
              >
              {#if i === opened.length}
                <span class="text-secondary tabular-nums">{formatCount(group.entities)}</span>
              {/if}
            </li>
          {/each}
        </ol>
      </nav>
      {#if width > 0}
        <p class="flex items-center gap-1.5 text-xs text-secondary">
          <span
            class="inline-block shrink-0 border border-ink"
            style:width="{scale.side}px"
            style:height="{scale.side}px"
          ></span>
          {plural(scale.n, "entity", "entities")}
        </p>
      {/if}
    </div>

    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <div
      class="relative outline-offset-4 focus-visible:outline-2 focus-visible:outline-ink"
      style:height="{HEIGHT}px"
      style:cursor={at !== undefined && at.tile.group.inside.length > 0 ? "pointer" : "default"}
      bind:this={box}
      bind:clientWidth={() => width, resize}
      role="application"
      aria-roledescription="treemap"
      aria-label="{open.label}: {formatCount(open.entities)} entities in {plural(
        tiles.length,
        'group',
      )}, each a tile as large as its number of entities. The arrow keys step through them, Enter opens one that is split, and Backspace goes back; the table view has every one."
      tabindex="0"
      onpointerdown={(e) => {
        finger = e.pointerType !== "mouse";
      }}
      onpointermove={(e) => {
        if (e.pointerType === "mouse") {
          finger = false;
          at = hit(e);
        }
      }}
      onclick={(e) => {
        const next = hit(e);
        // A finger has no hover, so its first tap asks and its second opens.
        if (next !== undefined && (!finger || at?.tile === next.tile)) {
          at = next;
          enter(next.tile, false);
        } else at = next;
      }}
      onpointerleave={(e) => {
        if (e.pointerType === "mouse") at = undefined;
      }}
      {onkeydown}
      onblur={() => (at = undefined)}
    >
      {#if width > 0}
        <svg {width} height={HEIGHT} class="block overflow-visible" aria-hidden="true">
          <!-- The smallest last, so that a neighbour's gap does not cover them. -->
          {#each tiles as { group, heading, parts, ...tile } (group.id)}
            {@const gap = Math.min(2.5, tile.w / 4, tile.h / 4)}
            {#each parts.length > 0 ? parts : [{ ...tile, group, top: 0, text: [] }] as part (part.group.id)}
              <rect
                x={part.x}
                y={part.y}
                width={part.w}
                height={part.h}
                fill={COLOUR[part.group.tone]}
                stroke={ink.surface}
                stroke-width={Math.min(0.75, part.w / 6, part.h / 6)}
              />
              {@render lines(part.text, part.x, part.y + part.top, part.group.tone, 400)}
            {/each}
            <rect
              x={tile.x}
              y={tile.y}
              width={tile.w}
              height={tile.h}
              fill="none"
              stroke={ink.surface}
              stroke-width={gap}
            />
            {@render lines(heading, tile.x, tile.y, (parts[0]?.group ?? group).tone, 600)}
            <!-- What the largest are, where nothing else is drawn in them. -->
            {#if group.meaning !== undefined && parts.length === 0 && heading.length === 2 && tile.h > 90 && textWidth(group.meaning) + 2 * INSET <= tile.w}
              {@render lines([group.meaning], tile.x, tile.y + 2 * LEADING + 4, group.tone, 400)}
            {/if}
          {/each}
          {#if at !== undefined}
            {#if at.part !== undefined}
              <rect
                x={at.part.x}
                y={at.part.y}
                width={at.part.w}
                height={at.part.h}
                fill="none"
                stroke={ink.primary}
              />
            {/if}
            <rect
              x={at.tile.x - 1}
              y={at.tile.y - 1}
              width={at.tile.w + 2}
              height={at.tile.h + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="2.5"
            />
          {/if}
        </svg>
      {/if}
      <p class="sr-only" role="status">{spoken}</p>
      {#if at !== undefined}
        <Tip
          x={at.x}
          y={at.y}
          gap={at.by === "mouse" || at.by === "finger" ? 14 : Math.min(at.tile.w / 2, 40) + 8}
          {width}
          height={HEIGHT}
        >
          <TipRows {...tip} />
        </Tip>
      {/if}
    </div>

    {#if unlabelled.length > 0}
      <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-xs">
        <span class="text-secondary">Not labelled:</span>
        {#each unlabelled.slice(0, LISTED) as tile (tile.group.id)}
          <button
            type="button"
            class={[
              "cursor-pointer rounded-sm py-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink",
              tile.group.inside.length > 0 && "underline",
            ]}
            onpointerenter={(e) => {
              if (e.pointerType === "mouse") at = middle(tile, "list");
            }}
            onpointerleave={(e) => {
              if (e.pointerType === "mouse") at = undefined;
            }}
            onfocus={() => (at = middle(tile, "list"))}
            onblur={() => (at = undefined)}
            onclick={(e) => {
              if (tile.group.inside.length === 0) {
                at = middle(tile, "list");
                return;
              }
              box?.focus({ preventScroll: true });
              // A click with no pointer is a key's.
              enter(tile, e.detail === 0);
            }}
            >{tile.group.label}
            <span class="text-secondary tabular-nums">{formatCount(tile.group.entities)}</span
            ></button
          >
        {/each}
        {#if unlabelled.length > LISTED}
          <span class="text-secondary"
            >and {formatCount(unlabelled.length - LISTED)} more, in the table</span
          >
        {/if}
      </p>
    {/if}
  </div>
</div>
