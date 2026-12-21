<script lang="ts">
  // The compression chart's size key and frame; Plot draws inside it.
  import { Chart } from "layerchart";
  import { scaleLog } from "d3-scale";
  import { focus } from "../focus.svelte";
  import { formatBytesShort, logTicks } from "../format";
  import { relative, type SchemaNode } from "../hierarchy";
  import { INK } from "../palette";
  import { labelWidth } from "./layout";
  import Plot from "./Plot.svelte";
  import {
    MIN_RADIUS,
    bubbleRadius,
    floorBytes,
    type CompressionPoint,
    type LakeTotals,
    type Mode,
  } from "./model";

  let {
    points,
    mode,
    scope,
    selected,
    lake,
    pointed,
  }: {
    /** Every bubble of the mode, in scope or not. */
    points: readonly CompressionPoint[];
    mode: Mode;
    scope: SchemaNode;
    /** The selected table's id, or "". */
    selected: string;
    lake: LakeTotals;
    /** The key of the table-view row under the pointer or keyboard, or "". */
    pointed: string;
  } = $props();

  // Largest first, so small bubbles are drawn over big ones.
  const drawn = $derived(points.toSorted((a, b) => b.bytes - a.bytes));
  const maxBytes = $derived(drawn[0]?.bytes ?? 1);
  const minBytes = $derived(drawn.at(-1)?.bytes ?? 1);
  const padding = { left: 44, right: 16, top: 36, bottom: 48 };
  let frameWidth = $state(0);
  const plotWidth = $derived(frameWidth - padding.left - padding.right);
  // The x domain leaves room right of the largest bubble (at most a quarter of the plot) for the
  // two largest bubbles' names beside them, which also keeps the space above and left of them for
  // the next largest. With every dataset labelled, it also leaves room left of the smallest for its
  // name; otherwise it starts at the decade below the smallest. ×5 until the frame is measured.
  const xDomain = $derived.by((): [number, number] => {
    const room = (p: CompressionPoint | undefined) =>
      p === undefined
        ? 0
        : bubbleRadius(p.bytes, maxBytes, plotWidth) +
          8 +
          labelWidth(relative(p.key, scope.id), 600);
    const right = Math.min(plotWidth / 4, Math.max(room(drawn[0]), room(drawn[1])));
    const left = mode === "dataset" ? Math.min(plotWidth / 4, room(drawn.at(-1))) : 0;
    const [lo, hi] = [Math.log10(minBytes), Math.log10(maxBytes)];
    if (plotWidth <= 0) return [10 ** Math.floor(lo), maxBytes * 5];
    const perDecade = (plotWidth - left - right) / Math.max(hi - lo, 1);
    const from = Math.min(Math.floor(lo), lo - left / perDecade);
    return from < Math.floor(lo)
      ? [10 ** from, 10 ** (hi + right / perDecade)]
      : [10 ** from, 10 ** (from + ((hi - from) * plotWidth) / (plotWidth - right))];
  });
  const yDomain = $derived<[number, number]>([Math.min(0, ...points.map((p) => p.saved)), 1]);
  // Up to the largest size: none out in the labels' headroom, where no bubble can be.
  const xTicks = $derived(
    logTicks(
      [xDomain[0], maxBytes],
      (plotWidth * Math.log10(maxBytes / xDomain[0])) / Math.log10(xDomain[1] / xDomain[0]),
      [10, 100, 1000],
      [1, 10, 100],
    ),
  );
  const radius = (bytes: number) => bubbleRadius(bytes, maxBytes, plotWidth);
  // Everything at or under `floor` is drawn at the smallest size, so the key shows that dot with
  // its threshold, then whichever of 1 GB and 10 GB are drawn larger than it.
  const floor = $derived(floorBytes(maxBytes, plotWidth));
  const sizeKey = $derived([1e9, 1e10].filter((bytes) => radius(bytes) > MIN_RADIUS + 1));
</script>

<!-- At least as tall as its 10 GB size circle, so the loading placeholder can reserve its height. -->
<div class="font-chart flex min-h-[58px] flex-wrap items-center gap-x-2 gap-y-1 tick">
  <svg width={2 * MIN_RADIUS + 2} height={2 * MIN_RADIUS + 2} aria-hidden="true">
    <circle
      cx={MIN_RADIUS + 1}
      cy={MIN_RADIUS + 1}
      r={MIN_RADIUS}
      fill="none"
      stroke={INK.secondary}
    />
  </svg>
  <span>≤ {formatBytesShort(floor)}</span><span class="sr-only"
    >: every smaller bubble is drawn at this size</span
  >
  {#each sizeKey as bytes (bytes)}
    <svg
      class="ml-2"
      width={2 * radius(bytes) + 2}
      height={2 * radius(bytes) + 2}
      aria-hidden="true"
    >
      <circle
        cx={radius(bytes) + 1}
        cy={radius(bytes) + 1}
        r={radius(bytes)}
        fill="none"
        stroke={INK.secondary}
      />
    </svg>
    <span>{formatBytesShort(bytes)}</span>
  {/each}
  <span class="ml-2">area = on-disk size</span>
</div>

<div
  bind:clientWidth={frameWidth}
  class="font-chart relative h-[400px] cursor-pointer outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink sm:h-[480px]"
>
  <!-- Kept across focus changes, so the keyboard slider keeps its focus through a drill-down; Plot
       moves the step and tooltip to the new bubbles. -->
  <Chart
    data={[...drawn]}
    x="bytes"
    y="saved"
    xScale={scaleLog()}
    {xDomain}
    {yDomain}
    {padding}
    tooltipContext={{
      mode: "quadtree",
      radius: 40,
      onclick: (_: MouseEvent, { data }: { data: CompressionPoint }) => {
        focus.set(data.key);
      },
    }}
  >
    <Plot {drawn} {mode} {scope} {selected} {lake} {xDomain} {yDomain} {xTicks} {pointed} />
  </Chart>
</div>
