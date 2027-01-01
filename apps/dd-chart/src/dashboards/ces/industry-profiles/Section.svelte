<script lang="ts">
  import { Chart } from "layerchart";
  import { SECTOR_GROUPS } from "../data";
  import { formatDollars } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Ladder from "./Ladder.svelte";
  import {
    BASE_YEAR,
    MEASURES,
    MEASURE_KEYS,
    correlate,
    loadProfiles,
    scaleOf,
    written,
    type Pair,
    type Profiles,
  } from "./model";
  import Plot from "./Plot.svelte";

  const load = loadProfiles();
  let selected = $state<Pair["key"]>("hours|pay");
  // The sector singled out: the one under the pointer, else the one clicked.
  let pointed = $state("");
  let pinned = $state("");
  const group = $derived(pointed || pinned);
</script>

<Frame
  title="Do pay, hours and growth go together across industries?"
  deck="Each bubble is a private industry, sized by its jobs. Growth is since {BASE_YEAR}."
  {load}
  what="pay, hours and jobs by industry"
  height="600px"
>
  {#snippet children({ year, industries }: Profiles)}
    {@const pairs = correlate(industries)}
    {@const pair = pairs.find((p) => p.key === selected)}
    {#if pair}
      {@const xScale = scaleOf(
        pair.x,
        pair.points.map((p) => p.x),
      )}
      {@const yScale = scaleOf(
        pair.y,
        pair.points.map((p) => p.y),
      )}
      <div class="grid gap-x-6 gap-y-4 lg:grid-cols-[1fr_21rem]">
        <div class="min-w-0 space-y-2">
          <div
            class="font-chart flex flex-wrap gap-x-3 gap-y-1 text-xs"
            role="group"
            aria-label="Single out a sector"
          >
            <span class="text-secondary">{year}, by sector</span>
            {#each SECTOR_GROUPS as g (g.name)}
              <button
                type="button"
                class={[
                  "inline-flex cursor-pointer items-center gap-1.5 aria-pressed:font-semibold",
                  group !== "" && group !== g.name && "opacity-40",
                ]}
                aria-pressed={pinned === g.name}
                onclick={() => (pinned = pinned === g.name ? "" : g.name)}
                onpointerenter={() => (pointed = g.name)}
                onpointerleave={() => (pointed = "")}
              >
                <span class="size-2.5 rounded-full" style:background-color={g.colour}
                ></span>{g.name}
              </button>
            {/each}
          </div>
          <div class="relative h-[440px] sm:h-[500px]">
            <Chart
              data={pair.points}
              x="x"
              y="y"
              {xScale}
              {yScale}
              xDomain={xScale.domain()}
              yDomain={yScale.domain()}
              padding={{ left: 44, right: 16, top: 28, bottom: 46 }}
              tooltipContext={{ mode: "quadtree", radius: 40 }}
            >
              <Plot {pair} {xScale} {yScale} {group} />
            </Chart>
          </div>
        </div>
        <Ladder {pairs} bind:selected />
      </div>
    {/if}
  {/snippet}
  {#snippet table({ year, industries }: Profiles)}
    <TableView
      summary="{industries.length} industries, {year}"
      columns={["Industry", "Sector", ...MEASURE_KEYS.map((m) => MEASURES[m].label), "Weekly pay"]}
      text={2}
      rows={industries.map((i) => ({
        key: i.code,
        cells: [
          i.name,
          i.sector,
          ...MEASURE_KEYS.map((m) => written(i.values[m], MEASURES[m].format, "–")),
          written(i.weekly, formatDollars, "–"),
        ],
      }))}
    />
  {/snippet}
</Frame>
