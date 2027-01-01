<script lang="ts">
  import { tick } from "svelte";
  import { prefersReducedMotion } from "svelte/motion";
  import { fade } from "svelte/transition";
  import { Chart, Layer, Tooltip, type ChartState } from "layerchart";
  import { kindLine } from "../hierarchy";
  import { HATCH, hoverFill, INK } from "../palette";
  import Tip from "../Tip.svelte";
  import { nodeFacts, TIP } from "../ui";
  import {
    action,
    columnLabels,
    describe,
    LABEL_MIN,
    layout,
    nullShare,
    onDisk,
    type Band,
    type Node,
    type Target,
  } from "./model";

  let {
    root,
    focus,
    width,
    height,
    compact,
    selectedKey,
    highlightKey,
    cursorKey = $bindable(),
    onact,
    onsubject,
    onrelease,
  }: {
    /** The icicle's root */
    root: Node;
    /** The page's focus, as an icicle node */
    focus: Node;
    width: number;
    height: number;
    /** Datasets take the width and tables shrink to a strip (see isCompact) */
    compact: boolean;
    /** The selected column of the focused table */
    selectedKey: string | undefined;
    /** Band lit from outside the chart (a hovered listing row or rail entry) */
    highlightKey: string | undefined;
    /** The band holding the chart's one tab stop */
    cursorKey: string;
    onact: (target: Target) => void;
    /** What the reader points at or moves to, and its band's top on the chart for the notes rail */
    onsubject: (target: Target, y: number) => void;
    /** The pointer left the chart other than towards the notes rail on its right */
    onrelease: () => void;
  } = $props();

  let group = $state<HTMLElement>();
  /** The chart's state, for the keyboard's tooltip (handed over by the chart's first layer) */
  let chart: ChartState<Target> | undefined;
  const bands = $derived(layout(root, focus, width, height, compact));
  const visible = $derived(bands.filter((b) => b.visible));
  // The tab stop: the cursor while it is on the chart, else the focus band, else the first lane's top.
  const tabStop = $derived(
    visible.find((b) => b.target.key === cursorKey) ?? visible.find((b) => b.isFocus) ?? visible[0],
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
    if (tabStop === undefined) return;
    group?.querySelector<HTMLElement>("[tabindex='0']")?.focus();
    onsubject(tabStop.target, Math.max(0, tabStop.y));
    show(tabStop);
  }

  // A view change made while the keyboard is on the chart (Enter, the arrows, the page's Esc, the
  // bar's path, browser Back) keeps it there: checked before the DOM changes, since the band that
  // held focus may leave the chart, then settled on the new tab stop.
  let seen = "";
  $effect.pre(() => {
    const view = `${focus.data.id}#${selectedKey ?? ""}`;
    if (view !== seen && group?.querySelector(":focus-visible")) void settle();
    seen = view;
  });

  function onkey(e: KeyboardEvent, band: Band) {
    const t = band.target;
    const lane = visible.filter((b) => b.lane === band.lane);
    const i = lane.indexOf(band);
    const steps: Partial<Record<string, Band | undefined>> = {
      ArrowUp: lane[i - 1],
      ArrowDown: lane[i + 1],
      Home: lane[0],
      End: lane.at(-1),
      ArrowLeft: visible.find((b) => b.target.kind === "node" && b.target.node === band.parent),
      ArrowRight: visible.find((b) => t.kind === "node" && b.parent === t.node),
    };
    // With Alt the arrows are the browser's Back and Forward.
    if (e.altKey || !(e.key in steps)) return;
    e.preventDefault();
    const to = steps[e.key];
    if (to !== undefined) {
      cursorKey = to.target.key;
      void settle();
    } else if (t.kind === "node" && e.key === (band.isFocus ? "ArrowLeft" : "ArrowRight")) onact(t);
  }

  // The focused table's largest column on disk: column bands draw a line to scale against it.
  const maxColumnBytes = $derived(
    focus.data.level === "table" ? Math.max(...focus.data.columns.map((c) => c.bytes)) : 0,
  );
  const fading = $derived({ duration: prefersReducedMotion.current ? 0 : 150 });
</script>

<div style:height="{height}px" class="font-chart relative">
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
          {#each bands as band (band.target.key)}
            {@const t = band.target}
            {@const { paint, level } = t.node.data}
            <!-- The 1 px gap that parts the bands, which those too thin for it go without. -->
            {@const inset = band.h >= 2 ? 1 : 0}
            {@const w = Math.max(band.w - inset, 0)}
            {@const h = Math.max(band.h - inset, 0)}
            <!-- Schema names fit a 12 px band; a table or column its 13 px line, and none in the narrow strip. -->
            {@const labelled =
              t.kind === "node" && level !== "table"
                ? h >= 12 && w >= 32
                : band.h >= LABEL_MIN && w >= 64}
            <!-- A focus below the raw layer has no layer band in view, so it carries the hatch itself. -->
            {@const hatched = paint.raw && t.kind === "node" && (level === "layer" || band.isFocus)}
            {@const thin = h < 4}
            <!-- A column band of one short line: its name and storage line share 13 to 19 px, so the
                 name sits on a 12 px line at the band's top, clear of a 1 px storage line. -->
            {@const tight = t.kind === "column" && band.h < 20}
            <!-- A stripe a few pixels tall cannot show a paler colour: it turns white instead. -->
            {@const hover = thin ? INK.light : hoverFill(paint.fill)}
            {@const selected = t.key === selectedKey}
            <!-- An outline would fill a thin band and read as a long storage line: it turns white too. -->
            {@const filled = selected && band.h < LABEL_MIN}
            <button
              type="button"
              tabindex={band === tabStop ? 0 : -1}
              inert={!band.visible}
              aria-hidden={band.visible ? undefined : "true"}
              aria-label="{describe(t)}. Press to {action(t, focus, selectedKey)}."
              aria-pressed={t.kind === "column" ? selected : undefined}
              class={[
                "group on-fill absolute flex cursor-pointer gap-2 overflow-hidden mark-label px-1.5 text-left leading-[13px] font-medium whitespace-nowrap text-ink",
                "bg-(--fill) [--halo:var(--fill)] hover:bg-(--hover) hover:[--halo:var(--hover)]",
                thin
                  ? "focus-visible:bg-(--hover) focus-visible:outline-none"
                  : "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ink",
                "motion-safe:transition-[left,top,width,height] motion-safe:duration-[450ms] motion-safe:ease-[cubic-bezier(0.33,1,0.68,1)]",
                h >= 32 ? "items-start pt-1" : tight ? "items-start" : "items-center",
                selected && !filled && "outline-2 -outline-offset-2 outline-ink",
              ]}
              style:left="{band.x}px"
              style:top="{band.y}px"
              style:width="{w}px"
              style:height="{h}px"
              style:--fill={filled ? INK.light : t.key === highlightKey ? hover : paint.fill}
              style:--hover={hover}
              style:background-image={hatched ? HATCH.css : undefined}
              onclick={() => {
                // Every band moves from under the tooltip: drop it until the pointer moves again.
                context.tooltip.hide();
                onact(t);
              }}
              onkeydown={(e) => {
                onkey(e, band);
              }}
              onpointermove={(e) => {
                context.tooltip.show(e, t);
                onsubject(t, Math.max(0, band.y));
              }}
              onpointerleave={() => {
                context.tooltip.hide();
              }}
              transition:fade={fading}
            >
              {#if t.kind === "column" && maxColumnBytes > 0}
                <span
                  class={["absolute bottom-0 left-0", tight ? "h-px" : "h-0.5"]}
                  style:width="{((t.column.bytes / maxColumnBytes) * 100).toFixed(2)}%"
                  style:background-color={INK.primary}
                ></span>
              {/if}
              {#if labelled}
                {#if t.kind === "column"}
                  <!-- Over the storage line, haloed in the band's colour: a thin band's descenders cut it. -->
                  <span
                    class={[
                      "relative overflow-x-clip [text-shadow:1px_0_var(--halo),-1px_0_var(--halo),0_1px_var(--halo),0_-1px_var(--halo)]",
                      tight && "-mt-px leading-3",
                    ]}>{t.column.name}</span
                  >
                {:else if band.isFocus}
                  <span class="leading-4 font-semibold break-all whitespace-normal"
                    >{t.node.data.name}</span
                  >
                {:else if band.summary}
                  {@const names = (t.node.children ?? []).map((c) => c.data.name).join(" · ")}
                  {@const lines = Math.floor((h - 22) / 15)}
                  <span class="flex min-w-0 flex-1 flex-col gap-1">
                    <span class="flex min-w-0 items-baseline gap-2">
                      <span class="shrink-0">{t.node.data.name}</span>
                      {#if lines < 1}
                        <!-- Too short for a second line: the table names run on the first. -->
                        <span
                          class="min-w-0 flex-[1_1_0%] truncate leading-[15px] font-normal text-tinted"
                          >{names}</span
                        >
                      {/if}
                    </span>
                    {#if lines >= 1}
                      <span
                        class="line-clamp-(--lines) leading-[15px] font-normal whitespace-normal text-tinted"
                        style:--lines={lines}>{names}</span
                      >
                    {/if}
                  </span>
                {:else}
                  <span class="truncate">{t.node.data.name}</span>
                {/if}
              {/if}
            </button>
          {/each}
          <!-- The largest columns of a table too wide to name every column (see columnLabels). -->
          {#each columnLabels(bands, width, height) as label (label.key)}
            <span
              class="on-fill pointer-events-none absolute rounded-[2px] mark-label px-0.5 leading-[14px] whitespace-nowrap text-ink"
              style:left="{label.x}px"
              style:top="{label.y}px"
              style:background-color={focus.data.paint.fill}
              transition:fade={fading}
              aria-hidden="true">{label.name}</span
            >
          {/each}
        </div>
      </Layer>

      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Target })}
          {@const hint = `Click to ${action(data, focus, selectedKey)}`}
          {#if data.kind === "column"}
            {@const c = data.column}
            {@const table = data.table}
            <Tip
              title={c.name}
              paint={table.paint}
              sub="{c.type} · column {c.ordinal} of {table.columns.length} in {table.id}"
              comment={c.comment}
              facts={[
                { label: "Nulls", value: nullShare(c) },
                { label: "On disk", value: onDisk(c, table) },
              ]}
              strong="On disk"
              {hint}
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
              {hint}
            />
          {/if}
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
