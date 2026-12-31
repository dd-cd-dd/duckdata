<script lang="ts">
  import { tick } from "svelte";
  import { change, ink } from "../../../palette";
  import { GROWTH, diverging, formatJobs, formatJobsChange, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import { formatGrowth, ordered, type Growth, type Order } from "./model";

  let { growth, order }: { growth: Growth; order: Order } = $props();

  const ROW = 13;
  const HEAD = 18;
  const STRIP = 48;
  const AXIS = 18;

  let width = $state(0);
  const narrow = $derived(width < 760);
  const label = $derived(narrow ? 132 : 240);
  const plot = $derived(Math.max(0, width - label - (narrow ? 70 : 80)));
  const col = $derived(plot / growth.years.length);

  /** The rows in order, the first of each supersector under its heading when grouped. */
  const rows = $derived.by(() => {
    let y = STRIP + AXIS + 4 - ROW;
    let group = "";
    return ordered(growth, order).map((industry) => {
      const heads = order === "supersector" && industry.supersector !== group;
      y += ROW + (heads ? HEAD + (group === "" ? 0 : 6) : 0);
      group = industry.supersector;
      return { industry, heads, y };
    });
  });
  const bottom = $derived((rows.at(-1)?.y ?? 0) + ROW);
  const height = $derived(bottom + AXIS + 2);

  /** The hovered or keyboard-chosen cell, by index; row -1 is the strip of bars on top. */
  let active = $state<{ readonly row: number; readonly col: number }>();
  const row = $derived(rows[active?.row ?? -1]);
  let outline = $state<SVGRectElement>();

  function point(e: MouseEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const y = e.clientY - box.top;
    const at = Math.floor((e.clientX - box.left - label) / col);
    const over = rows.findIndex((r) => y >= r.y && y < r.y + ROW);
    const inside = at >= 0 && at < growth.years.length && (over >= 0 || y < STRIP);
    active = inside ? { row: over, col: at } : undefined;
  }

  async function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    if (e.key === "Escape") active = undefined;
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const last = growth.years.length - 1;
    active =
      active === undefined
        ? { row: 0, col: last }
        : {
            row: Math.max(-1, Math.min(rows.length - 1, active.row + step[0])),
            col: Math.max(0, Math.min(last, active.col + step[1])),
          };
    await tick();
    outline?.scrollIntoView({ block: "nearest" });
  }
</script>

<div class="font-chart space-y-2">
  <Key scale={GROWTH} />

  <div class="relative" bind:clientWidth={width}>
    {#if width > 0}
      <!-- A tap sends a click but no pointermove. -->
      <svg
        {width}
        {height}
        role="grid"
        aria-roledescription="heatmap"
        aria-label="Change in jobs from the year before, for each industry and year. Arrow keys move between cells."
        tabindex="0"
        class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
        onpointermove={point}
        onclick={point}
        onpointerleave={() => (active = undefined)}
        {onkeydown}
        onblur={() => (active = undefined)}
      >
        <text x={label - 8} y={12} text-anchor="end" class="axis-title"
          >{narrow ? "Share shrinking" : "Share of industries shrinking"}</text
        >
        <text x={label - 8} y={STRIP / 2 + 4} text-anchor="end" class="tick">50%</text>
        <line x1={label} x2={label + plot} y1={STRIP / 2} y2={STRIP / 2} stroke={ink.axis} />
        {#each growth.breadth as { shrank, of }, i (i)}
          <rect
            x={label + i * col + 1}
            y={STRIP * (1 - shrank / of)}
            width={Math.max(1, col - 2)}
            height={(STRIP * shrank) / of}
            fill={change(-1)}
            opacity={active === undefined || active.col === i ? 1 : 0.55}
          />
        {/each}

        {#each growth.years as year, i (year)}
          {#if year % (col < 16 ? 10 : 5) === 0}
            {#each [STRIP + AXIS - 4, bottom + AXIS - 2] as y (y)}
              <text x={label + (i + 0.5) * col} {y} text-anchor="middle" class="tick">{year}</text>
            {/each}
          {/if}
        {/each}
        <text x={width} y={STRIP + AXIS - 4} text-anchor="end" class="axis-title"
          >Since {growth.first}</text
        >

        {#each rows as { industry, heads, y }, r (industry.code)}
          {@const weight = active?.row === r ? "font-semibold" : "font-normal"}
          {#if heads}
            <text x={0} y={y - 5} class="tick fill-ink font-semibold">{industry.supersector}</text>
          {/if}
          <foreignObject x={0} y={y - 2} width={label - 6} height={16}>
            <p
              class={["tick truncate text-right leading-4 text-ink", weight]}
              title={industry.name}
            >
              {industry.name}
            </p>
          </foreignObject>
          <rect
            class="on-white"
            x={label - 1}
            y={y - 1}
            width={plot + 1}
            height={ROW + 1}
            fill={ink.surface}
          />
          {#each industry.changes as c, i (i)}
            {#if c !== undefined}
              <rect
                x={label + i * col}
                {y}
                width={Math.max(1, col - 1)}
                height={ROW - 1}
                fill={diverging(c, GROWTH)}
              />
            {/if}
          {/each}
          {#if industry.longRun !== undefined}
            <text x={width} y={y + ROW - 3} text-anchor="end" class={["tick fill-ink", weight]}
              >{formatGrowth(industry.longRun)}</text
            >
          {/if}
        {/each}
        {#if active !== undefined && row !== undefined}
          <!-- The scroll margin leaves room for the tooltip. -->
          <rect
            bind:this={outline}
            class="on-white pointer-events-none scroll-my-40"
            x={label + active.col * col - 0.5}
            y={row.y - 0.5}
            width={col}
            height={ROW}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
      </svg>
    {/if}

    <div role="status">
      {#if active !== undefined}
        {@const year = growth.first + 1 + active.col}
        {@const at = { x: label + (active.col + 0.5) * col, within: width }}
        {@const strip = growth.breadth[active.col]}
        {#if row !== undefined}
          {@const { name, supersector, jobs, changes, longRun, shrinking } = row.industry}
          {@const c = changes[active.col]}
          {@const now = jobs.get(year)}
          {@const before = jobs.get(year - 1)}
          <Tip
            title={name}
            sub={supersector}
            facts={[
              {
                label: `Jobs in ${String(year)}`,
                value: now === undefined ? "not published" : formatJobs(now),
              },
              ...(c === undefined || now === undefined || before === undefined
                ? []
                : [
                    {
                      label: `vs ${String(year - 1)}`,
                      value: `${formatGrowth(c)} (${formatJobsChange(now - before)})`,
                      strong: true,
                    },
                  ]),
              ...(longRun === undefined
                ? []
                : [
                    {
                      label: `${String(growth.first)}–${String(growth.last)}`,
                      value: formatGrowth(longRun),
                    },
                  ]),
              { label: "Years shrinking", value: shrinking },
            ]}
            width={288}
            at={row.y > height / 2
              ? { ...at, bottom: height - row.y + 6 }
              : { ...at, top: row.y + ROW + 6 }}
          />
        {:else if strip !== undefined}
          <Tip
            title={String(year)}
            note="{strip.shrank} of {strip.of} industries shrank ({formatPercent(
              strip.shrank / strip.of,
              0,
            )})"
            width={200}
            at={{ ...at, top: 0 }}
          />
        {/if}
      {/if}
    </div>
  </div>
</div>
