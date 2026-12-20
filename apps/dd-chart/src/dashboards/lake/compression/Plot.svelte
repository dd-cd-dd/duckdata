<script lang="ts">
  // Everything drawn inside the Chart: it reads the chart's typed state from context.
  import { untrack } from "svelte";
  import { AnnotationLine, Axis, Svg, Tooltip, getChartContext } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { focus } from "../focus.svelte";
  import { formatBytes, formatBytesShort, formatCount, formatRatio, formatShare } from "../format";
  import { kindLine, relative, within, type SchemaNode } from "../hierarchy";
  import { HATCH, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { TIP, nodeFacts } from "../ui";
  import {
    FONT_SIZE,
    LINE_HEIGHT,
    clusters,
    enclosing,
    placeLabels,
    placeReference,
    type Candidate,
  } from "./layout";
  import {
    RATIO_TICKS,
    bubbleRadius,
    formatLakeRatio,
    formatSavedTick,
    labelCandidates,
    labelDetail,
    type CompressionPoint,
    type LakeTotals,
    type Mode,
  } from "./model";

  let {
    drawn,
    mode,
    scope,
    selected,
    lake,
    xDomain,
    yDomain,
    xTicks,
    pointed,
  }: {
    /** Every bubble of the mode, largest first; those outside the scope are faded. */
    drawn: readonly CompressionPoint[];
    mode: Mode;
    scope: SchemaNode;
    /** The selected table's id, or "". */
    selected: string;
    lake: LakeTotals;
    xDomain: [number, number];
    yDomain: [number, number];
    xTicks: readonly number[];
    /** The key of the table-view row under the pointer or keyboard, or "". */
    pointed: string;
  } = $props();

  const context = getChartContext<CompressionPoint>();
  const yTicks = RATIO_TICKS.map((r) => 1 - 1 / r);

  // Our own typed scales over the Chart's exact domains (LayerChart does not nice() them), for the
  // marks, the rings and label placement in plot pixels.
  const xs = $derived(scaleLog().domain(xDomain).range([0, context.width]));
  const ys = $derived(scaleLinear().domain(yDomain).range([context.height, 0]));
  const maxBytes = $derived(drawn[0]?.bytes ?? 1);

  const member = (p: CompressionPoint) => within(p.key, scope.id);
  const circles = $derived(
    drawn.map((p) => ({
      point: p,
      key: p.key,
      x: xs(p.bytes),
      y: ys(p.saved),
      r: bubbleRadius(p.bytes, maxBytes, context.width),
    })),
  );
  const hovered = $derived(circles.find((c) => c.point === context.tooltip.data));
  const ringed = $derived(circles.find((c) => c.key === selected));
  const lakeLabel = $derived(`whole lake ${formatLakeRatio(lake.ratio)}`);
  const visible = $derived(circles.filter((c) => member(c.point)));
  // Outside the scope: drawn faded, in grey, and still hoverable, so labels keep off them too.
  const faded = $derived(circles.filter((c) => !member(c.point)));
  const lakeY = $derived(ys(lake.saved));
  const lakeBox = $derived(placeReference(visible, faded, lakeLabel, lakeY, context.width));
  const name = (p: CompressionPoint) => relative(p.key, scope.id);
  const range = (values: readonly number[], format: (n: number) => string) => {
    const [lo, hi] = [format(Math.min(...values)), format(Math.max(...values))];
    return lo === hi ? lo : `${lo}–${hi}`;
  };
  const candidates = $derived(labelCandidates(drawn, mode, scope, selected));
  const singles = $derived(
    candidates.flatMap(({ point: p, need }): Candidate[] => {
      const c = visible.find((c) => c.point === p);
      return c
        ? [
            {
              ...c,
              members: [c.key],
              name: name(p),
              detail: labelDetail(p),
              need,
            },
          ]
        : [];
    }),
  );
  // A tight cluster of one dataset's tables gets one label with its ranges when no member could be
  // labelled alone: by their shared name prefix (the yearly OEWS dumps oesm11all … oesm25all), or
  // else by the dataset (data.ffiec.hmda's 1–2 GB tables). Only clusters with a candidate in them,
  // in candidate order; a focused dataset labels its own tables, so there only prefixes count. The
  // count says how many of the prefix's (or dataset's) tables the cluster holds. The selected table
  // is left out of every cluster, so it keeps a label of its own; a cluster holding another
  // must-have is a must-have.
  const families = $derived(
    mode === "dataset"
      ? []
      : clusters(
          visible.filter((c) => c.key !== selected).map((c) => ({ ...c, group: c.point.dataset })),
        )
          .map((keys) => visible.filter((c) => keys.includes(c.key)))
          .map((members) => ({
            members,
            rank: candidates.findIndex(({ point }) => members.some((m) => m.point === point)),
          }))
          .filter(({ rank }) => rank >= 0)
          .toSorted((a, b) => a.rank - b.rank)
          .flatMap(({ members }): Candidate[] => {
            const points = members.map((m) => m.point);
            const prefix = points
              .map((q) => q.node.name)
              .reduce((pre, t) => {
                let n = 0;
                while (n < pre.length && pre[n] === t[n]) n++;
                return pre.slice(0, n);
              });
            const [first] = points;
            const inDataset = scope.level === "dataset";
            if (!first || (prefix.length < 2 && inDataset)) return [];
            const siblings = visible.filter(
              (c) =>
                c.point.dataset === first.dataset &&
                (prefix.length < 2 || c.point.node.name.startsWith(prefix)),
            ).length;
            const k = points.length;
            const dataset = relative(first.dataset, scope.id);
            const stem = inDataset ? `${prefix}*` : `${dataset}.${prefix}*`;
            return [
              {
                ...enclosing(members),
                key: `family:${first.key}`,
                members: members.map((m) => m.key),
                need: candidates.some(
                  ({ point, need }) => need === "must" && members.some((m) => m.point === point),
                )
                  ? "must"
                  : "may",
                name:
                  prefix.length < 2
                    ? k < siblings
                      ? `${String(k)} of ${String(siblings)} tables in ${dataset}`
                      : `${dataset} · ${String(k)} tables`
                    : `${stem} · ${k < siblings ? `${String(k)} of ${String(siblings)}` : String(k)} tables`,
                detail: `${range(
                  points.map((q) => q.bytes),
                  formatBytes,
                )} · ${range(
                  points.map((q) => q.ratio),
                  formatRatio,
                )}`,
              },
            ];
          }),
  );
  const labels = $derived(
    context.width > 0
      ? placeLabels(
          visible,
          faded,
          singles,
          families,
          [lakeBox],
          // The reference line: labels sit above or below it, never across it.
          [{ x: 0, y: lakeY - 2, width: context.width, height: 4 }],
          context.width,
          context.height,
        )
      : [],
  );

  // Keyboard: a visually hidden range input steps through the in-scope bubbles by size. The step is
  // kept by key, so a change of focus keeps the keyboard on the same bubble.
  const steps = $derived(drawn.filter(member).toSorted((a, b) => a.bytes - b.bytes));
  let steppedTo = $state<CompressionPoint>();
  const stepped = $derived(steps.find((p) => p.key === steppedTo?.key) ?? steps[0]);
  let input = $state<HTMLInputElement>();
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Enter" && stepped) {
      steppedTo = stepped;
      focus.set(stepped.key);
    }
  }
  // A new set of bubbles (a mode switch, a focus change) keeps the chart, and with it the slider's
  // keyboard focus. The slider moves to the same bubble, or else to its dataset's largest bubble
  // (into an opened dataset's biggest table, back out to the dataset itself), and the tooltip
  // follows it; for a mouse user, a tooltip on a bubble that is gone is hidden.
  $effect(() => {
    const now = steps;
    untrack(() => {
      if (input !== undefined && document.activeElement === input) {
        const next =
          now.find((p) => p.key === steppedTo?.key) ??
          now.findLast((p) => p.dataset === steppedTo?.dataset) ??
          now.at(-1);
        steppedTo = next;
        if (next) context.tooltip.show({ data: next });
      } else if (!drawn.some((p) => p === context.tooltip.data)) context.tooltip.hide();
    });
  });
  // A table-view row under the pointer or keyboard shows its bubble's tooltip and ring.
  let fromRow = false;
  $effect(() => {
    const key = pointed;
    untrack(() => {
      const point = drawn.find((p) => p.key === key);
      if (point) {
        context.tooltip.show({ data: point });
        fromRow = true;
      } else if (fromRow) {
        context.tooltip.hide();
        fromRow = false;
      }
    });
  });
</script>

<input
  bind:this={input}
  class="sr-only"
  type="range"
  min="0"
  max={Math.max(0, steps.length - 1)}
  step="1"
  value={stepped ? steps.indexOf(stepped) : 0}
  aria-label="Bubbles by on-disk size: arrow keys step through them, Enter focuses the page on one"
  aria-valuetext={stepped
    ? `${stepped.key}, ${formatBytes(stepped.bytes)} on disk, ${formatRatio(stepped.ratio)}, ${formatShare(stepped.saved, 1)} saved`
    : "no bubbles"}
  oninput={(e) => {
    const point = steps[e.currentTarget.valueAsNumber];
    if (!point) return;
    steppedTo = point;
    context.tooltip.show({ data: point });
  }}
  onfocus={() => {
    // Show the bubble the slider announces before the first step, so Home at the start still shows one.
    if (stepped) context.tooltip.show({ data: stepped });
  }}
  onblur={() => {
    context.tooltip.hide();
  }}
  {onkeydown}
/>
<Svg>
  <Axis
    placement="bottom"
    grid
    rule
    ticks={[...xTicks]}
    format={formatBytesShort}
    label="On disk (log scale)"
  />
  <Axis
    placement="left"
    grid
    rule
    ticks={yTicks}
    format={formatSavedTick}
    label="Saved by Snappy · ratio"
  />
  <AnnotationLine y={lake.saved} props={{ line: { stroke: INK.mixed, strokeWidth: 1 } }} />
  <!-- Bubbles outside the scope are grey context, under the coloured ones. -->
  {#each [...faded, ...visible] as c (c.key)}
    {@const paint = c.point.node.paint}
    {@const inScope = member(c.point)}
    <g data-key={c.key}>
      <circle
        cx={c.x}
        cy={c.y}
        r={c.r}
        fill={inScope ? paint.fill : INK.track}
        stroke={inScope ? INK.primary : INK.axis}
        stroke-width="0.75"
      />
      {#if paint.raw && inScope}
        <circle cx={c.x} cy={c.y} r={c.r - 0.375} fill={HATCH.url} pointer-events="none" />
      {/if}
    </g>
  {/each}
  {#each [ringed, hovered] as ring, i (i)}
    {#if ring}
      <circle
        cx={ring.x}
        cy={ring.y}
        r={ring.r + 3}
        fill="none"
        stroke={INK.primary}
        stroke-width="2"
        pointer-events="none"
      />
    {/if}
  {/each}
  <text
    x={lakeBox.x}
    y={lakeBox.y + LINE_HEIGHT - 3}
    font-size={FONT_SIZE}
    fill={INK.secondary}
    paint-order="stroke"
    stroke={INK.surface}
    stroke-width="3"
    stroke-linejoin="round"
    pointer-events="none">{lakeLabel}</text
  >
  {#each labels as l (l.key)}
    {#if l.leader}
      <g stroke={INK.primary} stroke-opacity="0.7" pointer-events="none">
        <line {...l.leader} stroke-width="1" />
        <circle cx={l.leader.x1} cy={l.leader.y1} r="1.5" fill={INK.primary} stroke="none" />
      </g>
    {/if}
    <text
      data-label={l.key}
      x={l.x}
      y={l.y}
      text-anchor={l.anchor}
      font-size={FONT_SIZE}
      fill={INK.primary}
      paint-order="stroke"
      stroke={INK.surface}
      stroke-width="3"
      stroke-linejoin="round"
      pointer-events="none"
    >
      <tspan x={l.x} dy={LINE_HEIGHT - 3} font-weight="600">{l.name}</tspan>
      <tspan x={l.x} dy={LINE_HEIGHT} fill={INK.secondary}>{l.detail}</tspan>
    </text>
  {/each}
</Svg>
<Tooltip.Root x="data" y="data" xOffset={12} yOffset={12} classes={TIP}>
  {#snippet children({ data }: { data: CompressionPoint })}
    {@const node = data.node}
    {@const here = circles.find((c) => c.point === data)}
    {@const also = here
      ? circles.filter((c) => c.point !== data && Math.hypot(c.x - here.x, c.y - here.y) <= 1)
      : []}
    <Tip
      title={node.name}
      paint={node.paint}
      sub={kindLine(node)}
      comment={node.comment.headline}
      facts={[
        ...nodeFacts(node),
        { label: "Compression", value: formatRatio(data.ratio) },
        { label: "Saved", value: `${formatShare(data.saved, 1)} of encoded bytes` },
        { label: "Before Snappy", value: `≈ ${formatBytes(data.before)}` },
        ...(data.measuredRows > 0
          ? [{ label: "Per row", value: formatBytes(data.bytes / data.measuredRows) }]
          : []),
        {
          label: "Footers read",
          value:
            data.sampledFiles < data.files
              ? `${formatCount(data.sampledFiles)} of ${formatCount(data.files)}`
              : `all ${formatCount(data.files)}`,
        },
      ]}
      strong="Compression"
      hint={node.level === "table"
        ? data.key === selected
          ? ""
          : "Click to select this table"
        : `Click to open ${data.key}`}
    >
      {#if also.length > 0}
        <p class="mt-1 max-w-xs text-xs whitespace-normal text-secondary">
          Also here: {also.map((c) => c.key).join(", ")}
        </p>
      {/if}
    </Tip>
  {/snippet}
</Tooltip.Root>
