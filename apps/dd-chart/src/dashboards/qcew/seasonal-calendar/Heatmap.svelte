<script lang="ts" generics="T extends { readonly code: string; readonly name: string }">
  import type { Snippet } from "svelte";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { fit, textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { fill, type Group } from "./load";

  // Rows are grouped under small headings; a cell's colour is its index against the trend. The
  // pointer or the arrow keys pick a cell, and the tooltip snippet says what it is.
  let {
    groups,
    columns,
    values,
    label,
    tip,
  }: {
    groups: readonly Group<T>[];
    /** Column names, long form; the header shortens them to fit. */
    columns: readonly string[];
    values: (row: T) => readonly number[];
    /** What the chart shows, for screen readers. */
    label: string;
    tip: Snippet<[T, number]>;
  } = $props();

  const ROW = 14;
  const GAP = 7;
  const AXIS = 20;
  const FONT = TEXT.tick;

  let width = $state(0);
  const CELL = 8;
  // Names on the left, group brackets on the right; the cells take what is left, CELL at least. A
  // narrow chart gives the brackets' room to the names.
  const groupWidth = $derived(
    width < 360
      ? 0
      : groups.reduce(
          (w, g) => (g.label === "" ? w : Math.max(w, textWidth(g.label, FONT) + 18)),
          0,
        ),
  );
  const labelWidth = $derived(
    Math.min(
      Math.max(120, Math.min(width * 0.45, width - groupWidth - CELL * columns.length)),
      groups.reduce(
        (w, g) => g.rows.reduce((v, r) => Math.max(v, textWidth(r.name, FONT) + 10), w),
        0,
      ),
    ),
  );
  const cell = $derived(
    Math.max(CELL, Math.min(56, (width - labelWidth - groupWidth) / columns.length)),
  );
  const header = $derived((name: string) =>
    cell >= 26 ? name.slice(0, 3) : cell >= 10 ? name.slice(0, 1) : "",
  );

  const layout = $derived.by(() => {
    let y = AXIS;
    const heads: { label: string; y: number; end: number }[] = [];
    const lines: { row: T; y: number }[] = [];
    /** The white fields the cells sit on: one a group, so the gaps between keep the background. */
    const fields: { y: number; height: number }[] = [];
    for (const group of groups) {
      const top = y;
      for (const row of group.rows) {
        lines.push({ row, y });
        y += ROW;
      }
      fields.push({ y: top - 1, height: y - top + 1 });
      if (groupWidth > 0 && group.label !== "")
        heads.push({ label: group.label, y: top, end: y - 1 });
      y += GAP;
    }
    return { heads, lines, fields, height: y - GAP + 2 };
  });

  /** The picked cell: an index into layout.lines and a column. */
  let active = $state<{ line: number; col: number }>();
  const picked = $derived(active && layout.lines[active.line]);

  function pick(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - box.left - labelWidth;
    const y = e.clientY - box.top;
    const line = layout.lines.findIndex((l) => y >= l.y && y < l.y + ROW);
    const col = Math.floor(x / cell);
    active =
      line >= 0 && col >= 0 && col < columns.length
        ? { line, col }
        : line >= 0 && x < 0
          ? { line, col: active?.line === line ? active.col : 0 }
          : undefined;
  }

  function onkeydown(e: KeyboardEvent) {
    const now = active ?? { line: 0, col: 0 };
    const moves: Record<string, { line: number; col: number }> = {
      ArrowUp: { line: Math.max(0, now.line - 1), col: now.col },
      ArrowDown: { line: Math.min(layout.lines.length - 1, now.line + 1), col: now.col },
      ArrowLeft: { line: now.line, col: Math.max(0, now.col - 1) },
      ArrowRight: { line: now.line, col: Math.min(columns.length - 1, now.col + 1) },
    };
    const next = moves[e.key];
    if (next) {
      // The first arrow press shows the first cell rather than moving off it.
      active = active === undefined ? now : next;
      e.preventDefault();
    } else if (e.key === "Escape" && active) {
      active = undefined;
      e.preventDefault();
    }
  }

  // The tooltip sits beside the cell, flipped left when it would leave the chart.
  const TIP = 288;
  const tipX = $derived(
    active === undefined
      ? 0
      : labelWidth + (active.col + 1) * cell + 8 + TIP > width
        ? Math.max(0, labelWidth + active.col * cell - TIP - 8)
        : labelWidth + (active.col + 1) * cell + 8,
  );
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      height={layout.height}
      role="grid"
      aria-roledescription="heatmap"
      aria-label="{label}. Arrow keys move between cells."
      tabindex="0"
      class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointermove={pick}
      onpointerleave={() => (active = undefined)}
      onblur={() => (active = undefined)}
      {onkeydown}
    >
      {#each columns as name, c (name)}
        <text
          x={labelWidth + (c + 0.5) * cell}
          y={AXIS - 6}
          text-anchor="middle"
          class={["tick", active?.col === c && "fill-ink font-semibold"]}>{header(name)}</text
        >
      {/each}
      {#each layout.heads as head (head.label)}
        {@const x = labelWidth + cell * columns.length + 6}
        <path
          d="M{x},{head.y + 0.5}h3V{head.end - 0.5}h-3"
          fill="none"
          stroke={ink.axis}
          stroke-width="1"
        />
        <text
          x={x + 8}
          y={head.y + Math.min(ROW, head.end - head.y) / 2}
          dominant-baseline="central"
          class="mark-label"
          fill={ink.secondary}>{head.label}</text
        >
      {/each}
      {#each layout.fields as field (field.y)}
        <rect
          class="on-white"
          x={labelWidth - 1}
          y={field.y}
          width={cell * columns.length + 1}
          height={field.height}
          fill={ink.surface}
        />
      {/each}
      {#each layout.lines as line, l (line.row.code)}
        <text
          x={labelWidth - 6}
          y={line.y + ROW / 2}
          dominant-baseline="central"
          text-anchor="end"
          class={["tick fill-ink", active?.line === l && "font-semibold"]}
          >{fit(line.row.name, labelWidth - 10, FONT)}</text
        >
        {#each values(line.row) as value, c (c)}
          <rect
            x={labelWidth + c * cell}
            y={line.y}
            width={Math.max(0, cell - 1)}
            height={ROW - 1}
            fill={fill(value)}
          />
        {/each}
      {/each}
      {#if active && picked}
        <rect
          class="on-white"
          x={labelWidth + active.col * cell - 0.5}
          y={picked.y - 0.5}
          width={cell}
          height={ROW}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
          pointer-events="none"
        />
      {/if}
    </svg>
    <div role="status">
      {#if active && picked}
        <Tip title={picked.row.name} left={tipX} top={Math.max(0, picked.y - 8)} width="w-72">
          {@render tip(picked.row, active.col)}
        </Tip>
      {/if}
    </div>
  {/if}
</div>
