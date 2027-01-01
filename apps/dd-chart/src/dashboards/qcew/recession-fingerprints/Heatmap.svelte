<script lang="ts">
  import { TEXT } from "../../../font";
  import { change, ink } from "../../../palette";
  import { formatChange, formatCount, formatQuarter } from "../format";
  import { fit } from "../text";
  import Tip from "../Tip.svelte";
  import { artifact, shrinking, type Fingerprints } from "./load";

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
  const KEY = [-0.2, -0.1, -0.05, 0, 0.05, 0.1, 0.2];
  const KEY_W = 264;

  const ROW = 16;
  const GAP = 2;
  const STRIP = 48;
  const AXIS = 20;
  const stripTop = 20;
  const stripBottom = stripTop + STRIP;
  const totalTop = stripBottom + 10;
  const sectorTop = totalTop + ROW + 10;

  let width = $state(0);
  const label = $derived(width < 760 ? 140 : 168);
  const plot = $derived(Math.max(0, width - label - 4));
  const n = $derived(data.quarters.length);
  const col = $derived(plot / n);
  const rows = $derived([data.total, ...data.sectors]);
  const rowY = (r: number) => (r === 0 ? totalTop : sectorTop + (r - 1) * ROW);
  const bottom = $derived(rowY(rows.length));
  /** Per column, the sectors with fewer jobs than a year before. */
  const breadth = $derived(
    data.quarters.map((_, i) => shrinking(data.sectors.map((s) => s.change[i]))),
  );
  const barHeight = (sectors: number) => (sectors / data.sectors.length) * STRIP;
  const half = $derived(Math.round(data.sectors.length / 2));

  /** The picked cell: row 0 is all private, row −1 the strip of bars. */
  let active = $state<{ row: number; col: number }>();

  function pick(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const y = e.clientY - box.top;
    const c = Math.floor((e.clientX - box.left - label) / col);
    const row = y < totalTop - 5 ? -1 : y < sectorTop ? 0 : 1 + Math.floor((y - sectorTop) / ROW);
    active = c >= 0 && c < n && row < rows.length ? { row, col: c } : undefined;
  }

  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") active = undefined;
    const now = active ?? { row: 0, col: n - 1 };
    const moves: Partial<Record<string, typeof now>> = {
      ArrowUp: { ...now, row: Math.max(-1, now.row - 1) },
      ArrowDown: { ...now, row: Math.min(rows.length - 1, now.row + 1) },
      ArrowLeft: { ...now, col: Math.max(0, now.col - 1) },
      ArrowRight: { ...now, col: Math.min(n - 1, now.col + 1) },
      Home: { ...now, col: 0 },
      End: { ...now, col: n - 1 },
    };
    const next = moves[e.key];
    if (next === undefined) return;
    e.preventDefault();
    // The first press shows the latest quarter rather than moving off it.
    active = active === undefined ? now : next;
  }
</script>

<div class="font-chart space-y-2">
  <!-- The colour key: where the scale stops. -->
  <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
    <span class="axis-title">Change in jobs in a year</span>
    <svg width={KEY_W + 40} height="26" aria-hidden="true" class="overflow-visible">
      <defs>
        <linearGradient id="qcew-fingerprint-key">
          {#each { length: 21 }, i (i)}
            <stop offset={i / 20} stop-color={change((i / 10 - 1) * END)} />
          {/each}
        </linearGradient>
      </defs>
      <rect x="20" y="0.5" width={KEY_W} height="10" fill="url(#qcew-fingerprint-key)" />
      {#each KEY as v (v)}
        {@const x = 20 + ((position(v) / END + 1) / 2) * KEY_W}
        <line x1={x} x2={x} y1="11" y2="14" stroke={ink.axis} />
        <!-- The darkest shades take everything past the ends. -->
        <text {x} y="25" text-anchor="middle" class="tick"
          >{v === -CLAMP ? "≤" : v === CLAMP ? "≥" : ""}{formatChange(v, 0)}</text
        >
      {/each}
    </svg>
  </div>

  <div class="relative" bind:clientWidth={width}>
    {#if width > 0}
      <svg
        {width}
        height={bottom + AXIS + 4}
        role="grid"
        aria-roledescription="heatmap"
        aria-label="Change in private jobs from the same quarter a year before, by sector and quarter. Arrow keys move between cells."
        tabindex="0"
        class="block touch-pan-y overflow-visible outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
        onpointerdown={pick}
        onpointermove={pick}
        onpointercancel={() => (active = undefined)}
        onpointerleave={(e) => {
          // A tap keeps its cell once the finger lifts.
          if (e.pointerType !== "touch") active = undefined;
        }}
        {onkeydown}
        onblur={() => (active = undefined)}
      >
        <!-- Downturns, bracketed over the strip. A narrow chart has room for only the year each began. -->
        {#each data.downturns as d (d.from)}
          {@const [x0, x1] = [label + d.from * col, label + (d.to + 1) * col]}
          <path d="M{x0 + 0.5},{stripTop} v-4 H{x1 - 0.5} v4" fill="none" stroke={ink.primary} />
          <text
            x={Math.min((x0 + x1) / 2, width - 22)}
            y={stripTop - 7}
            text-anchor="middle"
            class="mark-label font-semibold"
            fill={ink.primary}>{plot < 320 ? d.label.slice(0, 4) : d.label}</text
          >
        {/each}

        <text x={label - 8} y={stripTop + 8} text-anchor="end" class="axis-title"
          >Shrinking, of {data.sectors.length}</text
        >
        <text x={label - 8} y={stripBottom - barHeight(half) + 4} text-anchor="end" class="tick"
          >{half}</text
        >
        <path d="M{label},{stripBottom - barHeight(half)} h{plot}" stroke={ink.axis} />
        {#each breadth as { shrank }, i (i)}
          <rect
            x={label + i * col}
            y={stripBottom - barHeight(shrank)}
            width={col > 4 ? col - 1 : col}
            height={barHeight(shrank)}
            fill={change(-1)}
            opacity={active === undefined || active.col === i ? 1 : 0.5}
          />
        {/each}

        {#each rows as sector, r (sector.code)}
          {@const y = rowY(r)}
          <text
            x={label - 8}
            y={y + ROW - 4}
            text-anchor="end"
            class={["tick fill-ink", (r === 0 || r === active?.row) && "font-semibold"]}
            >{fit(sector.label, label - 12, TEXT.tick, 600)}</text
          >
          <rect
            class="on-white"
            x={label - GAP}
            y={y - GAP}
            width={plot + 2 * GAP}
            height={ROW + GAP}
            fill={ink.surface}
          />
          {#each sector.change as c, i (i)}
            {@const x = label + i * col}
            {#if c !== undefined}
              <rect {x} {y} width={col + 0.3} height={ROW - GAP} fill={change(position(c))} />
            {:else}
              <!-- No change is near white, so a cell with no figure is struck through. -->
              <path class="on-white" d="M{x},{y + (ROW - GAP) / 2} h{col}" stroke={ink.mixed} />
            {/if}
          {/each}
        {/each}

        <!-- Every fifth year at its first quarter, or every tenth on a narrow chart. -->
        {#each data.quarters as q, i (q)}
          {#if q % (col < 5.5 ? 40 : 20) === 0}
            {@const x = label + (i + 0.5) * col}
            <path d="M{x},{bottom} v3" stroke={ink.axis} />
            <text {x} y={bottom + AXIS - 2} text-anchor="middle" class="tick">{q / 4}</text>
          {/if}
        {/each}

        {#if active !== undefined && active.row >= 0}
          <rect
            class="on-white"
            x={label + active.col * col - 0.75}
            y={rowY(active.row) - 0.75}
            width={col + 1.5}
            height={ROW - GAP + 1.5}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
      </svg>
    {/if}

    <div role="status">
      {#if active !== undefined}
        {@const { row, col: i } = active}
        {@const q = data.quarters[i] ?? 0}
        {@const quarter = `${formatQuarter(q)}${data.preliminary.has(q) ? ", preliminary" : ""}`}
        {@const sector = rows[row] ?? data.total}
        {@const c = sector.change[i]}
        {@const right = label + (i + 1) * col + 10}
        <!-- Right of the column, or left of it where the tooltip's 256px would not fit. -->
        {@const left = right + 256 <= width ? right : right - col - 276}
        {#if row < 0}
          <Tip
            title={quarter}
            sub="{breadth[i]?.text} sectors had fewer jobs than a year before"
            facts={c === undefined ? [] : [{ label: "All private jobs", value: formatChange(c) }]}
            {left}
            top={stripBottom + 6}
          />
        {:else}
          <Tip
            title={sector.name}
            sub={quarter}
            facts={[
              { label: "Jobs", value: formatCount(sector.jobs.get(q) ?? 0) },
              { label: "A year before", value: formatCount(sector.jobs.get(q - 4) ?? 0) },
              {
                label: "Change",
                value: c === undefined ? "not drawn" : formatChange(c),
                strong: true,
              },
            ]}
            note={artifact(sector.code, q)}
            {left}
            top={rowY(row) + ROW + 4}
          />
        {/if}
      {/if}
    </div>
  </div>
</div>
