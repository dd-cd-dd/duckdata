<script lang="ts">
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
  const TOP = 40;
  const LINE = 14;
  const wide = $derived(width >= 900);
  const labelWidth = $derived(wide ? 250 : 178);
  const stripWidth = $derived(wide ? 170 : 110);
  const col = $derived(Math.max(13, Math.min(44, (width - labelWidth - stripWidth - 28) / 12)));
  const heatLeft = $derived(labelWidth);
  const stripLeft = $derived(heatLeft + 12 * col + 16);
  const maxSwing = $derived(Math.max(...seasons.metros.map((m) => m.swing)));
  const sx = (swing: number) => (swing / maxSwing) * stripWidth;
  const ticks = $derived([0, 0.1, 0.2, 0.3].filter((t) => t <= maxSwing));

  /** Each shape's label: what its average year does, its size, and its strongest members. */
  const labels = $derived(
    seasons.shapes.map((shape) => {
      const fits = Math.floor((labelWidth - 12) / 5.6);
      const names = seasons.metros.slice(shape.start, shape.start + 3).map((m) => m.short);
      let examples = names[0] ?? "";
      for (const name of names.slice(1))
        if (examples.length + 2 + name.length <= fits) examples += `; ${name}`;
      return {
        high: `High ${shape.high}`,
        low: `Low ${shape.low}`,
        size: `${String(shape.count)} metros · ${wide ? "median swing" : "swing"} ${formatPercent(shape.median)}`,
        examples,
      };
    }),
  );
  const LABEL_HEIGHT = LINE * 4;
  // A shape is as tall as its rows or its label, whichever is taller, then a gap.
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
    return {
      left:
        right + TIP_WIDTH <= width
          ? right
          : Math.max(0, (at.col === undefined ? heatLeft : heatLeft + (at.col + 1) * col) + 12),
      top: Math.max(0, Math.min(height - 190, y - 20)),
    };
  });
</script>

{#snippet profile(metro: Metro, current: number | undefined)}
  {@const bar = 14}
  {@const h = 46}
  {@const scale = Math.max(CLAMP_TIP, ...metro.months.map(Math.abs))}
  <svg width={12 * bar} height={h + 12} class="mt-1.5 block" aria-hidden="true">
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
        y={h + 10}
        text-anchor="middle"
        font-size="9"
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
          font-size="11"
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
          font-size="11"
          fill={ink.secondary}>{t === 0 ? "0" : formatPercent(t).replace(".0", "")}</text
        >
      {/each}
      <text x={stripLeft} y={TOP - 24} font-size="11" fill={ink.secondary}>Swing</text>

      {#each seasons.shapes as shape, s (shape.start)}
        {@const top = tops[s] ?? 0}
        {@const label = labels[s]}
        {#if label !== undefined}
          <text x="0" y={top + 10} font-size="12" font-weight="600" fill={ink.primary}
            >{label.high}</text
          >
          <text x="0" y={top + 10 + LINE} font-size="12" font-weight="600" fill={ink.primary}
            >{label.low}</text
          >
          <text x="0" y={top + 10 + 2 * LINE} font-size="11" fill={ink.secondary}>{label.size}</text
          >
          <text x="0" y={top + 10 + 3 * LINE} font-size="11" fill={ink.secondary}
            >{label.examples}</text
          >
        {/if}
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
