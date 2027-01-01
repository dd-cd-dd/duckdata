<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCount, formatDollars, formatRatio } from "../format";
  import { MARKED } from "../marked.svelte";
  import Tip from "../Tip.svelte";
  import type { Cell, Row, Spread } from "./load";

  // Selected state: pinned by click or the picker, shown while nothing is hovered.
  let { spread, pinned = $bindable("") }: { spread: Spread; pinned?: string } = $props();

  const ROW = 24;
  const HEAD = 30;
  /** The axis title and its ticks, over the rows. */
  const AXIS = 40;
  const TIP = 288;

  let width = $state(0);
  const left = $derived(width < 640 ? 128 : 176);

  // The two groups stacked, a heading over each.
  const laid = $derived(
    [
      { title: "Sectors, widest first", rows: spread.sectors, top: AXIS + HEAD },
      {
        title: "All sectors together",
        rows: spread.summary,
        top: AXIS + HEAD + spread.sectors.length * ROW + 10 + HEAD,
      },
    ].map(({ title, rows, top }) => ({
      title,
      head: top - 8,
      rows: rows.map((row, i) => ({ row, mid: top + (i + 0.5) * ROW })),
    })),
  );
  const lines = $derived(laid.flatMap((g) => g.rows));
  const height = $derived((lines.at(-1)?.mid ?? 0) + ROW / 2 + 4);

  const all = $derived(lines.flatMap((l) => l.row.cells.map((c) => c.ratio)));
  const domain = $derived([Math.min(...all) / 1.04, Math.max(...all) * 1.04] as const);
  const x = $derived(
    scaleLog()
      .domain(domain)
      .range([left + 8, Math.max(left + 9, width - 12)]),
  );
  const ticks = $derived(
    [0.25, 0.5, 1, 1.5, 2, 2.5, 3].filter((t) => t >= domain[0] && t <= domain[1]),
  );

  // What the pointer is on: a row and one of its cells.
  let at = $state.raw<{ readonly line: { readonly row: Row; readonly mid: number }; cell: Cell }>();
  const shown = $derived(at?.cell.state.fips ?? pinned);
  // The shown state's points, by group: its line does not cross from one to the other.
  const marks = $derived(
    laid.map((g) =>
      g.rows.flatMap(({ row, mid }) =>
        row.cells.filter((c) => c.state.fips === shown).map((c) => ({ x: x(c.ratio), y: mid })),
      ),
    ),
  );

  function point(e: MouseEvent & { readonly currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const line = lines.find((l) => Math.abs(e.clientY - box.top - l.mid) <= ROW / 2);
    const gap = (c: Cell) => Math.abs(e.clientX - box.left - x(c.ratio));
    const cell = line?.row.cells.toSorted((a, b) => gap(a) - gap(b))[0];
    at = line && cell && gap(cell) < 14 ? { line, cell } : undefined;
  }

  const describe = (kind: Row["kind"], { pay, base, ratio, jobs }: Cell) =>
    ({
      pay: [
        `${formatDollars(pay)} a job: ${formatRatio(ratio)} the national ${formatDollars(base)}`,
        `${formatCount(jobs)} private jobs`,
      ],
      within: [
        `${formatRatio(ratio)} the national pay for its sectors`,
        `${formatDollars(pay)} a job, not the ${formatDollars(base)} its sectors would pay at national rates`,
      ],
      mix: [
        `Sector mix alone: ${formatRatio(ratio)} the national average`,
        `${formatDollars(pay)} a job if each of its sectors paid the national rate`,
      ],
    })[kind];
</script>

<!-- A tap keeps its tooltip until the next press anywhere. -->
<svelte:window onpointerdowncapture={() => (at = undefined)} />

<div class="font-chart relative" style:height="{height}px" bind:clientWidth={width}>
  {#if width > 0}
    <!-- A tap has no move before it, so the click finds its own tick. -->
    <svg
      {width}
      {height}
      class={["block select-none", at && "cursor-pointer"]}
      aria-hidden="true"
      onpointermove={point}
      onpointerleave={() => (at = undefined)}
      onclick={(e) => {
        point(e);
        if (at) pinned = pinned === at.cell.state.fips ? "" : at.cell.state.fips;
      }}
    >
      <text x={0} y={12} class="axis-title">
        Pay per job ÷ the row's national average (log scale)
      </text>
      {#each ticks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={AXIS - 4}
          y2={height}
          stroke={t === 1 ? ink.axis : ink.hairline}
        />
        <text x={x(t)} y={AXIS - 9} text-anchor="middle" class="tick">{t}×</text>
      {/each}

      {#each laid as g (g.title)}
        <text x={0} y={g.head} class="axis-title">{g.title}</text>
        {#each g.rows as l (l.row.label)}
          <text
            x={0}
            y={l.mid}
            dy="0.34em"
            class={["tick fill-ink", at?.line === l && "font-semibold"]}>{l.row.label}</text
          >
          <rect
            x={x(l.row.p10)}
            y={l.mid - 7}
            width={x(l.row.p90) - x(l.row.p10)}
            height={14}
            rx={3}
            fill={ink.hairline}
          />
          {#each l.row.cells as c (c.state.fips)}
            <line
              x1={x(c.ratio)}
              x2={x(c.ratio)}
              y1={l.mid - 6}
              y2={l.mid + 6}
              stroke={ink.mixed}
              stroke-width="1.25"
              opacity={shown === "" ? 1 : 0.6}
            />
          {/each}
        {/each}
      {/each}

      <!-- No target: a press takes these away, and a click whose target has gone never comes. -->
      <g pointer-events="none">
        {#each marks as group, i (i)}
          <polyline
            points={group.map((m) => `${String(m.x)},${String(m.y)}`).join(" ")}
            fill="none"
            stroke={MARKED}
            stroke-width="2"
            stroke-linejoin="round"
          />
          {#each group as m (m.y)}
            <circle cx={m.x} cy={m.y} r={4} fill={MARKED} />
          {/each}
        {/each}
      </g>
    </svg>

    {#if at}
      {@const { line, cell } = at}
      {@const [lead, detail] = describe(line.row.kind, cell)}
      <!-- Over a row low in the chart and under a high one, beside the state's line there. -->
      {@const low = line.mid > height / 2}
      {@const near = marks.flat().flatMap((m) => {
        const away = low ? line.mid - m.y : m.y - line.mid;
        return away >= 0 && away < 130 ? [m.x] : [];
      })}
      {@const beyond = Math.max(...near) + 14}
      <Tip
        title={cell.state.name}
        swatch={MARKED}
        sub={line.row.title}
        note={pinned === cell.state.fips
          ? "Click to let go"
          : `Click to keep ${cell.state.abbr} marked`}
        top={low ? undefined : line.mid + 12}
        bottom={low ? height - line.mid + 12 : undefined}
        left={beyond + TIP <= width ? beyond : Math.min(...near) - TIP - 14}
        width={TIP}
      >
        <p class="mt-1 tabular-nums">{lead}</p>
        <p class="text-secondary tabular-nums">{detail}</p>
      </Tip>
    {/if}
  {/if}
</div>
