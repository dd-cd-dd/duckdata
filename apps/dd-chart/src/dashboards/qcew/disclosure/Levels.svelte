<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatCount, formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import {
    GEOGRAPHIES,
    GEOGRAPHY_NAMES,
    LEVELS,
    LEVEL_NAMES,
    type Geography,
    type Latest,
    type Level,
  } from "./load";

  // One panel per area type, one row per aggregation level. In each row the ring is the share of
  // cells published and the dot the share of jobs those published cells hold; the line between
  // them is how much bigger the published cells are than the withheld ones.
  let {
    latest,
    selected,
    onselect,
  }: { latest: Latest; selected: Level; onselect: (level: Level) => void } = $props();

  const CELLS = palette.categorical[2];
  const JOBS = palette.categorical[0];
  const ROW = 30;
  const [head, bottom] = [28, 26];
  let width = $state(0);
  const narrow = $derived(width < 640);
  const labelW = $derived(narrow ? 92 : 128);
  const gap = $derived(narrow ? 12 : 24);
  /** Room at a plot's ends: for its marks, and for the tick labels centred under them. */
  const ends = $derived(narrow ? 6 : 16);
  const panelW = $derived(Math.max(60, (width - labelW - gap * 2) / 3));
  const height = head + ROW * LEVELS.length + bottom;
  const panels = $derived(
    GEOGRAPHIES.map((geography, i) => {
      const x0 = labelW + i * (panelW + gap);
      return {
        geography,
        x0,
        x: scaleLinear()
          .domain([0, 1])
          .range([x0 + ends, x0 + panelW - ends]),
      };
    }),
  );
  const rowY = (i: number) => head + i * ROW + ROW / 2;

  let at = $state<{ geography: Geography; level: Level } | undefined>(undefined);
</script>

<div bind:clientWidth={width} class="font-chart relative">
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block"
      role="img"
      aria-label="Share of cells and of jobs published, by aggregation level, for the nation, states and counties"
    >
      <!-- The selected level's band, across every panel. -->
      <rect
        x={0}
        y={rowY(LEVELS.indexOf(selected)) - ROW / 2}
        {width}
        height={ROW}
        fill={ink.wash}
      />
      {#each LEVELS as level, i (level)}
        <text x={0} y={rowY(i) + 4} class={["tick fill-ink", level === selected && "font-semibold"]}
          >{LEVEL_NAMES[level].name}</text
        >
      {/each}
      {#each panels as p (p.geography)}
        {@const levels = latest.geographies[p.geography]}
        <text x={p.x(0)} y={14} class="axis-title">{GEOGRAPHY_NAMES[p.geography]}</text>
        {#each narrow ? [0, 1] : [0, 0.5, 1] as t (t)}
          <line
            x1={p.x(t)}
            x2={p.x(t)}
            y1={head}
            y2={height - bottom}
            stroke={t === 0 ? ink.axis : ink.hairline}
          />
          <text
            x={p.x(t)}
            y={height - 8}
            text-anchor={!narrow ? "middle" : t === 0 ? "start" : "end"}
            class="tick">{t * 100}%</text
          >
        {/each}
        {#each LEVELS as level, i (level)}
          {@const c = levels[level]}
          {@const [xc, xj] = [p.x(c.published / c.cells), p.x(c.jobs / c.total)]}
          {@const y = rowY(i)}
          <line x1={xc} x2={xj} y1={y} y2={y} stroke={ink.axis} stroke-width={2} />
          <circle cx={xc} cy={y} r={4.5} fill={ink.hollow} stroke={CELLS} stroke-width={2} />
          <circle cx={xj} cy={y} r={4.5} fill={JOBS} />
          <!-- The hit target: the whole row of the panel. -->
          <rect
            role="button"
            tabindex="-1"
            aria-label="{GEOGRAPHY_NAMES[p.geography]}, {LEVEL_NAMES[level].name}"
            x={p.x0}
            y={y - ROW / 2}
            width={panelW}
            height={ROW}
            fill="transparent"
            class="cursor-pointer"
            onpointerenter={() => (at = { geography: p.geography, level })}
            onpointerleave={() => (at = undefined)}
            onclick={() => {
              onselect(level);
            }}
            onkeydown={(e) => {
              if (e.key === "Enter" || e.key === " ") onselect(level);
            }}
          />
        {/each}
      {/each}
      {#if at !== undefined}
        {@const p = panels[GEOGRAPHIES.indexOf(at.geography)]}
        {#if p !== undefined}
          <rect
            x={p.x0}
            y={rowY(LEVELS.indexOf(at.level)) - ROW / 2}
            width={panelW}
            height={ROW}
            fill="none"
            stroke={ink.axis}
            pointer-events="none"
          />
        {/if}
      {/if}
    </svg>
  {/if}

  {#if at !== undefined}
    {@const c = latest.geographies[at.geography][at.level]}
    {@const x0 = labelW + GEOGRAPHIES.indexOf(at.geography) * (panelW + gap)}
    {@const withheld = c.cells - c.published}
    <Tip
      title="{GEOGRAPHY_NAMES[at.geography]} · {LEVEL_NAMES[at.level].name}, {latest.year}"
      sub="One cell: {LEVEL_NAMES[at.level].example}"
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
      note="Click to follow this level through time below."
      left={Math.min(Math.max(0, x0 + panelW / 2 - 144), width - 288)}
      top={rowY(LEVELS.indexOf(at.level)) + ROW / 2 + 4}
      width="w-72"
    />
  {/if}
</div>
