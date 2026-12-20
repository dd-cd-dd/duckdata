<script lang="ts">
  import { change, ink } from "../../../palette";
  import { formatChange, formatCount, formatQuarter } from "../format";
  import { fit } from "../text";
  import Tip from "../Tip.svelte";
  import type { Fingerprints, Sector } from "./load";

  let { data }: { data: Fingerprints } = $props();

  /**
   * Colour is the change on a power scale, so an ordinary ±2% year is plainly green or blue. It is
   * clearest at ±CLEAR and darkens on to ±CLAMP, so construction's −18% in 2009 stands apart from
   * a −10%; arts' −48% in 2020 is past the end.
   */
  const CLEAR = 0.1;
  const CLAMP = 0.2;
  /** Where the scale stops, in the ramp's own units: its tail, short of black. */
  const END = 1.5;
  const POWER = Math.log(END) / Math.log(CLAMP / CLEAR);
  const position = (c: number) => Math.sign(c) * (Math.min(CLAMP, Math.abs(c)) / CLEAR) ** POWER;
  const color = (c: number) => change(position(c));
  const KEY = [-0.2, -0.1, -0.05, -0.02, 0, 0.02, 0.05, 0.1, 0.2];

  const KEY_W = 264;

  const ROW = 14;
  const GAP = 2;
  const EPISODE = 20;
  const STRIP = 40;
  const AXIS = 18;
  const FONT = 11;

  let width = $state(0);
  const label = $derived(width < 760 ? 140 : 168);
  const plot = $derived(Math.max(0, width - label - 4));
  const n = $derived(data.quarters.length);
  const col = $derived(plot / n);
  const stripTop = EPISODE;
  const totalTop = EPISODE + STRIP + 10;
  const sectorTop = totalTop + ROW + 10;
  const rows = $derived([data.total, ...data.sectors]);
  const rowY = (r: number) => (r === 0 ? totalTop : sectorTop + (r - 1) * ROW);
  const bottom = $derived(sectorTop + data.sectors.length * ROW);
  const height = $derived(bottom + AXIS + 4);

  /** The hovered or keyboard-chosen cell (row 0 is all private), or a column of the top strip. */
  let active = $state<{ row: number; col: number } | undefined>();
  let bar = $state<number | undefined>();
  const column = $derived(bar ?? active?.col);

  function onpointermove(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const box = svg.getBoundingClientRect();
    const [x, y] = [e.clientX - box.left, e.clientY - box.top];
    const c = Math.floor((x - label) / col);
    if (c < 0 || c >= n) {
      [active, bar] = [undefined, undefined];
      return;
    }
    if (y < stripTop + STRIP + 4) {
      [active, bar] = [undefined, c];
      return;
    }
    bar = undefined;
    const r = rows.findIndex((_, i) => y >= rowY(i) - GAP / 2 && y < rowY(i) + ROW - GAP / 2);
    active = r < 0 ? undefined : { row: r, col: c };
  }

  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
      Home: [0, -Infinity],
      End: [0, Infinity],
    };
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const now = active ?? { row: 0, col: n - 1 };
    active = {
      row: Math.max(0, Math.min(rows.length - 1, now.row + (active ? step[0] : 0))),
      col: Math.max(0, Math.min(n - 1, now.col + (active ? step[1] : 0))),
    };
  }

  /** Every fifth year at its first quarter, or only the pointed-at quarter's year. */
  const ticks = $derived.by(() => {
    const at = data.quarters[column ?? -1];
    if (at !== undefined) return [{ i: column ?? 0, text: formatQuarter(at), on: true }];
    return data.quarters.flatMap((q, i) =>
      q % 4 === 0 && (q / 4) % (col * 4 < 22 ? 10 : 5) === 0
        ? [{ i, text: String(q / 4), on: false }]
        : [],
    );
  });

  function tipLeft(x: number, w: number): number {
    const right = x + col + 10;
    return Math.max(0, Math.min(right + w <= width ? right : x - w - 10, width - w));
  }
  const cell = $derived.by(() => {
    if (active === undefined) return undefined;
    const sector: Sector | undefined = rows[active.row];
    const quarter = data.quarters[active.col];
    if (sector === undefined || quarter === undefined) return undefined;
    return { sector, quarter, i: active.col, x: label + active.col * col, y: rowY(active.row) };
  });
  const flag = (i: number) => (i >= data.preliminary ? ", preliminary" : "");
</script>

<div class="font-chart space-y-2">
  <!-- The colour key: where the scale stops, and that hover gives the exact value. -->
  <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
    <span class="text-secondary">Jobs against the same quarter a year before</span>
    <svg width={KEY_W + 24} height="24" aria-hidden="true" class="overflow-visible">
      <defs>
        <linearGradient id="qcew-fingerprint-key">
          {#each { length: 21 }, i (i)}
            <stop offset={i / 20} stop-color={change((i / 10 - 1) * END)} />
          {/each}
        </linearGradient>
      </defs>
      <rect
        x="12"
        y="0.5"
        width={KEY_W}
        height="10"
        fill="url(#qcew-fingerprint-key)"
        stroke={ink.primary}
      />
      {#each KEY as v (v)}
        {@const x = 12 + ((position(v) / END + 1) / 2) * KEY_W}
        <line x1={x} x2={x} y1="11" y2="14" stroke={ink.primary} />
        <text {x} y="22" text-anchor="middle" font-size="10" fill={ink.primary}
          >{v === 0 ? "0" : `${v < 0 ? "−" : "+"}${String(Math.abs(v) * 100)}%`}</text
        >
      {/each}
    </svg>
    <span class="text-secondary"
      >Beyond ±20% takes the darkest shade; hover a cell for its value.</span
    >
  </div>

  <div class="relative" bind:clientWidth={width}>
    {#if width > 0}
      <svg
        {width}
        {height}
        role="grid"
        aria-roledescription="heatmap"
        aria-label="Change in private jobs from the same quarter a year before, by sector and quarter. Arrow keys move between cells."
        tabindex="0"
        class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
        {onpointermove}
        onpointerleave={() => ([active, bar] = [undefined, undefined])}
        {onkeydown}
        onblur={() => (active = undefined)}
      >
        <!-- Downturns, the quarters private jobs were below a year before, bracketed over the strip;
          and now, if many sectors shrink while the total grows. -->
        {#each [...data.downturns.map( (d) => ({ d, now: false }) ), ...(data.split ? [{ d: data.split.run, now: true }] : [])] as { d, now } (d.from)}
          {@const [x0, x1] = [label + d.from * col, label + (d.to + 1) * col]}
          <path
            d="M{x0 + 0.5},{EPISODE} v-4 H{x1 - 0.5} v4"
            fill="none"
            stroke={now ? ink.secondary : ink.primary}
          />
          <text
            x={Math.min(label + plot, Math.max(0, (x0 + x1) / 2))}
            y={EPISODE - 7}
            text-anchor={x1 > label + plot - 20 ? "end" : "middle"}
            font-size={FONT}
            font-weight={now ? 400 : 600}
            fill={now ? ink.secondary : ink.primary}>{d.label}</text
          >
        {/each}

        <!-- Top strip: how many sectors had fewer jobs than a year before. -->
        <text
          x={label - 8}
          y={stripTop + 10}
          text-anchor="end"
          font-size={FONT}
          fill={ink.secondary}>{fit("Sectors shrinking", label - 12, FONT)}</text
        >
        {#each [Math.round(data.sectors.length / 2)] as half (half)}
          {@const y = stripTop + STRIP - (half / data.sectors.length) * STRIP}
          <text x={label - 8} y={y + 4} text-anchor="end" font-size={FONT} fill={ink.secondary}
            >{half}</text
          >
          <line x1={label} x2={label + plot} y1={y} y2={y} stroke={ink.axis} />
        {/each}
        {#each data.breadth as b, i (i)}
          {#if b.of > 0 && b.shrank > 0}
            {@const h = (b.shrank / data.sectors.length) * STRIP}
            <rect
              x={label + i * col + (col > 4 ? 0.5 : 0)}
              y={stripTop + STRIP - h}
              width={Math.max(1, col - (col > 4 ? 1 : 0))}
              height={h}
              fill={change(-1)}
              opacity={column === undefined || column === i ? 1 : 0.5}
            />
          {/if}
        {/each}

        <!-- Rows: all private, then each sector, each on a white field. -->
        {#each [{ y: totalTop, count: 1 }, { y: sectorTop, count: data.sectors.length }] as field (field.y)}
          <rect
            class="on-white"
            x={label - GAP}
            y={field.y - GAP}
            width={plot + 2 * GAP}
            height={field.count * ROW + GAP}
            fill={ink.surface}
          />
        {/each}
        {#each rows as sector, r (sector.code)}
          {@const y = rowY(r)}
          {@const on = cell?.sector === sector}
          <text
            x={label - 8}
            y={y + ROW - 4}
            text-anchor="end"
            font-size={FONT}
            font-weight={r === 0 || on ? 600 : 400}
            fill={ink.primary}
            >{fit(sector.label, label - 12, FONT, r === 0 || on ? 600 : 400)}</text
          >
          {#each sector.change as c, i (i)}
            {#if c !== undefined}
              <rect x={label + i * col} {y} width={col + 0.3} height={ROW - GAP} fill={color(c)} />
            {:else}
              <!-- No change is near white, so a cell with no figure is struck through. -->
              <line
                class="on-white"
                x1={label + i * col}
                x2={label + (i + 1) * col}
                y1={y + (ROW - GAP) / 2}
                y2={y + (ROW - GAP) / 2}
                stroke={ink.mixed}
              />
            {/if}
          {/each}
        {/each}

        <!-- Year axis under the grid. -->
        {#each ticks as t (t.text)}
          {@const x = label + (t.i + 0.5) * col}
          {@const anchor = x > label + plot - 24 ? "end" : x < label + 24 ? "start" : "middle"}
          <line x1={x} x2={x} y1={bottom} y2={bottom + 3} stroke={ink.axis} />
          <text
            x={anchor === "end" ? label + plot : anchor === "start" ? label : x}
            y={bottom + AXIS - 2}
            text-anchor={anchor}
            font-size={FONT}
            font-weight={t.on ? 600 : 400}
            fill={t.on ? ink.primary : ink.secondary}>{t.text}</text
          >
        {/each}

        {#if cell !== undefined}
          <rect
            class="on-white"
            x={cell.x - 0.75}
            y={cell.y - 0.75}
            width={col + 1.5}
            height={ROW - GAP + 1.5}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
            pointer-events="none"
          />
        {/if}
      </svg>
    {/if}

    <p class="sr-only" role="status">
      {#if cell !== undefined}
        {@const c = cell.sector.change[cell.i]}
        {cell.sector.label}, {formatQuarter(cell.quarter)}: {c === undefined
          ? "not drawn"
          : formatChange(c)}
      {/if}
    </p>
    {#if cell !== undefined}
      {@const c = cell.sector.change[cell.i]}
      {@const jobs = cell.sector.jobs[cell.i]}
      <Tip
        title={cell.sector.name}
        sub="{formatQuarter(cell.quarter)}{flag(cell.i)}"
        facts={[
          ...(jobs === undefined
            ? []
            : [
                { label: "Jobs", value: formatCount(jobs[0]) },
                { label: "A year before", value: formatCount(jobs[1]) },
              ]),
          { label: "Change", value: c === undefined ? "not drawn" : formatChange(c), strong: true },
        ]}
        note={cell.sector.artifact[cell.i]}
        left={tipLeft(cell.x, 256)}
        top={cell.y + ROW + 4}
      />
    {:else if bar !== undefined}
      {@const q = data.quarters[bar]}
      {@const b = data.breadth[bar]}
      {@const t = data.total.change[bar]}
      {#if q !== undefined && b !== undefined}
        <Tip
          title="{formatQuarter(q)}{flag(bar)}"
          sub="{b.shrank} of {b.of} sectors had fewer jobs than a year before"
          facts={t === undefined ? [] : [{ label: "All private jobs", value: formatChange(t) }]}
          left={tipLeft(label + bar * col, 256)}
          top={stripTop + STRIP + 6}
        />
      {/if}
    {/if}
  </div>
</div>
