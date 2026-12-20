<script lang="ts">
  import { tick } from "svelte";
  import { innerHeight, scrollY } from "svelte/reactivity/window";
  import { Chart, Layer, Tooltip } from "layerchart";
  import { scaleBand, scaleLog } from "d3-scale";
  import { focus } from "../focus.svelte";
  import { formatBytes, formatCount, formatRatio } from "../format";
  import { HATCH, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { TIP, type Fact } from "../ui";
  import {
    MIN_VIOLIN,
    formatMedian,
    formatSpread,
    formatTick,
    type Choice,
    type Placed,
    type Row,
    type View,
  } from "./model";

  // `selected` is the focused node's id: a table's row keeps a tint while it is the focus.
  let { view, choice, selected }: { view: View; choice: Choice; selected: string } = $props();

  let width = $state(0);
  const id = $props.id();

  // Narrow pages drop the gutter and shorten label prefixes rather than squeeze the plot.
  const wide = $derived(width >= 640);
  const step = $derived(Math.min(64, Math.max(22, Math.floor(480 / view.rows.length))));
  const prefix = (row: Row) => (wide ? row.dim : row.short);
  const label = (row: Row) => `${prefix(row)}${row.strong}`;
  // Row labels are 11 px monospace, 0.6 em a character; the label column fits the longest, after
  // an 8 px swatch and its 6 px gap.
  const left = $derived(
    Math.ceil(30 + 6.6 * Math.max(...view.rows.map((row) => label(row).length))),
  );
  const right = $derived(wide ? 128 : 8);
  const [top, bottom] = [20, 40];
  const plotHeight = $derived(view.rows.length * step);

  // The chart has no horizontal padding: LayerChart's band hit rects span its x range, so with
  // the labels and the gutter inside that range a whole row, label to spread, hovers and clicks
  // as one. The plot's own log scale keeps clear of both, and every mark is drawn with it.
  const x0 = $derived(left);
  const x1 = $derived(Math.max(left + 1, width - right));
  const x = $derived(scaleLog().domain(view.domain).range([x0, x1]));
  // Equal steps with no padding, so each row's hit rect, outline and band centre coincide.
  const y = $derived(
    scaleBand()
      .domain(view.rows.map((row) => row.key))
      .range([0, plotHeight]),
  );
  const centre = (row: Row) => (y(row.key) ?? 0) + step / 2;
  const band = $derived(step * 0.88);

  /** A row's value in real units, where it is plotted: itself, or relative to the row's median. */
  const plot = (row: Row, v: number) => (choice.position === "relative" ? v / row.stats.median : v);

  /** One closed outline per run of the row's density, mirrored about its centre. */
  function outline(row: Row): string[] {
    const cy = centre(row);
    return row.density.map((run) => {
      const upper = run.map(([v, d]) => `${x(v).toFixed(1)},${(cy - (d * band) / 2).toFixed(1)}`);
      const lower = run.map(([v, d]) => `${x(v).toFixed(1)},${(cy + (d * band) / 2).toFixed(1)}`);
      return `M${[...upper, ...lower.reverse()].join("L")}Z`;
    });
  }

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

  /** Where a file is drawn on the axis: beyond its ends (relative mode) it is pinned to the edge. */
  const pin = (v: number) => Math.min(Math.max(v, view.domain[0]), view.domain[1]);

  /** The file drawn nearest to `v`, by distance on the log axis as drawn (pinned files at the edge). */
  function nearest(row: Row, v: number): Placed | undefined {
    let [lo, hi] = [0, row.placed.length - 1];
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if ((row.placed[mid]?.x ?? 0) < v) lo = mid + 1;
      else hi = mid;
    }
    const [after, before] = [row.placed[lo], row.placed[lo - 1]];
    if (before === undefined || after === undefined) return after ?? before;
    return Math.abs(Math.log(pin(after.x) / v)) < Math.abs(Math.log(v / pin(before.x)))
      ? after
      : before;
  }

  /**
   * The ticks that get a label: the reference rule's (or the middle's) first, then the other
   * decades, then 2s and 5s, each nearest first, keeping one only where it clears every label
   * already kept. A narrow plot labels every other decade; every tick keeps its gridline.
   */
  const labelled = $derived.by(() => {
    const format = formatTick(choice);
    const anchor = view.rules[0]?.x ?? Math.sqrt(view.domain[0] * view.domain[1]);
    const decade = (t: number) => Math.abs(Math.log10(t) - Math.round(Math.log10(t))) < 1e-9;
    const kept: [number, number, number][] = [];
    for (const t of [...view.ticks].sort(
      (a, b) =>
        Number(decade(b)) - Number(decade(a)) ||
        Math.abs(Math.log(a / anchor)) - Math.abs(Math.log(b / anchor)),
    )) {
      // Tick labels are 11 px proportional digits, about 6.4 px a character, with 10 px between.
      const half = (format(t).length * 6.4) / 2 + 5;
      if (kept.every(([, c, d]) => x(t) + half <= c || x(t) - half >= d))
        kept.push([t, x(t) - half, x(t) + half]);
    }
    return new Set(kept.map(([t]) => t));
  });

  /** The row the keyboard is on, by key, while the chart has keyboard focus; "" otherwise. */
  let active = $state("");

  // The tooltip is tall (seven facts and the nearest file), so where it goes is worked out here,
  // in the chart box's coordinates, from the room the window leaves under the sticky bar.
  let box = $state.raw<HTMLDivElement>();
  let tipHeight = $state(0);
  /** Attached inside the tooltip's content: keeps `tipHeight` to the height of its LayerChart box. */
  function measure(content: HTMLElement) {
    const observer = new ResizeObserver(([entry]) => {
      tipHeight = entry?.borderBoxSize[0]?.blockSize ?? 0;
    });
    observer.observe(content.closest(".lc-tooltip-root") ?? content);
    return () => {
      observer.disconnect();
    };
  }

  /**
   * The tooltip's top for a row: just below it when the window has room there, else just above it
   * (rising over rows already passed, never over the controls above the chart), else beside the
   * pointer at the row's height. Every placement is kept inside the window and below the bar. It
   * never covers a row in view in the first two, and never covers the pointer, which LayerChart
   * keeps it to the side of.
   */
  function place(row: Row): number {
    if (box === undefined) return 0;
    // The window's reactive size and scroll, so the tooltip follows the page as it moves.
    const bottom = (innerHeight.current ?? 0) - 6;
    const at = box.getBoundingClientRect().top + window.scrollY - (scrollY.current ?? 0);
    const bar =
      (document.querySelector("[data-focus-bar]")?.getBoundingClientRect().bottom ?? 0) + 6;
    const ceiling = Math.max(bar, at);
    const [above, below] = [at + top + centre(row) - step / 2, at + top + centre(row) + step / 2];
    const clamp = (t: number, lo: number) => Math.max(lo, Math.min(t, bottom - tipHeight));
    const view =
      below + 6 + tipHeight <= bottom
        ? clamp(below + 6, bar)
        : above - 6 - tipHeight >= ceiling
          ? clamp(above - 6 - tipHeight, bar)
          : clamp((above + below - tipHeight) / 2, bottom - ceiling >= tipHeight ? ceiling : bar);
    return view - at;
  }

  /**
   * Scrolls the page just enough to bring a row between the sticky bar and the window's bottom:
   * the chart can be taller than the window, and the keyboard moves through it without a pointer.
   */
  function reveal(row: Row) {
    if (box === undefined) return;
    const bar =
      (document.querySelector("[data-focus-bar]")?.getBoundingClientRect().bottom ?? 0) + 6;
    const bottom = window.innerHeight - 6;
    const above = box.getBoundingClientRect().top + top + centre(row) - step / 2;
    const by = above < bar ? above - bar : above + step > bottom ? above + step - bottom : 0;
    if (by !== 0) window.scrollBy({ top: by, behavior: "instant" });
  }

  /**
   * The row's facts in the tooltip's shared order, then the chart's own: the median and the spread,
   * which a folded row has none of (it pools unrelated tables).
   */
  const facts = (row: Row): Fact[] => [
    ...row.held,
    ...(row.kind === "small"
      ? []
      : [
          { label: "Median", value: formatMedian(choice.variable, row) },
          { label: "p90 ÷ p10", value: formatSpread(row) },
        ]),
  ];
</script>

<div
  bind:this={box}
  bind:clientWidth={width}
  style:height="{plotHeight + top + bottom}px"
  class="font-chart cursor-pointer"
>
  <Chart
    data={view.rows}
    y="key"
    yScale={scaleBand().paddingInner(0).paddingOuter(0)}
    yDomain={view.rows.map((row) => row.key)}
    padding={{ top, bottom, left: 0, right: 0 }}
    tooltipContext={{
      mode: "band",
      onclick: (_: MouseEvent, { data }: { data: Row }) => {
        focus.set(data.target);
      },
    }}
  >
    {#snippet children({ context })}
      {@const pointed = view.rows.find((row) => row === context.tooltip.data)}
      {@const keyed = view.rows.find((row) => row.key === active)}
      {@const hovered = pointed ?? keyed}
      {@const pointer = context.tooltip.x - context.padding.left}
      <!-- Over the label or the gutter, or from the keyboard, no one file is picked. -->
      {@const near =
        pointed === undefined || pointer < x0 || pointer > x1
          ? undefined
          : nearest(pointed, x.invert(pointer))}
      <!-- The keyboard's row: shown with its tooltip, and scrolled into view. -->
      {@const show = (row: Row | undefined) => {
        active = row?.key ?? "";
        if (row === undefined) context.tooltip.hide();
        else {
          reveal(row);
          // Just left of the plot, so no one file is picked and a tooltip beside it spares the label.
          context.tooltip.show({ data: row, point: { x: x0 - 1, y: top + centre(row) } });
        }
      }}
      {@const onkeydown = (e: KeyboardEvent) => {
        const i = view.rows.findIndex((row) => row.key === active);
        const last = view.rows.length - 1;
        const to =
          e.key === "ArrowDown"
            ? Math.min(i + 1, last)
            : e.key === "ArrowUp"
              ? Math.max(i - 1, 0)
              : e.key === "Home"
                ? 0
                : e.key === "End"
                  ? last
                  : undefined;
        if (to !== undefined) {
          e.preventDefault();
          show(view.rows[to]);
        } else if ((e.key === "Enter" || e.key === " ") && keyed !== undefined) {
          e.preventDefault();
          const target = keyed.target;
          focus.set(target);
          // The new rows keep keyboard focus on the chart: on the same row, else the first.
          void tick().then(() => {
            show(view.rows.find((row) => row.key === active) ?? view.rows[0]);
          });
        } else if (e.key === "Escape") {
          // The page goes up a level in its own handler, after this one: once the key has gone
          // through, the chart, if it still has focus, stays on the same row, else its first.
          const list = e.currentTarget;
          setTimeout(() => {
            if (list === document.activeElement)
              show(view.rows.find((row) => row.key === active) ?? view.rows[0]);
          });
        }
      }}
      <Layer type="html" pointerEvents={false}>
        <div
          class="absolute inset-0 outline-none"
          role="listbox"
          tabindex="0"
          aria-label="Parquet file rows: arrow keys move between rows, Enter focuses the page on one"
          aria-activedescendant={keyed === undefined ? undefined : `${id}-${keyed.key}`}
          {onkeydown}
          onfocus={() => {
            show(keyed ?? view.rows.find((row) => row.key === selected) ?? view.rows[0]);
          }}
          onblur={() => {
            show(undefined);
          }}
        >
          {#each view.rows as row (row.key)}
            <div
              id="{id}-{row.key}"
              role="option"
              aria-selected={row.key === active}
              class="sr-only"
            >
              {row.title}: {row.sub}; {formatCount(row.placed.length)} files, median {formatMedian(
                choice.variable,
                row,
              )}, p90 ÷ p10 {formatSpread(row)}. {row.hint}.
            </div>
          {/each}
        </div>
      </Layer>
      <Layer type="svg">
        {#each view.rows as row (row.key)}
          {#if row.key === selected && row.kind === "table"}
            <rect x={0} y={centre(row) - step / 2} {width} height={step} fill={INK.track} />
          {/if}
        {/each}

        <!-- The x axis: a gridline and label per decade, the baseline and the title. -->
        <g font-size={11} fill={INK.secondary} class="tabular-nums">
          {#each view.ticks as t (t)}
            <line x1={x(t)} x2={x(t)} y1={0} y2={plotHeight} stroke={INK.hairline} />
            {#if labelled.has(t)}
              <text x={x(t)} y={plotHeight + 16} text-anchor="middle">{formatTick(choice)(t)}</text>
            {/if}
          {/each}
          <line x1={x0} x2={x1} y1={plotHeight} y2={plotHeight} stroke={INK.axis} />
          <text x={(x0 + x1) / 2} y={plotHeight + 34} text-anchor="middle">{view.axisLabel}</text>
        </g>
        {#each view.rules as rule (rule.label)}
          <line
            x1={x(rule.x)}
            x2={x(rule.x)}
            y1={0}
            y2={plotHeight}
            stroke={INK.secondary}
            stroke-width={1}
          />
          <text x={x(rule.x)} y={-8} text-anchor="middle" font-size={11} fill={INK.secondary}
            >{rule.label}</text
          >
        {/each}

        <!-- The marks stay within the axis: an outline reaching past it is cut at its end. -->
        <clipPath id="{id}-plot">
          <rect x={x0 - 4} y={-top} width={x1 - x0 + 8} height={plotHeight + top} />
        </clipPath>
        <g clip-path="url(#{id}-plot)">
          {#each view.rows as row (row.key)}
            {@const cy = centre(row)}
            {#if row.violin}
              {#each outline(row) as d, i (i)}
                <path
                  {d}
                  fill={row.paint.fill}
                  stroke={INK.primary}
                  stroke-width={0.75}
                  stroke-linejoin="round"
                />
                {#if row.paint.raw}
                  <path {d} fill={HATCH.url} />
                {/if}
              {/each}
              <line
                x1={x(plot(row, row.stats.p10))}
                x2={x(plot(row, row.stats.p90))}
                y1={cy}
                y2={cy}
                stroke={INK.primary}
                stroke-width={1.5}
                opacity={0.75}
              />
              {#each row.placed.filter((p) => pin(p.x) === p.x) as p (p.file.id)}
                {@const { r, opacity } = dot(row, p)}
                <circle
                  cx={x(p.x)}
                  cy={cy + (p.dy * band) / 2}
                  {r}
                  fill={INK.primary}
                  {opacity}
                  pointer-events="none"
                />
              {/each}
              <circle
                cx={x(plot(row, row.stats.median))}
                {cy}
                r={4}
                fill={INK.light}
                stroke={INK.primary}
                stroke-width={1.5}
              />
            {:else}
              {#each row.placed.filter((p) => pin(p.x) === p.x) as p (p.file.id)}
                <circle
                  cx={x(p.x)}
                  cy={cy + (p.dy * band) / 2}
                  r={3.5}
                  fill={row.paint.fill}
                  stroke={INK.primary}
                  stroke-width={0.75}
                />
                {#if row.paint.raw}
                  <circle cx={x(p.x)} cy={cy + (p.dy * band) / 2} r={3.125} fill={HATCH.url} />
                {/if}
              {/each}
            {/if}
          {/each}
        </g>

        <!-- Files beyond the axis's ends: an arrowhead at the edge, pointing the way they lie. -->
        {#each view.rows as row (row.key)}
          {#each row.placed.filter((p) => pin(p.x) !== p.x) as p (p.file.id)}
            {@const [edge, way] = p.x < view.domain[0] ? [x0, 1] : [x1, -1]}
            {@const cy = centre(row) + (p.dy * band) / 2}
            <path
              d="M{edge + 7 * way},{cy - 3.5}L{edge},{cy}L{edge + 7 * way},{cy + 3.5}Z"
              fill={row.violin ? INK.primary : row.paint.fill}
              opacity={row.violin ? 0.6 : 1}
              stroke={INK.primary}
              stroke-width={row.violin ? 0 : 0.75}
              pointer-events="none"
            />
          {/each}
        {/each}

        <!-- Labels: a swatch, the scope-relative prefix dimmed, the row's own name in full ink. -->
        {#each view.rows as row (row.key)}
          {@const cy = centre(row)}
          <rect
            x={2}
            y={cy - 4}
            width={8}
            height={8}
            rx={1.5}
            fill={row.paint.fill}
            stroke={INK.primary}
            stroke-width={0.75}
          />
          {#if row.paint.raw}
            <rect x={2} y={cy - 4} width={8} height={8} rx={1.5} fill={HATCH.url} />
          {/if}
          <text
            x={x0 - 8}
            y={cy}
            text-anchor="end"
            dominant-baseline="central"
            font-size={11}
            font-weight={row.key === selected ? 600 : 400}
            class="font-mono"
            fill={INK.primary}
            >{#if prefix(row)}<tspan fill={INK.secondary}>{prefix(row)}</tspan
              >{/if}{row.strong}</text
          >
        {/each}
        {#if wide}
          <g font-size={11} text-anchor="end" class="tabular-nums">
            <text x={x1 + 52} y={-8} fill={INK.secondary}>Files</text>
            <text x={x1 + 124} y={-8} fill={INK.secondary}
              >p90 ÷ p10<title
                >How many times bigger the 90th-percentile file is than the 10th: the row's spread.
                Rows of fewer than {MIN_VIOLIN} files have none.</title
              ></text
            >
            {#each view.rows as row (row.key)}
              <text x={x1 + 52} y={centre(row)} dominant-baseline="central" fill={INK.primary}
                >{formatCount(row.placed.length)}</text
              >
              <text x={x1 + 124} y={centre(row)} dominant-baseline="central" fill={INK.primary}
                >{formatSpread(row)}</text
              >
            {/each}
          </g>
        {/if}

        <!-- Hover or keyboard: a 2 px ink outline round the row, and a ring on the nearest file. -->
        {#if hovered !== undefined}
          <rect
            x={1}
            y={centre(hovered) - step / 2 + 1}
            width={Math.max(0, width - 2)}
            height={step - 2}
            rx={3}
            fill="none"
            stroke={INK.primary}
            stroke-width={2}
            pointer-events="none"
          />
        {/if}
        {#if pointed !== undefined && near !== undefined}
          <circle
            cx={x(pin(near.x))}
            cy={centre(pointed) + (near.dy * band) / 2}
            r={5}
            fill="none"
            stroke={INK.primary}
            stroke-width={2}
            pointer-events="none"
          />
        {/if}
      </Layer>

      <!--
        Beside the pointer, below or above the hovered row as the window has room (see `place`).
        The row's full statistics are in the gutter and the table view; the tooltip keeps the ones
        a pointer needs.
      -->
      <Tooltip.Root
        classes={TIP}
        contained="window"
        anchor="top-left"
        xOffset={12}
        y={hovered === undefined ? 0 : place(hovered)}
      >
        {#snippet children({ data }: { data: Row })}
          {@const file = data === pointed ? near?.file : undefined}
          {@const n = data.placed.length}
          <div {@attach measure}>
            <Tip
              title={data.strong}
              paint={data.paint}
              sub={data.sub}
              comment={data.comment}
              facts={facts(data)}
              strong={data.violin ? "p90 ÷ p10" : data.kind === "small" ? "Files" : "Median"}
              hint={data.hint}
            >
              {#if near !== undefined && file !== undefined}
                <Tooltip.Separator />
                <div class="text-xs font-semibold">{n > 1 ? "Nearest file" : "The file"}</div>
                <Tooltip.List>
                  {#if data.kind !== "table"}
                    <Tooltip.Item label="Table" value={`${file.schema}.${file.table}`} />
                  {/if}
                  <Tooltip.Item
                    label="On disk"
                    value={formatBytes(file.bytes)}
                    valueAlign="right"
                    classes={{ value: "tabular-nums" }}
                  />
                  <Tooltip.Item
                    label="Rows"
                    value={`${formatCount(file.rows)}${file.rowGroups > 1 ? ` in ${formatCount(file.rowGroups)} row groups` : ""}`}
                    valueAlign="right"
                    classes={{ value: "tabular-nums" }}
                  />
                  {#if choice.position === "relative" && n > 1}
                    <Tooltip.Item
                      label={data.kind === "small" ? "÷ its table's median" : "÷ row median"}
                      value={formatRatio(near.x)}
                      valueAlign="right"
                      classes={{ value: "tabular-nums" }}
                    />
                  {/if}
                  {#if file.partition}
                    <Tooltip.Item label="Partition" value={file.partition} />
                  {/if}
                </Tooltip.List>
              {/if}
            </Tip>
          </div>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
