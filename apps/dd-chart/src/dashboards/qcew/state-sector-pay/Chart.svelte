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
  const GROUP_GAP = 10;
  /** The axis title and its ticks, over the rows. */
  const AXIS = 40;

  let width = $state(0);
  const narrow = $derived(width < 640);
  const left = $derived(narrow ? 128 : 176);
  const right = 12;

  const groups = $derived([
    { title: "Sectors, widest first", rows: spread.sectors },
    { title: "All sectors together", rows: spread.summary },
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
  const height = $derived((lines.at(-1)?.mid ?? 0) + ROW / 2 + 4);

  const all = $derived(lines.flatMap((l) => l.row.cells.map((c) => c.ratio)));
  const domain = $derived.by((): [number, number] => [
    Math.min(...all) / 1.04,
    Math.max(...all) * 1.04,
  ]);
  const x = $derived(
    scaleLog()
      .domain(domain)
      .range([left + 8, Math.max(left + 9, width - right)]),
  );
  const TICKS = [0.5, 1, 1.5, 2, 2.5, 3];
  const ticks = $derived(TICKS.filter((t) => t >= domain[0] && t <= domain[1]));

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
      <text x={0} y={12} class="axis-title">Pay per job against the national average</text>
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
        {#each g.rows as l (l.row.code)}
          <text
            x={0}
            y={l.mid}
            dy="0.34em"
            class={["tick fill-ink", lines[at?.line ?? -1] === l && "font-semibold"]}
            >{l.row.label}</text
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
        {/each}
      {/each}

      {#if marks.length > 0}
        <path d={profile} fill="none" stroke={MARKED} stroke-width="2" stroke-linejoin="round" />
        {#each marks as m (m.n)}
          <circle cx={m.x} cy={m.y} r={4} fill={MARKED} />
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
