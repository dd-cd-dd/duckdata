<script lang="ts">
  import { untrack } from "svelte";
  import { AnnotationLine, Axis, Chart, Svg, Tooltip } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { focus } from "../focus.svelte";
  import {
    formatBytes,
    formatBytesShort,
    formatCount,
    formatRatio,
    formatShare,
    logTicks,
  } from "../format";
  import { kindLine, relative, within, type SchemaNode } from "../hierarchy";
  import { HATCH, INK } from "../palette";
  import { textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { TIP } from "../ui";
  import type { Bubble } from "./load";

  let {
    bubbles,
    scope,
    selected,
    lakeSaved,
    pointed,
  }: {
    /** Largest first, so small bubbles are drawn over big ones; those outside the scope are grey. */
    bubbles: readonly Bubble[];
    scope: SchemaNode;
    /** The selected table's id, or "". */
    selected: string;
    lakeSaved: number;
    /** The node id of the table-view row under the pointer or keyboard, or "". */
    pointed: string;
  } = $props();

  let frameWidth = $state(0);
  let frameHeight = $state(0);
  const padding = { left: 44, right: 16, top: 36, bottom: 48 };
  const width = $derived(Math.max(1, frameWidth - padding.left - padding.right));
  const height = $derived(Math.max(1, frameHeight - padding.top - padding.bottom));

  // Area is linear in bytes, up to a radius of 28 px (14 px on a phone); every bubble of `floor`
  // bytes or fewer is drawn at MIN_RADIUS, so the smallest stay visible.
  const MIN_RADIUS = 5;
  const maxBytes = $derived(bubbles[0]?.bytes ?? 1);
  const floor = $derived.by(() => {
    const largest = Math.min(28, Math.max(14, width / 36));
    return Number((maxBytes * (MIN_RADIUS / largest) ** 2).toPrecision(1));
  });
  const radius = (bytes: number) => MIN_RADIUS * Math.sqrt(Math.max(1, bytes / floor));

  // From the decade below the smallest bubble, with room for names right of the largest.
  const xDomain = $derived.by((): [number, number] => {
    const from = 10 ** Math.floor(Math.log10(bubbles.at(-1)?.bytes ?? 1));
    return [from, maxBytes * (maxBytes / from) ** 0.15];
  });
  const yDomain = $derived<[number, number]>([Math.min(0, ...bubbles.map((b) => b.saved)), 1]);
  const xs = $derived(scaleLog().domain(xDomain).range([0, width]));
  const ys = $derived(scaleLinear().domain(yDomain).range([height, 0]));

  // Grey context first, under the coloured bubbles.
  const circles = $derived(
    bubbles
      .map((b) => ({
        bubble: b,
        id: b.node.id,
        x: xs(b.bytes),
        y: ys(b.saved),
        r: radius(b.bytes),
        inScope: within(b.node.id, scope.id),
      }))
      .sort((a, b) => Number(a.inScope) - Number(b.inScope)),
  );
  const ringed = $derived(circles.find((c) => c.id === selected));

  // The whole-lake line's name, then the largest bubbles', the selected table's first of all. Each
  // goes at the first of its spots that is inside the plot and clear of the line, the names already
  // placed and every other bubble. One too long for that is tried as its last part alone, and the
  // tooltip names the rest.
  const MOST_NAMES = 25;
  const LINE_HEIGHT = 15;
  const labels = $derived.by(() => {
    const placed: { id: string; text: string; x: number; y: number; w: number }[] = [];
    const lineY = ys(lakeSaved);
    const firstFree = (id: string, w: number, spots: readonly [number, number][]) =>
      spots.find(
        ([x, y]) =>
          x >= 0 &&
          x + w <= width &&
          y >= 0 &&
          y + LINE_HEIGHT <= height &&
          (y >= lineY || y + LINE_HEIGHT <= lineY) &&
          !placed.some(
            (p) => x < p.x + p.w + 6 && p.x < x + w + 6 && Math.abs(y - p.y) < LINE_HEIGHT,
          ) &&
          !circles.some((c) => {
            const dx = c.x - Math.max(x, Math.min(c.x, x + w));
            const dy = c.y - Math.max(y, Math.min(c.y, y + LINE_HEIGHT));
            return c.id !== id && Math.hypot(dx / 2, dy) < c.r + 6;
          }),
      );
    const lake = `Whole lake ${formatShare(lakeSaved, 1)}`;
    const lakeWidth = textWidth(lake, 400, TEXT.markLabel);
    const [x, y] = firstFree("", lakeWidth, [
      [width - lakeWidth - 6, lineY - LINE_HEIGHT - 3],
      [width - lakeWidth - 6, lineY + 3],
    ]) ?? [6, lineY + 3];
    placed.push({ id: "", text: lake, x, y, w: lakeWidth });
    const named = circles
      .filter((c) => c.inScope)
      .sort((a, b) => Number(b.id === selected) - Number(a.id === selected))
      .slice(0, MOST_NAMES);
    for (const { id, x, y, r, bubble } of named)
      for (const text of [relative(id, scope.id), bubble.node.name]) {
        const w = textWidth(text, 600, TEXT.markLabel);
        const spot = firstFree(id, w, [
          [x + r + 4, y - LINE_HEIGHT / 2],
          [x - r - 4 - w, y - LINE_HEIGHT / 2],
          ...[x - w / 2, x - r, x + r - w]
            .map((left) => Math.max(0, Math.min(left, width - w)))
            .flatMap((left): [number, number][] => [
              [left, y - r - 4 - LINE_HEIGHT],
              [left, y + r + 4],
            ]),
        ]);
        if (!spot) continue;
        placed.push({ id, text, x: spot[0], y: spot[1], w });
        break;
      }
    return placed;
  });

  // A visually hidden range input steps the keyboard through the bubbles in scope, largest first. A
  // change of focus or mode keeps it on the same node, or on the largest bubble inside or around it.
  const steps = $derived(bubbles.filter((b) => within(b.node.id, scope.id)));
  let steppedTo = $state("");
  const stepped = $derived(
    steps.find((b) => b.node.id === steppedTo) ??
      steps.find((b) => within(b.node.id, steppedTo) || within(steppedTo, b.node.id)) ??
      steps[0],
  );
  let onSlider = $state(false);
</script>

<div class="font-chart flex min-h-[58px] flex-wrap items-center gap-x-2 gap-y-1 tick">
  {#each [floor, maxBytes] as bytes, i (i)}
    {@const r = radius(bytes)}
    <svg width={2 * r + 2} height={2 * r + 2} aria-hidden="true">
      <circle cx={r + 1} cy={r + 1} {r} fill="none" stroke={INK.secondary} />
    </svg>
    <span class="mr-2">{i === 0 ? `≤ ${formatBytesShort(bytes)}` : formatBytes(bytes)}</span>
  {/each}
  <span>area = on-disk size</span>
</div>

<div
  bind:clientWidth={frameWidth}
  bind:clientHeight={frameHeight}
  class="font-chart relative h-[400px] cursor-pointer outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink sm:h-[480px]"
>
  <input
    class="sr-only"
    type="range"
    min="0"
    max={steps.length - 1}
    value={stepped ? steps.indexOf(stepped) : 0}
    aria-label="Bubbles, largest first: arrow keys step through them, Enter focuses the page on one"
    aria-valuetext={stepped &&
      `${stepped.node.id}, ${formatBytes(stepped.bytes)} on disk, ${formatShare(stepped.saved, 1)} saved`}
    oninput={(e) => (steppedTo = steps[e.currentTarget.valueAsNumber]?.node.id ?? "")}
    onfocus={() => (onSlider = true)}
    onblur={() => (onSlider = false)}
    onkeydown={(e) => {
      if (e.key !== "Enter" || !stepped) return;
      steppedTo = stepped.node.id;
      focus.set(steppedTo);
    }}
  />
  <Chart
    data={bubbles}
    x="bytes"
    y="saved"
    xScale={scaleLog()}
    {xDomain}
    {yDomain}
    {padding}
    tooltipContext={{
      mode: "quadtree",
      radius: 40,
      onclick: (_: MouseEvent, { data }: { data: Bubble }) => {
        focus.set(data.node.id);
      },
    }}
  >
    {#snippet children({ context })}
      <Svg>
        <Axis
          placement="bottom"
          grid
          rule
          ticks={logTicks([xDomain[0], maxBytes], xs(maxBytes), [10, 100, 1000], [1, 10, 100])}
          format={formatBytesShort}
          classes={{ tickLabel: "tick" }}
          tickLabelProps={{ dy: 11 }}
        />
        <Axis
          placement="left"
          grid
          rule
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          format={(share: number) => formatShare(share, 1)}
          classes={{ tickLabel: "tick" }}
        />
        <text x={width / 2} y={height + 40} text-anchor="middle" class="axis-title"
          >Size on disk (log scale)</text
        >
        <!-- The tooltip shows the table-view row pointed at, else the slider's bubble. A new set of
             bubbles reruns this, hiding a tooltip left on one that is gone. -->
        <g
          {@attach () => {
            const data =
              bubbles.find((b) => b.node.id === pointed) ?? (onSlider ? stepped : undefined);
            untrack(() => {
              if (data) context.tooltip.show({ data });
              else context.tooltip.hide();
            });
          }}
        ></g>
        <text x={-padding.left} y="-16" class="axis-title">Share saved by compression</text>
        <AnnotationLine y={lakeSaved} props={{ line: { stroke: INK.mixed, strokeWidth: 1 } }} />
        {#each circles as { bubble, id, x, y, r, inScope } (id)}
          <circle
            cx={x}
            cy={y}
            {r}
            fill={inScope ? bubble.node.paint.fill : INK.track}
            stroke={INK.surface}
            stroke-width="0.75"
          />
          {#if bubble.node.paint.raw && inScope}
            <circle cx={x} cy={y} r={r - 0.375} fill={HATCH.url} />
          {/if}
        {/each}
        {#each [ringed, circles.find((c) => c.bubble === context.tooltip.data)] as ring, i (i)}
          {#if ring}
            <circle
              cx={ring.x}
              cy={ring.y}
              r={ring.r + 3}
              fill="none"
              stroke={INK.primary}
              stroke-width="2"
            />
          {/if}
        {/each}
        {#each labels as { id, text, x, y } (id)}
          <text
            {x}
            y={y + LINE_HEIGHT - 3}
            class="mark-label"
            font-weight={id === "" ? 400 : 600}
            fill={id === "" ? INK.secondary : INK.primary}
            paint-order="stroke"
            stroke={INK.surface}
            stroke-width="3"
            stroke-linejoin="round">{text}</text
          >
        {/each}
      </Svg>
      <Tooltip.Root x="data" y="data" xOffset={12} yOffset={12} classes={TIP}>
        {#snippet children({ data }: { data: Bubble })}
          {@const { node, bytes, before, saved, codecs, sampled } = data}
          {@const under = circles.filter(
            (c) => c.bubble !== data && Math.hypot(c.x - xs(bytes), c.y - ys(saved)) <= 1,
          )}
          <Tip
            title={node.name}
            paint={node.paint}
            sub={kindLine(node)}
            comment={node.comment.headline}
            facts={[
              { label: "On disk", value: formatBytes(bytes) },
              {
                label: "Saved",
                value: `${formatShare(saved, 1)} (${formatRatio(before / bytes)})`,
              },
              { label: "Before compression", value: `≈ ${formatBytes(before)}` },
              { label: "Codec", value: codecs },
              { label: "Rows", value: formatCount(node.totals.rows) },
              { label: "Per row", value: formatBytes(bytes / node.totals.rows) },
              ...(sampled < node.totals.files
                ? [
                    {
                      label: "Sampled",
                      value: `${formatCount(sampled)} of ${formatCount(node.totals.files)} files`,
                    },
                  ]
                : []),
            ]}
            hint={node.level !== "table"
              ? `Click to open ${node.id}`
              : node.id === selected
                ? ""
                : "Click to select this table"}
          >
            {#if under.length > 0}
              <p class="mt-1 max-w-xs text-xs whitespace-normal text-secondary">
                Also here: {under.map((c) => c.id).join(", ")}
              </p>
            {/if}
          </Tip>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
