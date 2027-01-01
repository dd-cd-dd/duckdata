<script lang="ts">
  import type { HierarchyNode } from "d3-hierarchy";
  import { untrack } from "svelte";
  import { cubicOut } from "svelte/easing";
  import { fade } from "svelte/transition";
  import { Chart, ChartClipPath, Group, Layer, Rect, Tooltip } from "layerchart";
  import { Treemap } from "layerchart/hierarchy";
  import { focus } from "../focus.svelte";
  import { formatCount, formatShare } from "../format";
  import { kindLine, relative, within, type LakeNode } from "../hierarchy";
  import { HATCH, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { nodeFacts, TIP } from "../ui";
  import { CHIP_HEIGHT, chipsOf, LABEL, marker, nameFits, type Node } from "./layout";
  import { clickTarget, valueOf, viewLabel, walk, type Metric, type Pointer } from "./model";

  let {
    root,
    view,
    spec,
    selected,
    pointer = $bindable(),
  }: {
    /** The whole lake, summed by the metric. */
    root: HierarchyNode<LakeNode>;
    /** The node zoomed into; the lake's root when not zoomed. */
    view: HierarchyNode<LakeNode>;
    spec: Metric;
    /** Id of the focused table, ringed for good; "" for none. */
    selected: string;
    pointer: Pointer;
  } = $props();

  /** The keyboard stop of the map: the target Tab lands on; arrow keys move it. */
  let rove = $state("");

  const duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450;
  const motion = { type: "tween", duration, easing: cubicOut } as const;
  // Labels and rings wait for the tiles to stop moving after every zoom or metric change.
  let settledView: HierarchyNode<LakeNode> | undefined = $state.raw();
  const settled = $derived(settledView === view);
  $effect(() => {
    const next = view;
    const timer = setTimeout(() => (settledView = next), duration + 30);
    return () => {
      clearTimeout(timer);
    };
  });

  /** What a click opens or selects: one level down on the map, a list row or keyboard stop itself. */
  const opens = (node: Node) => (pointer.from === "map" ? clickTarget(node, view.data) : node);

  function hint(node: Node): string {
    const target = opens(node)?.data;
    if (!target || target.id === selected) return "";
    return `Click or press Enter to ${target.level === "table" ? "select this table" : `open ${target.id}`}`;
  }
</script>

<Chart tooltipContext={{ mode: "manual" }}>
  {#snippet children({ context })}
    <Layer type="svg">
      <ChartClipPath>
        <!-- Zooming divides by the map's size, so an unsized or hidden one (0 px) is not zoomed. -->
        <Treemap
          hierarchy={root}
          tile="squarify"
          selected={context.width > 0 && context.height > 0 ? view : null}
        >
          {#snippet children({ nodes }: { nodes: Node[] })}
            {@const [W, H] = [context.width, context.height]}
            {@const live = nodes.filter((n) => valueOf(n) > 0)}
            {@const targets = live.filter((n) => n.parent?.data === view.data)}
            {@const chips = chipsOf(live, view.data)}
            {@const find = (id: string) => nodes.find((n) => id !== "" && n.data.id === id)}
            {@const pointed = find(pointer.id)}
            <!-- A list row washes out the map around what it names, unless that is too small to see. -->
            {@const wash =
              pointer.from === "list" &&
              pointed &&
              (pointed.x1 - pointed.x0) * (pointed.y1 - pointed.y0) >= 36
                ? pointed.data.id
                : undefined}
            {@const roving = (targets.find((t) => t.data.id === rove) ?? targets[0])?.data.id}

            <!-- 1. Tables: fill, a hairline gap, hatch on raw, and their names once settled. -->
            {#each live.filter((n) => n.data.level === "table") as n (n.data.id)}
              {@const [width, height] = [n.x1 - n.x0, n.y1 - n.y0]}
              {@const { fill, raw } = n.data.paint}
              <Group
                x={n.x0}
                y={n.y0}
                {motion}
                class="cursor-pointer"
                onpointermove={(e) => {
                  context.tooltip.show(e, n);
                  pointer = { from: "map", id: n.data.id };
                }}
                onpointerleave={() => (pointer = { from: "map", id: "" })}
                onclick={() => {
                  const target = clickTarget(n, view.data);
                  if (!target) return;
                  if (target.data.level !== "table") context.tooltip.hide();
                  focus.set(target.data.id);
                }}
              >
                <Rect {width} {height} {fill} stroke={INK.surface} strokeWidth={1} {motion} />
                {#if raw}
                  <Rect {width} {height} fill={HATCH.url} pointer-events="none" {motion} />
                {/if}
                {#if settled && nameFits(n, chips, view.data)}
                  <!-- On a hatched tile the name sits on a halo of the tile's own fill. -->
                  <text
                    x={LABEL.x}
                    y={height - LABEL.up}
                    in:fade={{ duration: 150 }}
                    fill={INK.primary}
                    stroke={raw ? fill : "none"}
                    stroke-width="3"
                    stroke-linejoin="round"
                    paint-order="stroke"
                    pointer-events="none"
                    class="on-fill mark-label select-none">{n.data.name}</text
                  >
                {/if}
                <!-- A wash of the page, not transparency, so a washed-out tile never passes for another
                     source's colour. -->
                <Rect
                  {width}
                  {height}
                  fill={INK.wash}
                  opacity={wash !== undefined && !within(n.data.id, wash) ? 0.85 : 0}
                  class="pointer-events-none transition-opacity duration-150"
                  {motion}
                />
              </Group>
            {/each}

            <!-- 2. Gaps round datasets and sources, deepest first: thin, but wide for what a click opens. -->
            {#each live
              .filter((n) => n.data.level !== "table" && !within(view.data.id, n.data.id))
              .reverse() as n (n.data.id)}
              <Group x={n.x0} y={n.y0} {motion} class="pointer-events-none">
                <Rect
                  width={n.x1 - n.x0}
                  height={n.y1 - n.y0}
                  fill="none"
                  stroke={INK.surface}
                  strokeWidth={targets.includes(n) ? 4 : 2}
                  {motion}
                />
              </Group>
            {/each}

            {#if settled}
              <!-- 3. Rings: what a click opens (heavy), the pointed-at node and the focused table. -->
              {#each [pointed && opens(pointed), pointed, find(selected)] as n, i (i)}
                {#if n && valueOf(n) > 0}
                  {@const strokeWidth = i === 0 && n.data.level !== "table" ? 3 : 2}
                  <rect
                    {...marker(n, strokeWidth / 2, W, H)}
                    fill="none"
                    class="on-fill"
                    stroke={INK.primary}
                    stroke-width={strokeWidth}
                    pointer-events="none"
                  />
                {/if}
              {/each}

              <!-- 4. Name chips. -->
              {#each chips as { id, name, target, x, y, width } (id)}
                <g
                  transform="translate({x},{y})"
                  pointer-events="none"
                  class="on-fill select-none"
                  in:fade={{ duration: 150 }}
                >
                  <rect
                    {width}
                    height={CHIP_HEIGHT}
                    rx="3"
                    fill={INK.light}
                    fill-opacity={target ? 0.9 : 0.8}
                  />
                  <text
                    x="6"
                    y="13"
                    class="mark-label"
                    font-weight={target ? 600 : 500}
                    fill={INK.primary}>{name}</text
                  >
                </g>
              {/each}
            {/if}

            <!-- 5. Keyboard stops, one per child of the view: one Tab stop, arrow keys move. -->
            {#each targets as t (t.data.id)}
              {@const box = marker(t, 2, W, H)}
              {@const { id, level } = t.data}
              {@const isTable = level === "table"}
              <rect
                {...box}
                role="button"
                tabindex={id === roving ? 0 : -1}
                data-stop
                aria-label="{isTable ? 'Select' : 'Open'} {relative(
                  id,
                  view.data.id,
                )}: {spec.label} {spec.format(valueOf(t))}, {formatShare(
                  valueOf(t),
                  valueOf(view),
                )} of {viewLabel(view)}"
                aria-pressed={isTable ? id === selected : undefined}
                fill="none"
                stroke="transparent"
                pointer-events="none"
                class="on-fill outline-none focus-visible:stroke-ink focus-visible:[stroke-width:3px]"
                onfocus={() => {
                  rove = id;
                  pointer = { from: "keys", id };
                }}
                onblur={() => (pointer = { from: "keys", id: "" })}
                onkeydown={(e) => {
                  walk(e, "[data-stop]");
                  if (e.key !== "Enter" && e.key !== " ") return;
                  e.preventDefault();
                  focus.set(id);
                }}
              />
            {/each}

            {#if pointed && pointer.from !== "map"}
              <!-- A list row or keyboard stop shows its tooltip at the node's centre, so a table too small
                   to see still shows its facts. -->
              <g
                {@attach () => {
                  const { x, y, width, height } = marker(pointed, 0, W, H);
                  const point = { x: x + width / 2, y: y + height / 2 };
                  untrack(() => {
                    context.tooltip.show({ data: pointed, point });
                  });
                  return () => {
                    context.tooltip.hide();
                  };
                }}
              ></g>
            {/if}
          {/snippet}
        </Treemap>
      </ChartClipPath>
    </Layer>

    <Tooltip.Root contained="container" classes={TIP}>
      {#snippet children({ data: node }: { data: Node })}
        {@const cells = node
          .leaves()
          .reduce((total, { data: { totals } }) => total + totals.rows * totals.columns, 0)}
        <Tip
          title={relative(node.data.id, node.parent?.data.id ?? "")}
          paint={node.data.paint}
          sub={kindLine(node.data)}
          comment={node.data.comment.headline}
          facts={[
            ...nodeFacts(node.data),
            { label: "Rows × columns", value: formatCount(cells) },
            {
              label: `Share of ${viewLabel(view)}`,
              value: formatShare(valueOf(node), valueOf(view)),
            },
          ]}
          strong={spec.label}
          hint={hint(node)}
        />
      {/snippet}
    </Tooltip.Root>
  {/snippet}
</Chart>
