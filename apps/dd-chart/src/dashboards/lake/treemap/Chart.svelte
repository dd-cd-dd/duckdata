<script lang="ts">
  import type { HierarchyNode, HierarchyRectangularNode } from "d3-hierarchy";
  import { cubicOut } from "svelte/easing";
  import { fade } from "svelte/transition";
  import { Chart, ChartClipPath, Group, Layer, Rect, Tooltip } from "layerchart";
  import { Treemap } from "layerchart/hierarchy";
  import { formatCount, formatShare } from "../format";
  import { kindLine, within } from "../hierarchy";
  import { HATCH, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { nodeFacts, TIP } from "../ui";
  import { arrange, marker } from "./layout";
  import {
    clickTarget,
    METRICS,
    valueOf,
    viewLabel,
    type Metric,
    type Pointed,
    type Tile,
  } from "./model";
  import Sync from "./Sync.svelte";

  type Node = HierarchyRectangularNode<Tile>;

  let {
    root,
    view,
    metric,
    selected,
    pointer,
    settled,
    duration,
    onhover,
    onopen,
    hidden = $bindable(0),
  }: {
    /** The whole lake, summed by `metric`. */
    root: HierarchyNode<Tile>;
    /** The node zoomed into; the lake's root when not zoomed. */
    view: HierarchyNode<Tile>;
    metric: Metric;
    /** Id of the focused table, outlined for good; "" when the focus is not a table. */
    selected: string;
    /** What the pointer or keyboard is on, on the map or in the list; id "" for nothing. */
    pointer: { readonly from: "map" | "list"; readonly id: string };
    /** False while tiles tween to a new layout; labels and highlights wait for it. */
    settled: boolean;
    duration: number;
    onhover: (id: string) => void;
    /** Open (or, for a table, select) the child of the view with this id. */
    onopen: (id: string, viaKeyboard: boolean) => void;
    /** Out: in-view tables with area too thin to see (under 1 px wide or tall). */
    hidden?: number;
  } = $props();

  const spec = $derived(METRICS[metric]);
  const label = $derived(viewLabel(view));
  /** The keyboard stop of the map: the target Tab lands on; arrow keys move it. */
  let rove = $state("");

  /** What a click on `node` does, said for the tooltip. */
  function hint(node: Node, keyboard: boolean): string {
    const target = clickTarget(node, view.data);
    if (!target) return "";
    if (target.data.kind === "table") {
      if (target.data.id === selected) return "";
      return keyboard ? `Enter selects ${target.data.name}` : "Click to select this table";
    }
    return keyboard ? `Enter opens ${target.data.name}` : `Click to open ${target.data.id}`;
  }

  function step(e: KeyboardEvent, targets: readonly Node[], index: number) {
    const moves: Readonly<Record<string, number>> = {
      ArrowRight: index + 1,
      ArrowDown: index + 1,
      ArrowLeft: index - 1,
      ArrowUp: index - 1,
      Home: 0,
      End: targets.length - 1,
    };
    const to = moves[e.key];
    const next = to === undefined ? undefined : targets[(to + targets.length) % targets.length];
    if (!next || !(e.currentTarget instanceof SVGElement)) return;
    e.preventDefault();
    rove = next.data.id;
    e.currentTarget.parentElement
      ?.querySelector<SVGElement>(`[data-treemap-target="${CSS.escape(next.data.id)}"]`)
      ?.focus();
  }
</script>

<Chart tooltipContext={{ mode: "manual" }}>
  {#snippet children({ context })}
    <Layer type="svg">
      <ChartClipPath>
        <Treemap hierarchy={root} tile="squarify" selected={view}>
          {#snippet children({ nodes }: { nodes: Node[] })}
            {@const layout = arrange(nodes, view.data, spec)}
            {@const [W, H] = [context.width, context.height]}
            {@const pointed =
              pointer.id === "" ? undefined : nodes.find((n) => n.data.id === pointer.id)}
            {@const opens = pointed && clickTarget(pointed, view.data)}
            {@const opened = opens && opens.data.kind !== "table" ? opens : undefined}
            {@const hovered =
              pointed && pointed !== opened && valueOf(pointed) > 0 ? pointed : undefined}
            {@const chosen = layout.leaves.find((l) => l.node.data.id === selected)}
            <!-- A list row washes out the map around what it names, unless that is too small to
                 see (under 36 px², or under 1 px across), when the wash would leave the map blank. -->
            {@const wash =
              pointer.from === "list" &&
              pointed &&
              (pointed.x1 - pointed.x0) * (pointed.y1 - pointed.y0) >= 36 &&
              Math.min(pointed.x1 - pointed.x0, pointed.y1 - pointed.y0) >= 1
                ? pointed.data.id
                : ""}
            {@const roving = layout.targets.some((t) => t.data.id === rove)
              ? rove
              : (layout.targets[0]?.data.id ?? "")}

            <!-- 1. Tables: fill, white hairline, hatch on raw, and their labels once settled. -->
            {#each layout.leaves as leaf (leaf.node.data.id)}
              {@const n = leaf.node}
              {@const w = n.x1 - n.x0}
              {@const h = n.y1 - n.y0}
              {@const paint = leaf.tile.node.paint}
              <Group
                x={n.x0}
                y={n.y0}
                motion={{ type: "tween", duration, easing: cubicOut }}
                class={[leaf.target && "cursor-pointer"]}
                onpointermove={(e) => {
                  context.tooltip.show(e, { node: n, keyboard: false } satisfies Pointed);
                  onhover(n.data.id);
                }}
                onpointerleave={() => {
                  // The chart hides its tooltip when the pointer leaves it; a second hide here
                  // would outlive a list row's tooltip shown just after.
                  onhover("");
                }}
                onclick={() => {
                  if (!leaf.target) return;
                  if (leaf.target.data.kind !== "table") context.tooltip.hide();
                  onopen(leaf.target.data.id, false);
                }}
              >
                <Rect
                  width={w}
                  height={h}
                  fill={paint.fill}
                  stroke={INK.surface}
                  strokeWidth={0.5}
                  motion={{ type: "tween", duration, easing: cubicOut }}
                />
                {#if paint.raw}
                  <Rect
                    width={w}
                    height={h}
                    fill={HATCH.url}
                    pointer-events="none"
                    motion={{ type: "tween", duration, easing: cubicOut }}
                  />
                {/if}
                {#if settled && leaf.name}
                  {@const at = leaf.label}
                  <!-- On a hatched tile the labels sit on a halo of the tile's own fill. -->
                  <g
                    in:fade={{ duration: 150 }}
                    fill={paint.ink}
                    stroke={paint.raw ? paint.fill : "none"}
                    stroke-width={paint.raw ? 3 : 0}
                    stroke-linejoin="round"
                    paint-order="stroke"
                    pointer-events="none"
                    class="select-none"
                  >
                    {#if leaf.value}
                      <text x={at.x} y={at.valueY} font-size={at.valueSize} opacity="0.85"
                        >{leaf.value}</text
                      >
                    {/if}
                    <text x={at.x} y={at.nameY} font-size={at.nameSize}>{leaf.name}</text>
                  </g>
                {/if}
                <!-- A light wash, not transparency, so a washed-out tile never passes for a lighter
                     dataset shade. -->
                <Rect
                  width={w}
                  height={h}
                  fill={INK.wash}
                  opacity={wash !== "" && !within(n.data.id, wash) ? 0.85 : 0}
                  class="pointer-events-none transition-opacity duration-150"
                  motion={{ type: "tween", duration, easing: cubicOut }}
                />
              </Group>
            {/each}

            <!-- 2. Dataset and source outlines: thin for deeper levels, heavy for what a click opens. -->
            {#each layout.outlines as { node: n, target } (n.data.id)}
              <Group
                x={n.x0}
                y={n.y0}
                motion={{ type: "tween", duration, easing: cubicOut }}
                class="pointer-events-none"
              >
                <Rect
                  width={n.x1 - n.x0}
                  height={n.y1 - n.y0}
                  fill="none"
                  stroke={INK.primary}
                  strokeWidth={target ? 2 : 1}
                  strokeOpacity={target ? 1 : 0.5}
                  motion={{ type: "tween", duration, easing: cubicOut }}
                />
              </Group>
            {/each}

            <!-- 3. Highlights, never under 6 × 6 px and kept inside the chart: what a click opens
                 (heavy), the pointed-at node and the focused table. -->
            {#if settled}
              {#if opened}
                {@const b = marker(opened, 1.5, W, H)}
                <rect
                  x={b.x}
                  y={b.y}
                  width={b.width}
                  height={b.height}
                  fill="none"
                  stroke={INK.primary}
                  stroke-width="3"
                  pointer-events="none"
                />
              {/if}
              {#each [chosen?.node, hovered] as n, i (i)}
                {#if n}
                  {@const b = marker(n, 1, W, H)}
                  <rect
                    x={b.x}
                    y={b.y}
                    width={b.width}
                    height={b.height}
                    fill="none"
                    stroke={INK.primary}
                    stroke-width="2"
                    pointer-events="none"
                  />
                {/if}
              {/each}
            {/if}

            <!-- 4. Name chips. -->
            {#if settled}
              {#each layout.chips as chip (chip.id)}
                <g
                  transform="translate({chip.x},{chip.y})"
                  pointer-events="none"
                  class="select-none"
                  in:fade={{ duration: 150 }}
                >
                  <rect
                    width={chip.width}
                    height={chip.height}
                    rx="3"
                    fill={INK.surface}
                    fill-opacity={chip.kind === "target" ? 0.9 : 0.8}
                  />
                  {#if chip.kind === "target"}
                    <text x="6" y="13" font-size="12" font-weight="600" fill={INK.primary}
                      >{chip.name}{#if chip.tail}<tspan
                          dx="6"
                          font-size="11"
                          font-weight="400"
                          fill={INK.secondary}>{chip.tail}</tspan
                        >{/if}</text
                    >
                  {:else}
                    <text x="6" y="12" font-size="11" font-weight="500" fill={INK.primary}
                      >{chip.name}</text
                    >
                  {/if}
                </g>
              {/each}
            {/if}

            <!-- 5. Keyboard stops, one per child of the view: one Tab stop, arrow keys move. -->
            {#each layout.targets as t, index (t.data.id)}
              {@const b = marker(t, 2, W, H)}
              {@const value = valueOf(t)}
              {@const verb = t.data.kind === "table" ? "Select" : "Open"}
              <rect
                x={b.x}
                y={b.y}
                width={b.width}
                height={b.height}
                role="button"
                tabindex={t.data.id === roving ? 0 : -1}
                data-treemap-target={t.data.id}
                aria-label="{verb} {t.data.name}: {spec.phrase(value)}, {formatShare(
                  value,
                  valueOf(view),
                )} of {label}"
                aria-pressed={t.data.kind === "table" ? t.data.id === selected : undefined}
                fill="none"
                stroke="transparent"
                pointer-events="none"
                class="outline-none focus-visible:stroke-[#191919] focus-visible:[stroke-width:3px]"
                onfocus={() => {
                  rove = t.data.id;
                  context.tooltip.show({
                    data: { node: t, keyboard: true } satisfies Pointed,
                    point: { x: b.x + b.width / 2, y: Math.min(b.y + 28, b.y + b.height / 2) },
                  });
                }}
                onblur={() => {
                  context.tooltip.hide();
                }}
                onkeydown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onopen(t.data.id, true);
                  } else step(e, layout.targets, index);
                }}
              />
            {/each}

            <Sync
              node={pointer.from === "list" ? pointed : undefined}
              width={W}
              height={H}
              hidden={layout.hidden}
              onhidden={(count: number) => (hidden = count)}
            />
          {/snippet}
        </Treemap>
      </ChartClipPath>
    </Layer>

    <Tooltip.Root contained="container" classes={TIP}>
      {#snippet children({ data }: { data: Pointed })}
        {@const node = data.node}
        {@const tile = node.data}
        {@const size = tile.size}
        <Tip
          title={tile.name}
          paint={tile.node.paint}
          sub={kindLine(tile.node)}
          comment={tile.node.comment.headline}
          facts={[
            ...nodeFacts(tile.node),
            { label: "Rows × columns", value: formatCount(size.cells) },
            { label: `Share of ${label}`, value: formatShare(valueOf(node), valueOf(view)) },
          ]}
          strong={spec.fact}
          hint={hint(node, data.keyboard)}
        />
      {/snippet}
    </Tooltip.Root>
  {/snippet}
</Chart>
