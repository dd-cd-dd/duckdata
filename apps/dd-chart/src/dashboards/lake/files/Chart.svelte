<script lang="ts">
  import { tick, untrack } from "svelte";
  import { Chart, Layer, Tooltip } from "layerchart";
  import { scaleBand, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { focus } from "../focus.svelte";
  import { formatBytes, formatCount, formatRatio, logTicks } from "../format";
  import { HATCH, INK, type Paint } from "../palette";
  import { textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { TIP, type Fact } from "../ui";
  import type { Placed, Row, View } from "./model";

  // `selected` is the focused node's id: a table's row keeps a tint while it is the focus.
  let { view, selected }: { view: View; selected: string } = $props();

  let width = $state(0);
  const id = $props.id();

  // Narrow pages drop the gutter and shorten label prefixes rather than squeeze the plot.
  const wide = $derived(width >= 640);
  const step = $derived(Math.min(64, Math.max(22, Math.floor(480 / view.rows.length))));
  const band = $derived(step * 0.88);
  const prefix = (row: Row) => (wide ? row.dim : row.short);
  const weight = (row: Row) => (row.key === selected ? 600 : 400);
  const [top, bottom] = [24, 48];
  const plotHeight = $derived(view.rows.length * step);

  // The chart has no horizontal padding: LayerChart's band hit rects span its x range, so with
  // the labels and the gutter inside that range a whole row, label to file count, hovers and clicks
  // as one. The plot's own log scale keeps clear of both, and every mark is drawn with it.
  // The label column fits the longest row name, after an 8 px swatch and its gap.
  const x0 = $derived(
    26 +
      Math.max(
        ...view.rows.map((row) =>
          textWidth(`${prefix(row)}${row.strong}`, weight(row), TEXT.markLabel),
        ),
      ),
  );
  const x1 = $derived(Math.max(x0 + 1, width - (wide ? 60 : 8)));
  const x = $derived(scaleLog().domain(view.domain).range([x0, x1]));
  const centre = (row: Row) => (view.rows.indexOf(row) + 0.5) * step;

  /** A run of a row's outline as a closed path, mirrored about its centre. */
  function outline(run: readonly (readonly [number, number])[], cy: number): string {
    const side = (sign: number) =>
      run.map(([v, d]) => `${x(v).toFixed(1)},${(cy + (sign * d * band) / 2).toFixed(1)}`);
    return `M${[...side(-1), ...side(1).reverse()].join("L")}Z`;
  }

  /** A mark's fills, bottom up: the raw layer is hatched over its colour. */
  const fills = (paint: Paint) => (paint.raw ? [paint.fill, HATCH.url] : [paint.fill]);

  /**
   * Dots shrink and fade as a row fills, so a handful of files read as beads and a thousand as a
   * haze; a file where its row is sparse (a tail, a lone outlier) keeps a bold dot whatever the count.
   */
  const dot = (row: Row, p: Placed) =>
    row.placed.length < 50 || p.local < 0.15
      ? { r: 2.25, opacity: 0.7 }
      : row.placed.length < 500
        ? { r: 1.75, opacity: 0.5 }
        : { r: 1.25, opacity: 0.35 };

  /** The tooltip's facts of the file nearest the pointer. */
  const fileFacts = (row: Row, { file, x }: Placed): Fact[] => [
    ...(file.table === row.key ? [] : [{ label: "Table", value: file.table }]),
    { label: "On disk", value: formatBytes(file.bytes) },
    {
      label: "Rows",
      value:
        formatCount(file.rows) +
        (file.rowGroups > 1 ? ` in ${formatCount(file.rowGroups)} row groups` : ""),
    },
    ...(view.relative ? [{ label: "÷ row median", value: formatRatio(x) }] : []),
    ...(file.partition ? [{ label: "Partition", value: file.partition }] : []),
  ];

  // Multiples of ten, or closer either side of 1× on a relative axis under three decades long.
  const ticks = $derived(
    logTicks(
      view.domain,
      x1 - x0,
      view.relative && view.domain[1] / view.domain[0] < 1000 ? [2, 4, 10] : [10, 100, 1000],
      view.relative ? [1] : [1, 10, 100],
    ),
  );

  /** The key of the row the keyboard is on; undefined while the chart has no keyboard focus. */
  let active = $state<string>();
  // New rows under a focused chart that lack the active one start again from the first.
  const keyed = $derived(
    active === undefined
      ? undefined
      : (view.rows.find((row) => row.key === active) ?? view.rows[0]),
  );

  function onkeydown(e: KeyboardEvent) {
    if (keyed === undefined) return;
    const i = view.rows.indexOf(keyed);
    const to = new Map([
      ["ArrowDown", i + 1],
      ["ArrowUp", i - 1],
      ["Home", 0],
      ["End", view.rows.length - 1],
    ]).get(e.key);
    if (to !== undefined) active = (view.rows[to] ?? keyed).key;
    else if (e.key === "Enter" || e.key === " ") focus.set(keyed.node.id);
    else return;
    e.preventDefault();
  }
</script>

<div
  bind:clientWidth={width}
  style:height="{plotHeight + top + bottom}px"
  class="font-chart cursor-pointer"
>
  <Chart
    data={view.rows}
    y="key"
    yScale={scaleBand()}
    padding={{ top, bottom, left: 0, right: 0 }}
    tooltipContext={{
      mode: "band",
      onclick: (_: MouseEvent, { data }: { data: Row }) => {
        focus.set(data.node.id);
      },
    }}
  >
    {#snippet children({ context })}
      {@const pointed = view.rows.find((row) => row === context.tooltip.data)}
      <!-- Over the label or the gutter, or from the keyboard, no one file is picked. -->
      {@const at = context.tooltip.x}
      {@const near =
        pointed === undefined || at < x0 || at > x1
          ? undefined
          : pointed.placed.reduce((best, p) =>
              Math.abs(x(p.x) - at) < Math.abs(x(best.x) - at) ? p : best,
            )}
      <!-- The keyboard's row: its tooltip starts left of the plot, and it is scrolled into view
           once the page has settled from a change of focus. -->
      {@const show = (row: Row) => (option: HTMLElement) => {
        const point = { x: x0 - 1, y: top + centre(row) };
        untrack(() => {
          context.tooltip.show({ data: row, point });
        });
        void tick().then(() => {
          option.scrollIntoView({ block: "nearest" });
        });
      }}
      <Layer type="html" pointerEvents={false}>
        <div
          class="absolute inset-0 outline-none"
          role="listbox"
          tabindex="0"
          aria-label="Parquet file rows: arrow keys move between rows, Enter focuses the page on one"
          aria-activedescendant={keyed && `${id}-${keyed.key}`}
          {onkeydown}
          onfocus={() => (active = selected)}
          onblur={() => {
            active = undefined;
            context.tooltip.hide();
          }}
        >
          {#each view.rows as row (row.key)}
            <div
              id="{id}-{row.key}"
              role="option"
              aria-selected={row === keyed}
              style:top="{centre(row) - step / 2}px"
              style:height="{step}px"
              class={[
                "absolute inset-x-0 scroll-mt-40 scroll-mb-2 rounded-[3px]",
                row.key === selected && "bg-track",
                row === (pointed ?? keyed) && "outline-2 -outline-offset-2 outline-ink",
              ]}
              {@attach row === keyed && show(row)}
            >
              <span class="sr-only">
                {row.title}: {row.sub}; {row.facts
                  .map((fact) => `${fact.label} ${fact.value}`)
                  .join(", ")}
              </span>
            </div>
          {/each}
        </div>
      </Layer>
      <Layer type="svg">
        <!-- The x axis: gridlines, ticks, the baseline and the title. -->
        {#each ticks as t (t)}
          <line x1={x(t)} x2={x(t)} y1={0} y2={plotHeight} stroke={INK.hairline} />
          <text x={x(t)} y={plotHeight + 17} text-anchor="middle" class="tick"
            >{view.formatTick(t)}</text
          >
        {/each}
        <line x1={x0} x2={x1} y1={plotHeight} y2={plotHeight} stroke={INK.axis} />
        <text
          x={Math.min((x0 + x1) / 2, width - textWidth(view.axisLabel, 600, TEXT.axisTitle) / 2)}
          y={plotHeight + 40}
          text-anchor="middle"
          class="axis-title">{view.axisLabel}</text
        >
        {#if view.rule}
          {@const at = x(view.rule.x)}
          {@const half = textWidth(view.rule.label, 400, TEXT.markLabel) / 2}
          <line x1={at} x2={at} y1={0} y2={plotHeight} stroke={INK.secondary} />
          <text
            x={Math.min(at, width - half)}
            y={-8}
            text-anchor="middle"
            class="mark-label"
            fill={INK.secondary}>{view.rule.label}</text
          >
        {/if}
        {#if wide}
          <text x={x1 + 56} y={-8} text-anchor="end" class="axis-title">Files</text>
        {/if}

        {#each view.rows as row (row.key)}
          {@const cy = centre(row)}
          {#if row.violin}
            {@const { p10, median, p90, runs } = row.violin}
            {#each fills(row.node.paint) as fill (fill)}
              <path d={runs.map((run) => outline(run, cy)).join("")} {fill} />
            {/each}
            {#each row.placed as p (p.file.id)}
              <circle cx={x(p.x)} cy={cy + (p.dy * band) / 2} fill={INK.primary} {...dot(row, p)} />
            {/each}
            <!-- Over the dots, on a light casing, so it shows in a row of thousands of files. -->
            {#each [{ stroke: INK.hollow, width: 4 }, { stroke: INK.primary, width: 2 }] as line (line.width)}
              <line
                x1={x(p10)}
                x2={x(p90)}
                y1={cy}
                y2={cy}
                stroke={line.stroke}
                stroke-width={line.width}
              />
            {/each}
            <circle
              cx={x(median)}
              {cy}
              r={4}
              fill={INK.hollow}
              stroke={INK.primary}
              stroke-width={1.5}
            />
          {:else}
            {#each row.placed as p (p.file.id)}
              {#each fills(row.node.paint) as fill (fill)}
                <circle
                  cx={x(p.x)}
                  cy={cy + (p.dy * band) / 2}
                  r={3.5}
                  {fill}
                  stroke={INK.surface}
                  stroke-width={0.75}
                />
              {/each}
            {/each}
          {/if}

          <!-- The label: a swatch, the scope-relative prefix dimmed, the row's own name in full ink. -->
          {#each fills(row.node.paint) as fill (fill)}
            <rect x={2} y={cy - 4} width={8} height={8} rx={1.5} {fill} />
          {/each}
          <text
            x={x0 - 8}
            y={cy}
            text-anchor="end"
            dominant-baseline="central"
            font-weight={weight(row)}
            class="mark-label"
            fill={INK.primary}><tspan fill={INK.secondary}>{prefix(row)}</tspan>{row.strong}</text
          >
          {#if wide}
            <text
              x={x1 + 56}
              y={cy}
              text-anchor="end"
              dominant-baseline="central"
              class="mark-label tabular-nums"
              fill={INK.primary}>{formatCount(row.placed.length)}</text
            >
          {/if}
        {/each}

        {#if pointed !== undefined && near !== undefined}
          <circle
            cx={x(near.x)}
            cy={centre(pointed) + (near.dy * band) / 2}
            r={5}
            fill="none"
            stroke={INK.primary}
            stroke-width={2}
          />
        {/if}
      </Layer>

      <Tooltip.Root classes={TIP} contained="window">
        {#snippet children({ data }: { data: Row })}
          <Tip
            title={data.strong}
            paint={data.node.paint}
            sub={data.sub}
            comment={data.comment}
            facts={data.facts}
            strong="Median"
            hint={data.key === selected ? "" : data.hint}
          >
            {#if data === pointed && near !== undefined}
              <Tooltip.Separator />
              <div class="text-xs font-semibold">
                {data.placed.length > 1 ? "Nearest file" : "The file"}
              </div>
              <Tooltip.List>
                {#each fileFacts(data, near) as fact (fact.label)}
                  <Tooltip.Item
                    label={fact.label}
                    value={fact.value}
                    valueAlign="right"
                    classes={{ value: "tabular-nums" }}
                  />
                {/each}
              </Tooltip.List>
            {/if}
          </Tip>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
