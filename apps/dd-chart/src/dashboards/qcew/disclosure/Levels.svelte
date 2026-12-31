<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount, formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import { AREAS, CELLS, JOBS, LEVELS, type Cells } from "./load";

  // One panel per kind of area, one row per aggregation level. The ring is the share of cells
  // published, the dot the share of jobs they hold; the line between them is how much bigger the
  // published cells are than the withheld ones.
  let { latest, selected = $bindable() }: { latest: readonly Cells[]; selected: string } = $props();

  const ROW = 30;
  const [head, bottom] = [28, 26];
  const height = head + ROW * LEVELS.length + bottom;
  let width = $state(0);
  const narrow = $derived(width < 640);
  const labelW = $derived(narrow ? 92 : 128);
  const gap = $derived(narrow ? 12 : 24);
  /** Room at a plot's ends: for its marks, and for the tick labels centred under them. */
  const ends = $derived(narrow ? 6 : 16);
  const panelW = $derived(Math.max(60, (width - labelW - gap * 2) / 3));
  const panels = $derived(
    AREAS.map((area, i) => {
      const x0 = labelW + i * (panelW + gap);
      return {
        area,
        x0,
        x: scaleLinear([x0 + ends, x0 + panelW - ends]),
        cells: latest.filter((c) => c.area === area),
      };
    }),
  );
  /** The top of a level's row. */
  const rowY = (code: string) => head + ROW * LEVELS.findIndex((level) => level.code === code);

  let at = $state.raw<{ readonly c: Cells; readonly x0: number }>();
</script>

<!-- A tap keeps its tooltip until the next press anywhere. -->
<svelte:window onpointerdowncapture={() => (at = undefined)} />

<div bind:clientWidth={width} class="font-chart relative">
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block"
      role="img"
      aria-label="Share of cells and of jobs published, by aggregation level, for the nation, states and counties"
    >
      <rect y={rowY(selected)} {width} height={ROW} fill={ink.wash} />
      {#each LEVELS as { code, name } (code)}
        <text
          y={rowY(code) + ROW / 2 + 4}
          class={["tick fill-ink", code === selected && "font-semibold"]}>{name}</text
        >
      {/each}
      {#each panels as { area, x0, x, cells } (area)}
        <text x={x(0)} y={14} class="axis-title">{area}</text>
        {#each narrow ? [0, 1] : [0, 0.5, 1] as t (t)}
          <line
            x1={x(t)}
            x2={x(t)}
            y1={head}
            y2={height - bottom}
            stroke={t === 0 ? ink.axis : ink.hairline}
          />
          <text
            x={x(t)}
            y={height - 8}
            text-anchor={!narrow ? "middle" : t === 0 ? "start" : "end"}
            class="tick">{t * 100}%</text
          >
        {/each}
        {#each cells as c (c.level.code)}
          {@const [xc, xj] = [x(c.published / c.cells), x(c.jobs / c.total)]}
          {@const y = rowY(c.level.code)}
          <g transform="translate(0,{y + ROW / 2})">
            <line x1={xc} x2={xj} stroke={ink.axis} stroke-width={2} />
            <circle cx={xc} r={4.5} fill={ink.hollow} stroke={CELLS} stroke-width={2} />
            <circle cx={xj} r={4.5} fill={JOBS} />
          </g>
          <!-- The hit target: the panel's whole row. The select below does the same by keyboard. -->
          <rect
            role="presentation"
            x={x0}
            {y}
            width={panelW}
            height={ROW}
            fill="transparent"
            stroke={at?.c === c ? ink.axis : "none"}
            class="cursor-pointer"
            onpointerenter={() => (at = { c, x0 })}
            onpointerleave={() => (at = undefined)}
            onclick={() => {
              selected = c.level.code;
              at = { c, x0 };
            }}
          />
        {/each}
      {/each}
    </svg>
  {/if}

  {#if at !== undefined}
    {@const { c, x0 } = at}
    {@const withheld = c.cells - c.published}
    <Tip
      title="{c.area} · {c.level.name}, {c.year}"
      sub="One cell: {c.level.example}"
      facts={[
        { label: "Cells", value: formatCount(c.cells) },
        {
          label: "Published",
          value: `${formatCount(c.published)} (${formatShare(c.published, c.cells, 1)})`,
        },
        {
          label: "Their jobs",
          value: `${formatCompact(c.jobs)} (${formatShare(c.jobs, c.total, 1)})`,
        },
        ...(withheld > 0
          ? [
              { label: "Jobs per published cell", value: formatCompact(c.jobs / c.published) },
              {
                label: "Jobs per withheld cell",
                value: formatCompact((c.total - c.jobs) / withheld),
              },
            ]
          : []),
      ]}
      note="Click to see this level in the states, every year."
      left={x0 + panelW / 2 - 144}
      top={rowY(c.level.code) + ROW + 4}
      width={288}
    />
  {/if}
</div>
