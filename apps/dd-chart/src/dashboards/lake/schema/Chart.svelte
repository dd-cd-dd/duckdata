<script lang="ts">
  import { tick } from "svelte";
  import { prefersReducedMotion } from "svelte/motion";
  import { fade } from "svelte/transition";
  import { Chart, Layer, Tooltip, type ChartState } from "layerchart";
  import { formatBytes, formatCompact, formatShare, plural } from "../format";
  import { above, kindLine } from "../hierarchy";
  import { HATCH, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { nodeFacts, TIP } from "../ui";
  import { storageKey, type Load, type Storage } from "./load";
  import {
    columnLabels,
    describe,
    LABEL_MIN,
    layout,
    named,
    nullShare,
    stat,
    type Band,
    type Icicle,
    type Node,
    type Target,
  } from "./model";

  let {
    icicle,
    focus,
    storage,
    width,
    height,
    compact,
    selectedColumn,
    highlightKey,
    cursorKey,
    onopen,
    onup,
    onselect,
    onsubject,
    onrelease,
    oncursor,
  }: {
    icicle: Icicle;
    /** The page's focus, as an icicle node */
    focus: Node;
    storage: Load<Storage>;
    width: number;
    height: number;
    /** Datasets take the width and tables shrink to a strip (see isCompact) */
    compact: boolean;
    /** column_id of the selected column of the focused table */
    selectedColumn: number | undefined;
    /** Band lit from outside the chart (a hovered listing row or rail entry) */
    highlightKey: string | undefined;
    /** The band holding the chart's one tab stop */
    cursorKey: string;
    onopen: (id: string) => void;
    /** Go up from the focus: above(focus) */
    onup: () => void;
    onselect: (columnId: number) => void;
    /** The band the reader points at or moves to, and its top on the chart for the notes rail */
    onsubject: (key: string, y: number) => void;
    /** The pointer left the chart other than towards the notes rail on its right */
    onrelease: () => void;
    oncursor: (key: string) => void;
  } = $props();

  let group = $state<HTMLElement>();
  /** The chart's state, for the keyboard's tooltip (handed over by the chart's first layer) */
  let chart: ChartState<Target> | undefined;
  const bands = $derived(layout(icicle, focus, width, height, compact));
  const nodeBands = $derived(bands.filter((b) => b.level !== "column"));
  const columnBands = $derived(bands.filter((b) => b.level === "column"));
  const visible = $derived(bands.filter((b) => b.visible));
  // The tab stop: the cursor while it is on the chart, else the focus band, else the first lane's top.
  const tabKey = $derived(
    (
      visible.find((b) => b.key === cursorKey) ??
      visible.find((b) => b.isFocus) ??
      [...visible].sort((a, b) => a.x - b.x || a.y - b.y)[0]
    )?.key ?? "",
  );

  /**
   * The keyboard's tooltip sits beside the band, never over its label: to its right when the chart
   * has room there, else under the band clear of its name (above it at the chart's foot).
   */
  function show(band: Band) {
    const top = Math.max(band.y, 0);
    const bottom = Math.min(band.y + band.h, height);
    const right = band.x + band.w + 8;
    chart?.tooltip.show({
      data: band.target,
      point:
        right <= width - 200
          ? { x: right, y: top + Math.min((bottom - top) / 2, 24) }
          : {
              x: Math.max(band.x, 0) + Math.max(16, Math.min(band.w * 0.45, 260)),
              y: bottom + 8 <= height - 120 ? bottom + 8 : Math.max(top - 120, 0),
            },
    });
  }

  /** After a zoom or a move, put DOM focus and the tooltip on the tab stop (keyboard use only). */
  async function settle() {
    await tick();
    const band = visible.find((b) => b.key === tabKey);
    const el = group?.querySelector<HTMLElement>(`[data-key="${CSS.escape(tabKey)}"]`);
    if (band === undefined || el === undefined || el === null) return;
    el.focus();
    onsubject(band.target.key, Math.max(0, band.y));
    show(band);
  }

  // A view change made while the keyboard is on the chart (Enter, the arrows, the page's Esc, the
  // bar's path, browser Back) keeps it there: checked before the DOM changes, since the band that
  // held focus may leave the chart, then settled on the new tab stop.
  let seen = "";
  $effect.pre(() => {
    const key = `${focus.data.id}#${String(selectedColumn)}`;
    if (key === seen) return;
    seen = key;
    const active = document.activeElement;
    if (
      active instanceof HTMLElement &&
      group?.contains(active) &&
      active.matches(":focus-visible")
    )
      void settle();
  });

  function activate(band: Band) {
    const t = band.target;
    if (t.kind === "column") onselect(t.column.id);
    else if (band.isFocus) onup();
    else onopen(t.node.data.id);
  }

  function onkey(e: KeyboardEvent, band: Band) {
    const t = band.target;
    const lane = visible.filter((b) => b.lane === band.lane).sort((a, b) => a.y - b.y);
    const i = lane.findIndex((b) => b.key === band.key);
    const parentBand =
      t.kind === "column"
        ? visible.find((b) => b.isFocus)
        : visible.find((b) => b.target.kind === "node" && b.target.node === t.node.parent);
    const children = visible
      .filter((b) =>
        band.isFocus
          ? b.lane === band.lane + 1
          : b.target.kind === "node" && t.kind === "node" && b.target.node.parent === t.node,
      )
      .sort((a, b) => a.y - b.y);
    let to: Band | undefined;
    switch (e.key) {
      case "ArrowUp":
        to = lane[i - 1];
        break;
      case "ArrowDown":
        to = lane[i + 1];
        break;
      case "Home":
        to = lane[0];
        break;
      case "End":
        to = lane.at(-1);
        break;
      case "ArrowRight":
        if (t.kind === "column") break;
        to = children[0];
        if (to === undefined && !band.isFocus) onopen(t.node.data.id);
        break;
      case "ArrowLeft":
        if (band.isFocus) onup();
        else to = parentBand;
        break;
      default:
        return;
    }
    e.preventDefault();
    if (to !== undefined) {
      oncursor(to.key);
      void settle();
    }
  }

  const columnBytesOf = (t: Target) =>
    t.kind === "column" && storage.state === "ready"
      ? (storage.value.get(storageKey(t.table.table.id, t.column.id))?.bytes ?? 0)
      : 0;
  // The focused table's largest column on disk: column bands draw a line to scale against it.
  const maxColumnBytes = $derived(Math.max(0, ...columnBands.map((b) => columnBytesOf(b.target))));
  const tableColumnBytes = (t: Target) =>
    t.kind === "column" && storage.state === "ready"
      ? t.table.table.columns.reduce(
          (a, c) => a + (storage.value.get(storageKey(t.table.table.id, c.id))?.bytes ?? 0),
          0,
        )
      : 0;
  const labels = $derived(columnLabels(columnBands, storage, width, height));
  /** Labels sit on a patch of the column's colour, so they read across the lines and rings they cross */
  const labelFill = $derived(columnBands[0]?.fill ?? INK.light);
  /** Bytes as a size, or where a table with no files keeps its rows */
  const sizeOf = (n: Node) =>
    n.data.totals.files === 0 ? "inline in the catalog" : formatBytes(n.data.totals.bytes);
</script>

<div style:height="{height}px" class="font-chart relative shadow-[-1px_-1px_0_var(--ink)]">
  <Chart>
    {#snippet children({ context })}
      <Layer type="html" clip>
        <div
          bind:this={group}
          {@attach () => {
            chart = context;
          }}
          role="group"
          aria-label="Lake schema icicle"
          class="absolute inset-0 overflow-clip select-none"
          onfocusout={(e) => {
            // The keyboard left the chart: its tooltip goes with it.
            if (!(e.relatedTarget instanceof Element && e.currentTarget.contains(e.relatedTarget)))
              context.tooltip.hide();
          }}
          onpointerleave={(e) => {
            if (e.clientX < e.currentTarget.getBoundingClientRect().right - 1) onrelease();
          }}
        >
          {#snippet bandButton(band: Band)}
            {@const t = band.target}
            {@const inset = band.h >= 2 ? 1 : 0}
            {@const w = Math.max(band.w - inset, 0)}
            {@const h = Math.max(band.h - inset, 0)}
            <!-- Schema names fit a 12 px band; a table or column its 13 px line, and none in the narrow strip. -->
            {@const labelled =
              t.kind === "node" && t.node.data.level !== "table"
                ? h >= 12 && w >= 32
                : band.h >= LABEL_MIN && w >= 64}
            {@const thin = h < 4}
            <!-- A column band of one short line: its name and storage line share 13 to 19 px, so the
                 name drops to 11 px on a 12 px line at the band's top, clear of a 1 px storage line. -->
            {@const tight = t.kind === "column" && band.h < 20}
            <!-- A stripe a few pixels tall cannot show a paler colour: it turns white instead. -->
            {@const hover = thin ? INK.light : band.hover}
            {@const selected = t.kind === "column" && t.column.id === selectedColumn}
            <button
              type="button"
              data-key={band.key}
              tabindex={band.key === tabKey ? 0 : -1}
              inert={!band.visible}
              aria-hidden={band.visible ? undefined : "true"}
              aria-label={describe(band, selected)}
              aria-pressed={t.kind === "column" ? selected : undefined}
              class={[
                "group absolute flex cursor-pointer gap-2 overflow-hidden px-1.5 text-left text-[12px] leading-[13px] font-medium whitespace-nowrap text-ink",
                "bg-(--fill) [--halo:var(--fill)] hover:bg-(--hover) hover:[--halo:var(--hover)]",
                thin
                  ? "focus-visible:bg-(--hover) focus-visible:outline-none"
                  : "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ink",
                "motion-safe:transition-[left,top,width,height] motion-safe:duration-[450ms] motion-safe:ease-[cubic-bezier(0.33,1,0.68,1)]",
                h >= 32 ? "items-start pt-1" : tight ? "items-start" : "items-center",
                selected && "outline-2 -outline-offset-2 outline-ink",
              ]}
              style:left="{band.x}px"
              style:top="{band.y}px"
              style:width="{w}px"
              style:height="{h}px"
              style:box-shadow={inset === 0
                ? undefined
                : `0 0 0 1px ${t.kind === "column" ? `color-mix(in srgb, ${INK.primary} 20%, ${band.fill})` : INK.primary}`}
              style:--fill={band.key === highlightKey ? hover : band.fill}
              style:--hover={hover}
              style:background-image={band.hatched ? HATCH.css : undefined}
              onclick={() => {
                // Every band moves from under the tooltip: drop it until the pointer moves again.
                context.tooltip.hide();
                activate(band);
              }}
              onkeydown={(e) => {
                onkey(e, band);
              }}
              onpointermove={(e) => {
                context.tooltip.show(e, t);
                onsubject(t.key, Math.max(0, band.y));
              }}
              onpointerleave={() => {
                context.tooltip.hide();
              }}
            >
              {#if t.kind === "column" && maxColumnBytes > 0}
                <span
                  class={["absolute bottom-0 left-0", tight ? "h-px" : "h-0.5"]}
                  style:width="{((columnBytesOf(t) / maxColumnBytes) * 100).toFixed(2)}%"
                  style:background-color={INK.primary}
                ></span>
              {/if}
              {#if labelled}
                {#if t.kind === "column"}
                  {@const c = t.column}
                  <!-- Over the storage line, haloed in the band's colour: a thin band's descenders cut it. -->
                  <span
                    class={[
                      "relative flex min-w-0 flex-1 flex-col gap-1 [text-shadow:1px_0_var(--halo),-1px_0_var(--halo),0_1px_var(--halo),0_-1px_var(--halo)]",
                      tight && "-mt-px leading-3",
                    ]}
                  >
                    <span class="flex min-w-0 items-baseline gap-2">
                      <span class={["truncate font-mono", tight && "text-[11px]"]}>{c.name}</span>
                      {#if c.partitionKey}
                        <span class="shrink-0 text-[10px] text-tinted uppercase">partition</span>
                      {/if}
                      <span class="ml-auto shrink-0 font-mono text-[11px] font-normal text-tinted"
                        >{c.type}</span
                      >
                    </span>
                    {#if h >= 32 && (c.min.kind === "value" || c.max.kind === "value")}
                      <span class="truncate font-mono text-[11px] font-normal text-tinted"
                        >{stat(c.min) === stat(c.max)
                          ? stat(c.min)
                          : `${stat(c.min)} – ${stat(c.max)}`}</span
                      >
                    {/if}
                  </span>
                {:else if band.isFocus}
                  {@const n = t.node.data}
                  <span class="flex min-w-0 flex-col gap-1 py-1 whitespace-normal">
                    <span class="text-[13px] leading-4 font-semibold break-all">{n.name}</span>
                    <span class="font-normal text-tinted">
                      {n.level === "table"
                        ? plural(n.totals.columns, "column")
                        : `${plural(n.totals.tables, "table")} · ${plural(n.totals.columns, "column")}`}
                    </span>
                    <span class="font-normal text-tinted">
                      {formatCompact(n.totals.rows)} rows · {sizeOf(t.node)}
                    </span>
                    {#if n.id !== ""}
                      <span
                        class="hidden font-normal text-tinted group-hover:block group-focus-visible:block"
                      >
                        ↑ {named(above(n))}
                      </span>
                    {/if}
                  </span>
                {:else if t.node.data.level === "table"}
                  {@const n = t.node.data}
                  <span class="truncate">{n.name}</span>
                  {#if w >= 240}
                    <span class="ml-auto shrink-0 font-normal text-tinted tabular-nums">
                      {w >= 400
                        ? `${formatCompact(n.totals.rows)} rows · ${sizeOf(t.node)} · `
                        : ""}{plural(n.totals.columns, "column")}
                    </span>
                  {/if}
                {:else if band.summary}
                  {@const n = t.node.data}
                  {@const names = (t.node.children ?? []).map((c) => c.data.name)}
                  {@const lines = Math.floor((h - 22) / 14)}
                  <span class="flex min-w-0 flex-1 flex-col gap-1">
                    <span class="flex min-w-0 items-baseline gap-2">
                      <span class="shrink-0">{n.name}</span>
                      {#if lines < 1}
                        <!-- Too short for a second line: the table names run on the first. -->
                        <span
                          class="min-w-0 flex-[1_1_0%] truncate font-mono text-[11px] font-normal text-tinted"
                          >{names.join(" · ")}</span
                        >
                      {/if}
                      {#if w >= 200}
                        <!-- On one line the names come first: the summary keeps to tables and size. -->
                        <span
                          class="ml-auto shrink-0 truncate font-normal text-tinted tabular-nums"
                        >
                          {plural(n.totals.tables, "table")}{lines < 1
                            ? ""
                            : ` · ${plural(n.totals.columns, "column")}`} · {sizeOf(
                            t.node,
                          )}{lines >= 1 && w >= 400
                            ? ` · comments on ${String(n.totals.commented)} of ${String(n.totals.tables)}`
                            : ""}
                        </span>
                      {/if}
                    </span>
                    {#if lines >= 1}
                      <span
                        class="line-clamp-(--lines) font-mono text-[11px] leading-[14px] font-normal whitespace-normal text-tinted"
                        style:--lines={lines}>{names.join(" · ")}</span
                      >
                    {/if}
                  </span>
                {:else}
                  {@const n = t.node.data}
                  <span class="flex min-w-0 flex-col gap-0.5">
                    <span class="truncate">{n.name}</span>
                    {#if h >= 32 && w >= 64}
                      <span class="truncate font-normal text-tinted"
                        >{plural(n.totals.tables, "table")}</span
                      >
                    {/if}
                  </span>
                {/if}
              {/if}
            </button>
          {/snippet}
          {#each nodeBands as band (band.key)}
            {@render bandButton(band)}
          {/each}
          {#each columnBands as band (band.key)}
            <div transition:fade={{ duration: prefersReducedMotion.current ? 0 : 150 }}>
              {@render bandButton(band)}
            </div>
          {/each}
          <!-- The largest columns of a table too wide to name every column (see columnLabels). -->
          {#each labels as label (label.key)}
            <span
              class="pointer-events-none absolute rounded-[2px] px-0.5 font-mono text-[11px] leading-[14px] whitespace-nowrap text-ink"
              style:left="{label.x}px"
              style:top="{label.y}px"
              style:background-color={labelFill}
              transition:fade={{ duration: prefersReducedMotion.current ? 0 : 150 }}
              aria-hidden="true">{label.name} {label.bytes}</span
            >
          {/each}
        </div>
      </Layer>

      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Target })}
          {#if data.kind === "column"}
            {@const c = data.column}
            {@const table = data.table}
            {@const s =
              storage.state === "ready"
                ? storage.value.get(storageKey(table.table.id, c.id))
                : undefined}
            <Tip
              title={c.name}
              paint={table.paint}
              sub="{c.type} · column {data.index + 1} of {table.table.columns.length} in {table.id}"
              comment={c.comment}
              facts={[
                { label: "Nulls", value: nullShare(c, s, storage, table.totals.files === 0) },
                {
                  label: "On disk",
                  value:
                    table.totals.files === 0
                      ? "inline in the catalog"
                      : storage.state === "loading"
                        ? "…"
                        : s === undefined
                          ? "—"
                          : `${formatBytes(s.bytes)} · ${formatShare(s.bytes, tableColumnBytes(data))} of table`,
                },
              ]}
              strong="On disk"
              hint={c.id === selectedColumn ? "Click to deselect" : "Click to select"}
            />
          {:else}
            {@const n = data.node.data}
            <Tip
              title={n.name}
              paint={n.paint}
              sub={kindLine(n)}
              comment={n.comment.headline}
              facts={nodeFacts(n)}
              strong="Columns"
              hint={data.node !== focus
                ? n.level === "table"
                  ? "Click to select this table"
                  : `Click to open ${n.id}`
                : n.id === ""
                  ? ""
                  : `Click to go up to ${named(above(n))}`}
            />
          {/if}
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
