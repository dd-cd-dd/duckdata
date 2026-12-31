<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCount, formatShare } from "../format";
  import { scrub } from "../scrub";
  import Tip from "../Tip.svelte";
  import { CELLS, JOBS, type Cells } from "./load";

  // One level's states, every year: the share of cells published and the share of jobs in them.
  let { rows }: { rows: readonly Cells[] } = $props();

  /** The first year whose files keep withheld cells as rows, so the first with a share of cells. */
  const FLAGGED = 2001;
  /** What changed in the publishing itself, for the tooltip. */
  const CHANGED: Readonly<Record<number, string>> = {
    2022: "From 2022 BLS publishes most state and local government detail.",
    2025: "In 2025 BLS withheld more cells than in 2024.",
  };
  const [left, right, top, bottom] = [42, 44, 14, 24];
  const height = 234;
  let width = $state(0);
  const [first, last] = $derived([rows[0]?.year ?? 0, rows.at(-1)?.year ?? 0]);
  const x = $derived(scaleLinear([first, last], [left, Math.max(left + 1, width - right)]));
  /** The jobs line last, so on top; it is never below the other. */
  const lines = $derived([
    {
      name: "Cells",
      color: CELLS,
      points: rows
        .filter((r) => r.year >= FLAGGED)
        .map((r) => ({ year: r.year, share: r.published / r.cells })),
    },
    {
      name: "Jobs",
      color: JOBS,
      points: rows.map((r) => ({ year: r.year, share: r.jobs / r.total })),
    },
  ]);
  /** From a round tick at or below the lowest share, and 90% at most. */
  const y = $derived(
    scaleLinear(
      [Math.min(0.9, ...lines.flatMap((l) => l.points.map((p) => p.share))), 1],
      [height - bottom, top],
    ).nice(4),
  );

  let at = $state<number>();
  const hovered = $derived(rows.find((r) => r.year === at));
</script>

<div bind:clientWidth={width} class="font-chart relative">
  {#if width > 0}
    <svg
      {width}
      {height}
      aria-label="Year: states' share of {rows[0]?.level.name} cells and jobs published"
      class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      {...scrub(x, [first, last], at, (year) => (at = year))}
    >
      {#each y.ticks(4) as t (t)}
        <text x={left - 6} y={y(t) + 4} text-anchor="end" class="tick">{Math.round(t * 100)}%</text>
      {/each}
      {#each rows.filter((r) => r.year % (width >= 560 ? 5 : 10) === 0) as { year } (year)}
        <line
          x1={x(year)}
          x2={x(year)}
          y1={height - bottom}
          y2={height - bottom + 4}
          stroke={ink.axis}
        />
        <text x={x(year)} y={height - 4} text-anchor="middle" class="tick">{year}</text>
      {/each}
      {#if hovered}
        <line
          x1={x(hovered.year)}
          x2={x(hovered.year)}
          y1={top}
          y2={height - bottom}
          stroke={ink.primary}
          stroke-opacity={0.35}
        />
      {/if}
      {#each lines as { name, color, points } (name)}
        <polyline
          points={points.map((p) => `${String(x(p.year))},${String(y(p.share))}`).join(" ")}
          fill="none"
          stroke={color}
          stroke-width={2.5}
          stroke-linejoin="round"
        />
        {#each points.filter((p) => p.year === at) as p (p.year)}
          <circle cx={x(p.year)} cy={y(p.share)} r={4} fill={color} />
        {/each}
      {/each}
      {#each lines as { name, points }, i (name)}
        {@const [below = 1, above = 1] = lines.map((l) => l.points.at(-1)?.share)}
        <!-- Pushed apart to 14px where the lines end closer than that. -->
        {@const push = Math.max(0, 14 - (y(below) - y(above))) / 2}
        <text
          x={x(last) + 8}
          y={y(points.at(-1)?.share ?? 1) + 4 + (i === 0 ? push : -push)}
          class="mark-label"
          fill={ink.primary}>{name}</text
        >
      {/each}
    </svg>
  {/if}

  {#if hovered}
    {@const { year, level, cells, published, jobs, total } = hovered}
    <Tip
      title="States · {level.name}, {year}"
      facts={[
        { label: "Cells in the files", value: formatCount(cells) },
        ...(year < FLAGGED
          ? []
          : [
              {
                label: "Published",
                value: `${formatCount(published)} (${formatShare(published, cells, 1)})`,
              },
            ]),
        { label: "Jobs in published cells", value: formatShare(jobs, total, 1) },
      ]}
      note={year < FLAGGED
        ? `Before ${String(FLAGGED)} withheld cells are left out of the files.`
        : CHANGED[year]}
      left={x(year) > width / 2 ? x(year) - 268 : x(year) + 12}
      top={32}
    />
  {/if}
</div>
