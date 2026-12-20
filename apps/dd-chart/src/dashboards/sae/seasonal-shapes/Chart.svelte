<script lang="ts">
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { fill, type Metro, type Seasons } from "./model";

  let { seasons }: { seasons: Seasons } = $props();

  let width = $state(0);
  // The row under the pointer or the keyboard's cursor, and the month column under the pointer.
  let active = $state.raw<{ readonly row: number; readonly col: number | undefined }>();
  // The row picked by name in the search box: shown whenever the pointer and keys are elsewhere.
  let found = $state<number>();
  let svg = $state.raw<SVGSVGElement>();
  const id = $props.id();

  const ROW = 2;
  const GAP = 14;
  const TOP = 42;
  const LINE = 15;
  const wide = $derived(width >= 900);
  /** Each shape's two biggest swings, named beside its first rows. */
  const names = $derived(
    seasons.shapes.map((shape) =>
      seasons.metros.slice(shape.start, shape.start + Math.min(2, shape.count)).map((m) => m.short),
    ),
  );
  // Names at about 0.48 em a character, then 8 px before the first column.
  const labelWidth = $derived(
    Math.ceil(8 + TEXT.markLabel * 0.48 * Math.max(...names.flat().map((n) => n.length))),
  );
  const stripWidth = $derived(wide ? 170 : 56);
  const stripGap = $derived(wide ? 16 : 10);
  /** What the months share: the chart less the names, the bars and, if there is room, the tooltip. */
  const col = $derived(
    Math.max(9, Math.min(54, (width - labelWidth - stripGap - stripWidth - (wide ? 240 : 6)) / 12)),
  );
  const heatLeft = $derived(labelWidth);
  const stripLeft = $derived(heatLeft + 12 * col + stripGap);
  const maxSwing = $derived(Math.max(...seasons.metros.map((m) => m.swing)));
  const sx = (swing: number) => (swing / maxSwing) * stripWidth;
  const ticks = $derived((wide ? [0, 0.1, 0.2, 0.3] : [0, 0.2]).filter((t) => t <= maxSwing));

  const LABEL_HEIGHT = LINE * 2;
  // A shape is as tall as its rows or its names, whichever is taller, then a gap.
  const tops = $derived.by(() => {
    let y = TOP;
    return seasons.shapes.map((shape) => {
      const top = y;
      y += Math.max(shape.count * ROW, LABEL_HEIGHT) + GAP;
      return top;
    });
  });
  const height = $derived(
    (tops.at(-1) ?? TOP) + Math.max((seasons.shapes.at(-1)?.count ?? 0) * ROW, LABEL_HEIGHT) + 4,
  );
  const rowY = (row: number): number => {
    const metro = seasons.metros[row];
    const shape = metro === undefined ? undefined : seasons.shapes[metro.shape];
    if (metro === undefined || shape === undefined) return 0;
    return (tops[metro.shape] ?? 0) + (row - shape.start) * ROW;
  };

  const at = $derived.by(() => {
    const shown = active ?? (found === undefined ? undefined : { row: found, col: undefined });
    const metro = shown === undefined ? undefined : seasons.metros[shown.row];
    return shown === undefined || metro === undefined ? undefined : { metro, ...shown };
  });

  /** Pick the metro whose name is typed in full, and bring its row into view. */
  function search(e: Event) {
    const name = e.currentTarget instanceof HTMLInputElement ? e.currentTarget.value : "";
    const row = seasons.metros.findIndex((m) => m.name === name);
    found = row < 0 ? undefined : row;
    if (found === undefined || svg === undefined) return;
    const y = svg.getBoundingClientRect().top + rowY(found);
    if (y < 80 || y > innerHeight - 200) scrollBy({ top: y - innerHeight / 3, behavior: "smooth" });
  }

  function point(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : null
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    if (px < heatLeft || px > stripLeft + stripWidth) {
      active = undefined;
      return;
    }
    const s = seasons.shapes.findIndex(
      (shape, i) => py >= (tops[i] ?? 0) && py < (tops[i] ?? 0) + shape.count * ROW,
    );
    const shape = seasons.shapes[s];
    if (shape === undefined) {
      active = undefined;
      return;
    }
    const c = Math.floor((px - heatLeft) / col);
    active = {
      row: shape.start + Math.floor((py - (tops[s] ?? 0)) / ROW),
      col: c >= 0 && c < 12 ? c : undefined,
    };
  }

  function key(e: KeyboardEvent) {
    if (e.key === "Escape" && (active ?? found) !== undefined) {
      active = undefined;
      found = undefined;
      e.preventDefault();
      return;
    }
    const step = e.key === "ArrowUp" ? -1 : e.key === "ArrowDown" ? 1 : 0;
    const across = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (step === 0 && across === 0) return;
    e.preventDefault();
    const now = active ?? { row: found ?? -1, col: undefined };
    active = {
      row: Math.max(0, Math.min(seasons.metros.length - 1, now.row + step)),
      col:
        across === 0
          ? now.col
          : Math.max(0, Math.min(11, (now.col ?? (across > 0 ? -1 : 12)) + across)),
    };
  }

  /** The tooltip's bars fill their height at the metro's own biggest month, or ±1.5% if flatter. */
  const CLAMP_TIP = 0.015;
  const TIP_WIDTH = 228;
  const tip = $derived.by(() => {
    if (at === undefined) return undefined;
    const right = stripLeft + stripWidth + 8;
    const y = rowY(at.row);
    // Beside the row, else beside its month, else under the row and flush with the chart's edge.
    if (right + TIP_WIDTH <= width) return { left: right, top: Math.min(height - 190, y - 20) };
    const left = heatLeft + (at.col === undefined ? 0 : (at.col + 1) * col) + 12;
    return left + TIP_WIDTH <= width
      ? { left, top: Math.min(height - 190, y - 20) }
      : { left: Math.max(0, width - TIP_WIDTH), top: y + 10 };
  });
</script>

{#snippet profile(metro: Metro, current: number | undefined)}
  {@const bar = 14}
  {@const h = 46}
  {@const scale = Math.max(CLAMP_TIP, ...metro.months.map(Math.abs))}
  <svg width={12 * bar} height={h + 14} class="mt-1.5 block" aria-hidden="true">
    <g class="on-white">
      <rect width={12 * bar} height={h} fill={ink.surface} />
      <line x1="0" x2={12 * bar} y1={h / 2} y2={h / 2} stroke={ink.axis} />
      {#each metro.months as v, i (i)}
        {@const len = (Math.abs(v) / scale) * (h / 2)}
        <rect
          x={i * bar + 2}
          y={v >= 0 ? h / 2 - len : h / 2}
          width={bar - 4}
          height={Math.max(0.5, len)}
          fill={fill(v)}
          stroke={i === current ? ink.primary : "none"}
          stroke-width="1.5"
        />
      {/each}
    </g>
    {#each MONTHS as month, i (month)}
      <text
        x={i * bar + bar / 2}
        y={h + 12}
        text-anchor="middle"
        class="mark-label"
        font-weight={i === current ? 600 : 400}
        fill={i === current ? ink.primary : ink.secondary}>{month[0]}</text
      >
    {/each}
  </svg>
{/snippet}

<label class="flex items-center gap-2 text-sm text-secondary">
  Find a metro
  <input
    type="search"
    list="{id}-names"
    placeholder="Name, e.g. Denver"
    class="w-64 max-w-full rounded border border-axis px-2 py-1 text-ink"
    oninput={search}
  />
</label>
<datalist id="{id}-names">
  {#each seasons.metros.toSorted((a, b) => a.name.localeCompare(b.name)) as m (m.code)}
    <option value={m.name}></option>
  {/each}
</datalist>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      bind:this={svg}
      {width}
      {height}
      role="listbox"
      aria-label="Seasonal pattern of total nonfarm jobs in every metro, one row per metro and one column per month, grouped into {seasons
        .shapes.length} shapes: arrow keys move between metros and months, Esc leaves"
      aria-activedescendant={at === undefined ? undefined : `${id}-${String(at.row)}`}
      tabindex="0"
      class="block outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      onpointermove={point}
      onpointerleave={() => (active = undefined)}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      {#each MONTHS as month, i (month)}
        <text
          x={heatLeft + i * col + col / 2}
          y={TOP - 8}
          text-anchor="middle"
          class="mark-label"
          font-weight={at?.col === i ? 600 : 400}
          fill={at?.col === i ? ink.primary : ink.secondary}
          >{wide ? month.slice(0, 3) : month[0]}</text
        >
      {/each}
      {#each ticks as t (t)}
        <text
          x={stripLeft + sx(t)}
          y={TOP - 8}
          text-anchor={t === 0 ? "start" : "middle"}
          class="tick">{t === 0 ? "0" : formatPercent(t, 0)}</text
        >
      {/each}
      <text x={stripLeft} y={TOP - 27} class="axis-title">Swing</text>

      {#each seasons.shapes as shape, s (shape.start)}
        {@const top = tops[s] ?? 0}
        {#each names[s] ?? [] as name, i (name)}
          <text x="0" y={top + 10 + i * LINE} class="mark-label" fill={ink.primary}>{name}</text>
        {/each}
        {#each ticks as t (t)}
          <line
            x1={stripLeft + sx(t)}
            x2={stripLeft + sx(t)}
            y1={top}
            y2={top + shape.count * ROW}
            stroke={ink.hairline}
          />
        {/each}
        <rect
          class="on-white"
          x={heatLeft - 1}
          y={top - 1}
          width={12 * col + 1}
          height={shape.count * ROW + 2}
          fill={ink.surface}
        />
        {#each seasons.metros.slice(shape.start, shape.start + shape.count) as metro, r (metro.code)}
          {@const y = top + r * ROW}
          <g
            role="option"
            id="{id}-{shape.start + r}"
            aria-selected={at?.row === shape.start + r}
            aria-label="{metro.name}: swing {formatPercent(metro.swing)}, highest in {MONTHS[
              metro.peak
            ]}, lowest in {MONTHS[metro.trough]}"
          >
            {#each metro.months as v, c (c)}
              <rect
                x={heatLeft + c * col}
                {y}
                width={col - 1}
                height={ROW}
                fill={fill(v)}
                shape-rendering="crispEdges"
              />
            {/each}
            <rect
              x={stripLeft}
              {y}
              width={Math.max(0.5, sx(metro.swing))}
              height={ROW}
              fill={ink.mixed}
              shape-rendering="crispEdges"
            />
          </g>
        {/each}
      {/each}

      {#if at !== undefined}
        {@const y = rowY(at.row)}
        <!-- On the field black with a white edge outside it, to show on every cell. -->
        {#each [{ x: heatLeft, width: 12 * col - 1, on: "on-white", stroke: ink.surface, out: 2.75, w: 1 }, { x: heatLeft, width: 12 * col - 1, on: "on-white", stroke: ink.primary, out: 1.5, w: 1.5 }, { x: stripLeft, width: stripWidth, on: "", stroke: ink.primary, out: 1.5, w: 1.5 }] as box, i (i)}
          <rect
            class={box.on}
            x={box.x - box.out}
            y={y - box.out}
            width={box.width + 2 * box.out}
            height={ROW + 2 * box.out}
            fill="none"
            stroke={box.stroke}
            stroke-width={box.w}
            pointer-events="none"
          />
        {/each}
      {/if}
    </svg>
    {#if at !== undefined && tip !== undefined}
      {@const m = at.metro}
      <Tip
        left={tip.left}
        top={tip.top}
        title={m.name}
        facts={[
          { label: "Swing", value: formatPercent(m.swing), strong: true },
          { label: `Highest, ${MONTHS[m.peak] ?? ""}`, value: formatChange(m.months[m.peak] ?? 0) },
          {
            label: `Lowest, ${MONTHS[m.trough] ?? ""}`,
            value: formatChange(m.months[m.trough] ?? 0),
          },
          ...(at.col !== undefined && at.col !== m.peak && at.col !== m.trough
            ? [{ label: MONTHS[at.col] ?? "", value: formatChange(m.months[at.col] ?? 0) }]
            : []),
        ]}
      >
        {@render profile(m, at.col)}
      </Tip>
    {/if}
  {/if}
</div>
