<script lang="ts">
  import { TEXT } from "../../../font";
  import { change, ink } from "../../../palette";
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { pointing } from "../ui";
  import { fill, type Metro, type Seasons } from "./model";

  let { shapes }: { shapes: Seasons["shapes"] } = $props();

  /** A row of the chart, and the month column if one is meant. */
  interface Cell {
    readonly row: number;
    readonly col: number | undefined;
  }
  let width = $state(0);
  // The cell under the pointer or the keyboard's cursor.
  let active = $state.raw<Cell>();
  // The one clicked, or picked in the search box: shown whenever the pointer and keys are elsewhere.
  let found = $state.raw<Cell>();
  let svg = $state.raw<SVGSVGElement>();
  const id = $props.id();

  const ROW = 2;
  const GAP = 14;
  const TOP = 42;
  const LINE = 15;
  const wide = $derived(width >= 900);
  // Two names beside each shape, at about 0.48 em a character, then 8 px before the first column.
  const heatLeft = $derived(
    Math.ceil(
      8 +
        TEXT.markLabel *
          0.48 *
          Math.max(...shapes.flatMap((s) => s.slice(0, 2).map((m) => m.short.length))),
    ),
  );
  const stripWidth = $derived(wide ? 170 : 56);
  const stripGap = $derived(wide ? 16 : 10);
  /** What the months share: the chart less the names, the bars and, if there is room, the tooltip. */
  const col = $derived(
    Math.max(9, Math.min(54, (width - heatLeft - stripGap - stripWidth - (wide ? 240 : 6)) / 12)),
  );
  const stripLeft = $derived(heatLeft + 12 * col + stripGap);
  const stripRight = $derived(stripLeft + stripWidth);
  /** The swing axis ends on the 10% above the biggest. */
  const tens = $derived(Math.ceil(Math.max(...shapes.flat().map((m) => m.swing)) * 10));
  const sx = (swing: number) => stripLeft + ((swing * 10) / tens) * stripWidth;
  const ticks = $derived(
    wide ? Array.from({ length: tens + 1 }, (_, i) => i / 10) : [0, tens / 10],
  );

  /** A shape is as tall as its rows or its two names, whichever is taller, then a gap. */
  const { blocks, rows, height } = $derived.by(() => {
    let height = TOP;
    const rows: { readonly metro: Metro; readonly y: number }[] = [];
    const blocks = shapes.map((metros) => {
      const top = height;
      height += Math.max(metros.length * ROW, 2 * LINE) + GAP;
      metros.forEach((metro, i) => rows.push({ metro, y: top + i * ROW }));
      return { names: metros.slice(0, 2), top, bottom: top + metros.length * ROW };
    });
    return { blocks, rows, height };
  });

  const at = $derived.by(() => {
    const cell = active ?? found;
    const row = cell && rows[cell.row];
    return cell && row && { ...cell, ...row };
  });

  /** Pick the metro once the text fits only one name, and bring its row into view. */
  function search(e: Event & { readonly currentTarget: HTMLInputElement }) {
    const text = e.currentTarget.value.trim().toLowerCase();
    const hits = rows.filter(({ metro }) => metro.name.toLowerCase().includes(text));
    const [hit] = hits;
    found = hit && hits.length === 1 ? { row: rows.indexOf(hit), col: undefined } : undefined;
    if (found === undefined || hit === undefined || svg === undefined) return;
    const y = svg.getBoundingClientRect().top + hit.y;
    if (y < 80 || y > innerHeight - 200) scrollBy({ top: y - innerHeight / 3, behavior: "smooth" });
  }

  function point(px: number, py: number) {
    const row = rows.findIndex(({ y }) => py >= y && py < y + ROW);
    const c = Math.floor((px - heatLeft) / col);
    active = row < 0 || c < 0 || px > stripRight ? undefined : { row, col: c < 12 ? c : undefined };
  }

  function key(e: KeyboardEvent) {
    if (e.key === "Escape" && at !== undefined) {
      active = found = undefined;
      e.preventDefault();
      return;
    }
    const step = e.key === "ArrowUp" ? -1 : e.key === "ArrowDown" ? 1 : 0;
    const across = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (step === 0 && across === 0) return;
    e.preventDefault();
    const now = at ?? { row: -1, col: undefined };
    active = {
      row: Math.max(0, Math.min(rows.length - 1, now.row + step)),
      col:
        across === 0
          ? now.col
          : Math.max(0, Math.min(11, (now.col ?? (across > 0 ? -1 : 12)) + across)),
    };
  }
</script>

<label class="flex items-center gap-2 text-sm whitespace-nowrap text-secondary">
  Find a metro
  <input
    type="search"
    list="{id}-names"
    placeholder="Name, e.g. Denver"
    class="w-64 min-w-0 rounded border border-axis px-2 py-1 text-ink"
    oninput={search}
  />
</label>
<datalist id="{id}-names">
  {#each rows.map(({ metro }) => metro.name).toSorted((a, b) => a.localeCompare(b)) as name (name)}
    <option value={name}></option>
  {/each}
</datalist>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      bind:this={svg}
      {width}
      {height}
      role="listbox"
      aria-label="Seasonal pattern of total nonfarm jobs in every metro, one row per metro and one column per month, grouped into {shapes.length} shapes: arrow keys move between metros and months, Esc leaves"
      aria-activedescendant={at === undefined ? undefined : `${id}-${String(at.row)}`}
      tabindex="0"
      class="block touch-pan-y outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(point, () => (active = undefined))}
      onclick={() => (found = active?.row === found?.row ? undefined : active)}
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
          >{month.slice(0, col >= 28 ? 3 : 1)}</text
        >
      {/each}
      <text x={stripRight} y={TOP - 27} text-anchor="end" class="axis-title">Swing, % of jobs</text>
      {#each ticks as t, i (t)}
        <text
          x={sx(t)}
          y={TOP - 8}
          text-anchor={i === 0 ? "start" : i === ticks.length - 1 ? "end" : "middle"}
          class="tick">{i === 0 ? "0" : formatPercent(t, 0)}</text
        >
      {/each}

      {#each blocks as { names, top, bottom } (top)}
        {#each names as metro, i (metro.code)}
          <text x="0" y={top + 10 + i * LINE} class="mark-label" fill={ink.primary}
            >{metro.short}</text
          >
        {/each}
        {#each ticks as t (t)}
          <line x1={sx(t)} x2={sx(t)} y1={top} y2={bottom} stroke={ink.hairline} />
        {/each}
        <rect
          class="on-white"
          x={heatLeft - 1}
          y={top - 1}
          width={12 * col + 1}
          height={bottom - top + 2}
          fill={ink.surface}
        />
      {/each}
      {#each rows as { metro, y }, row (metro.code)}
        <g
          role="option"
          id="{id}-{row}"
          aria-selected={at?.row === row}
          aria-label="{metro.name}: swing {formatPercent(metro.swing)}, highest in {MONTHS[
            metro.peak
          ]}, lowest in {MONTHS[metro.trough]}"
          shape-rendering="crispEdges"
        >
          {#each metro.months as v, c (c)}
            <rect x={heatLeft + c * col} {y} width={col - 1} height={ROW} fill={fill(v)} />
          {/each}
          <rect
            x={stripLeft}
            {y}
            width={Math.max(0.5, sx(metro.swing) - stripLeft)}
            height={ROW}
            fill={ink.mixed}
          />
        </g>
      {/each}

      {#if at !== undefined}
        <!-- On the field black with a white edge outside it, to show on every cell. -->
        {#each [{ x: heatLeft, width: 12 * col - 1, on: "on-white", stroke: ink.surface, out: 2.75, w: 1 }, { x: heatLeft, width: 12 * col - 1, on: "on-white", stroke: ink.primary, out: 1.5, w: 1.5 }, { x: stripLeft, width: stripWidth, on: "", stroke: ink.primary, out: 1.5, w: 1.5 }] as box, i (i)}
          <rect
            class={box.on}
            x={box.x - box.out}
            y={at.y - box.out}
            width={box.width + 2 * box.out}
            height={ROW + 2 * box.out}
            fill="none"
            stroke={box.stroke}
            stroke-width={box.w}
          />
        {/each}
      {/if}
    </svg>
    {#if at !== undefined}
      {@const { metro: m, col: current } = at}
      {@const fact = (i: number, label = "") => ({
        label: `${label}${MONTHS[i] ?? ""}`,
        value: formatChange(m.months[i] ?? 0),
      })}
      {@const [bar, half] = [14, 23]}
      <!-- The bars fill their height at the metro's own biggest month, or ±1.5% if flatter. -->
      {@const scale = half / Math.max(0.015, ...m.months.map(Math.abs))}
      <Tip
        x={wide ? stripRight : heatLeft + (current === undefined ? 0 : (current + 1) * col)}
        gap={8}
        top={at.y + 10}
        title={m.name}
        facts={[
          { label: "Swing", value: formatPercent(m.swing), strong: true },
          fact(m.peak, "Highest, "),
          fact(m.trough, "Lowest, "),
          ...(current === undefined || current === m.peak || current === m.trough
            ? []
            : [fact(current)]),
        ]}
      >
        <svg width={12 * bar} height={2 * half + 14} class="mt-1.5 block" aria-hidden="true">
          <line x2={12 * bar} y1={half} y2={half} stroke={ink.axis} />
          {#each m.months as v, i (i)}
            <rect
              x={i * bar + 2}
              y={half - Math.max(0, v) * scale}
              width={bar - 4}
              height={Math.max(0.5, Math.abs(v) * scale)}
              fill={change(Math.sign(v))}
              stroke={i === current ? ink.primary : "none"}
              stroke-width="1.5"
            />
            <text
              x={i * bar + bar / 2}
              y={2 * half + 12}
              text-anchor="middle"
              class="mark-label"
              font-weight={i === current ? 600 : 400}
              fill={i === current ? ink.primary : ink.secondary}>{MONTHS[i]?.[0]}</text
            >
          {/each}
        </svg>
      </Tip>
    {/if}
  {/if}
</div>
