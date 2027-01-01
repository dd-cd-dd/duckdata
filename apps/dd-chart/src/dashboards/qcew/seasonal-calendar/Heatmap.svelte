<script lang="ts" generics="T extends { readonly code: string; readonly name: string }">
  import type { Snippet } from "svelte";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { fit, textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { fill, type Group } from "./load";

  // Rows are grouped under small headings; a cell's colour is its departure from trend. The
  // pointer, a tap or the arrow keys pick a cell, and the tooltip snippet says what it is.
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
  /** The room above a group: its heading, and over the first the column names. */
  const HEAD = 20;
  const FONT = TEXT.tick;

  let width = $state(0);
  const labelWidth = $derived(
    Math.min(
      width * 0.45,
      Math.max(...groups.flatMap((g) => g.rows.map((r) => textWidth(r.name, FONT) + 10))),
    ),
  );
  const cell = $derived(Math.min(56, (width - labelWidth) / columns.length));

  const layout = $derived.by(() => {
    let y = 0;
    const lines: { row: T; y: number }[] = [];
    const heads = groups.map(({ label, rows }) => {
      const top = y + HEAD;
      lines.push(...rows.map((row, i) => ({ row, y: top + i * ROW })));
      y = top + rows.length * ROW;
      return { label, y: top, height: y - top };
    });
    return { heads, lines, height: y + 2 };
  });

  /** The picked cell: an index into layout.lines and a column. */
  let active = $state<{ line: number; col: number }>();
  const picked = $derived(active && layout.lines[active.line]);
  const clear = () => (active = undefined);
  const clamp = (v: number, count: number) => Math.max(0, Math.min(count - 1, v));

  function pick(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const y = e.clientY - box.top;
    const line = layout.lines.findIndex((l) => y >= l.y && y < l.y + ROW);
    const col = clamp(Math.floor((e.clientX - box.left - labelWidth) / cell), columns.length);
    active = line < 0 ? undefined : { line, col };
  }

  function onkeydown(e: KeyboardEvent) {
    const moves: Readonly<Record<string, readonly [lines: number, cols: number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    const move = moves[e.key];
    if (e.key === "Escape") clear();
    if (move === undefined) return;
    e.preventDefault();
    // The first arrow press shows the first cell rather than moving off it.
    active = active
      ? {
          line: clamp(active.line + move[0], layout.lines.length),
          col: clamp(active.col + move[1], columns.length),
        }
      : { line: 0, col: 0 };
  }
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
      onpointerdown={pick}
      onpointermove={pick}
      onpointercancel={clear}
      onpointerleave={(e) => {
        if (e.pointerType !== "touch") clear();
      }}
      onblur={clear}
      {onkeydown}
    >
      {#each columns as name, c (name)}
        <text
          x={labelWidth + (c + 0.5) * cell}
          y={HEAD - 6}
          text-anchor="middle"
          class={["tick", active?.col === c && "fill-ink font-semibold"]}
          >{name.slice(0, cell >= 26 ? 3 : 1)}</text
        >
      {/each}
      {#each layout.heads as head (head.label)}
        <text x={labelWidth - 6} y={head.y - 6} text-anchor="end" class="tick font-semibold"
          >{head.label}</text
        >
        <!-- The white field the cells sit on, so the room between groups keeps the background. -->
        <rect
          class="on-white"
          x={labelWidth - 1}
          y={head.y - 1}
          width={cell * columns.length + 1}
          height={head.height + 1}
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
            width={cell - 1}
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
        <!-- Below the row, so it never covers the one being read. -->
        <Tip
          title={picked.row.name}
          left={labelWidth + (active.col + 1) * cell + 8}
          top={picked.y + ROW + 4}
          width={288}
        >
          {@render tip(picked.row, active.col)}
        </Tip>
      {/if}
    </div>
  {/if}
</div>
