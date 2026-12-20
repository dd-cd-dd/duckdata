<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange, formatCount, formatDollars, formatRatio } from "../format";
  import { MARKED } from "../marked.svelte";
  import Tip from "../Tip.svelte";
  import type { Cell, Row, Spread } from "./load";

  // Selected state: pinned by click or the picker, shown while nothing is hovered.
  let { spread, pinned = $bindable("") }: { spread: Spread; pinned?: string } = $props();

  const ROW = 24;
  const HEAD = 30;
  const GROUP_GAP = 14;
  const AXIS = 22;

  let width = $state(0);
  const narrow = $derived(width < 640);
  const left = $derived(narrow ? 128 : 176);
  const right = 30;

  const groups = $derived([
    { title: "Private sectors, widest spread first", rows: spread.sectors },
    { title: "All private pay, and where its gap comes from", rows: spread.summary },
  ]);
  // Every row's top edge, the groups stacked with a heading over each.
  const laid = $derived.by(() => {
    let y = AXIS;
    return groups.map((g, n) => {
      y += (n === 0 ? 0 : GROUP_GAP) + HEAD;
      const rows = g.rows.map((r) => {
        const top = y;
        y += ROW;
        return { row: r, mid: top + ROW / 2 };
      });
      return { title: g.title, head: rows[0] === undefined ? y : rows[0].mid - ROW / 2 - 8, rows };
    });
  });
  const lines = $derived(laid.flatMap((g) => g.rows));
  const height = $derived((lines.at(-1)?.mid ?? 0) + ROW / 2 + AXIS);

  const all = $derived(lines.flatMap((l) => l.row.cells.map((c) => c.ratio)));
  const domain = $derived.by((): [number, number] => [
    Math.min(...all) / 1.04,
    Math.max(...all) * 1.04,
  ]);
  const x = $derived(
    scaleLog()
      .domain(domain)
      .range([left + 22, Math.max(left + 23, width - right)]),
  );
  const TICKS = [0.4, 0.5, 0.67, 1, 1.5, 2, 3];
  const ticks = $derived(TICKS.filter((t) => t >= domain[0] && t <= domain[1]));
  const tickLabel = (t: number): string => (t === 0.67 ? "⅔×" : t === 0.5 ? "½×" : `${String(t)}×`);

  const groupOf = (n: number): number => (n < spread.sectors.length ? 0 : 1);
  // What the pointer is on: a row and one of its cells.
  let at = $state<{ readonly line: number; readonly cell: Cell }>();
  const shown = $derived(at?.cell.state.fips ?? pinned);
  const marks = $derived(
    shown === ""
      ? []
      : lines.flatMap((l, n) => {
          const cell = l.row.cells.find((c) => c.state.fips === shown);
          return cell === undefined
            ? []
            : [{ n, x: x(cell.ratio), y: l.mid, cell, group: groupOf(n) }];
        }),
  );
  const profile = $derived(
    [0, 1]
      .map((g) =>
        marks
          .filter((m) => m.group === g)
          .map((m, i) => `${i === 0 ? "M" : "L"}${String(m.x)},${String(m.y)}`)
          .join(""),
      )
      .join(""),
  );

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const line = lines.findIndex((l) => Math.abs(py - l.mid) <= ROW / 2);
    const cells = lines[line]?.row.cells ?? [];
    let best: Cell | undefined;
    let gap = 14;
    for (const c of cells) {
      const g = Math.abs(px - x(c.ratio));
      if (g < gap) [best, gap] = [c, g];
    }
    at = best === undefined ? undefined : { line, cell: best };
  }

  function describe(row: Row, cell: Cell): { lead: string; detail: string } {
    if (row.kind === "total")
      return {
        lead: `${formatDollars(cell.pay)} a private job: ${formatRatio(cell.ratio)} the national ${formatDollars(row.national)}`,
        detail: `${formatCount(cell.jobs)} private jobs`,
      };
    if (row.kind === "within")
      return {
        lead: `Pays ${formatChange(cell.ratio - 1, 0)} against the same sectors nationally`,
        detail: "All private pay over what its own sector mix would pay at national rates",
      };
    if (row.kind === "mix")
      return {
        lead: `Its sector mix alone: ${formatChange(cell.ratio - 1, 0)} on the national average`,
        detail: `${formatDollars(cell.pay)} a job if each of its sectors paid the national rate`,
      };
    return {
      lead: `${formatDollars(cell.pay)} a job: ${formatRatio(cell.ratio)} the national ${formatDollars(row.national)}`,
      detail: `${formatCount(cell.jobs)} jobs in ${row.title.toLowerCase()}`,
    };
  }
  const tip = $derived.by(() => {
    if (at === undefined) return undefined;
    const line = lines[at.line];
    if (line === undefined) return undefined;
    return {
      ...describe(line.row, at.cell),
      row: line.row,
      cell: at.cell,
      x: x(at.cell.ratio),
      y: line.mid,
    };
  });
</script>

<div class="font-chart relative" style:height="{height}px" bind:clientWidth={width}>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each ticks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={AXIS - 4}
          y2={height - AXIS + 4}
          stroke={t === 1 ? ink.axis : ink.hairline}
        />
        {#each [AXIS - 8, height - AXIS + 16] as ty, n (ty)}
          <text x={x(t)} y={ty} text-anchor="middle" class="fill-secondary text-[11px] tabular-nums"
            >{tickLabel(t)}{t === 1 && n === 0 ? " national" : ""}</text
          >
        {/each}
      {/each}

      {#each laid as g (g.title)}
        <text x={0} y={g.head} class="fill-ink text-[12px] font-medium">{g.title}</text>
        {#each g.rows as l (l.row.code)}
          {@const first = l.row.cells[0]}
          {@const last = l.row.cells.at(-1)}
          <text
            x={0}
            y={l.mid}
            dy="0.34em"
            class={[
              "text-[12px]",
              lines[at?.line ?? -1] === l ? "fill-ink font-medium" : "fill-tinted",
            ]}>{l.row.label}</text
          >
          <rect
            x={x(l.row.p10)}
            y={l.mid - 7}
            width={Math.max(1, x(l.row.p90) - x(l.row.p10))}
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
          {#if first && last}
            <text
              x={x(first.ratio) - 4}
              y={l.mid}
              dy="0.34em"
              text-anchor="end"
              class="fill-secondary text-[10px]">{first.state.abbr}</text
            >
            <text x={x(last.ratio) + 4} y={l.mid} dy="0.34em" class="fill-secondary text-[10px]"
              >{last.state.abbr}</text
            >
          {/if}
        {/each}
      {/each}

      {#if marks.length > 0}
        <!-- Yellow has too little contrast on the page, so it is edged in black. -->
        {#each [{ stroke: ink.primary, w: 3.5 }, { stroke: MARKED, w: 2 }] as line (line.w)}
          <path
            d={profile}
            fill="none"
            stroke={line.stroke}
            stroke-width={line.w}
            stroke-linejoin="round"
          />
        {/each}
        {#each marks as m (m.n)}
          <circle cx={m.x} cy={m.y} r={4} fill={MARKED} stroke={ink.primary} />
        {/each}
      {/if}

      <rect
        x={0}
        y={0}
        {width}
        {height}
        fill="transparent"
        role="presentation"
        class="cursor-pointer"
        onpointermove={point}
        onpointerleave={() => (at = undefined)}
        onclick={() => {
          if (at !== undefined) pinned = pinned === at.cell.state.fips ? "" : at.cell.state.fips;
        }}
      />
    </svg>

    {#if tip}
      <Tip
        title={tip.cell.state.name}
        swatch={MARKED}
        sub={tip.row.kind === "sector" ? tip.row.label : tip.row.title}
        note={pinned === tip.cell.state.fips
          ? "Click to let go"
          : `Click to keep ${tip.cell.state.abbr} marked`}
        top={tip.y + 12}
        left={Math.min(Math.max(0, tip.x - 144), Math.max(0, width - 288))}
        width="w-72"
      >
        <p class="mt-1 tabular-nums">{tip.lead}</p>
        <p class="text-secondary tabular-nums">{tip.detail}</p>
      </Tip>
    {/if}
  {/if}
</div>
