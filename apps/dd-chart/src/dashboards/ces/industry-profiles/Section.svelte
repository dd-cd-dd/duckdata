<script lang="ts">
  import { Chart } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { SECTOR_GROUPS } from "../data";
  import { formatDollars, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Ladder from "./Ladder.svelte";
  import {
    BASE_YEAR,
    MEASURES,
    correlate,
    labelsOf,
    loadProfiles,
    pairKey,
    type Figures,
    type Measure,
    type Pair,
    type Place,
    type Point,
    type Profiles,
  } from "./model";
  import Plot from "./Plot.svelte";

  const load = loadProfiles();
  let selected = $state(pairKey({ x: "hours", y: "pay" }));
  let group = $state("");
  const padding = { left: 44, right: 16, top: 28, bottom: 46 };

  /** The chosen pair: the one the plot draws. */
  const chosen = (pairs: readonly Pair[]) => pairs.find((p) => pairKey(p) === selected) ?? pairs[0];
  const place = (pair: Pair, f: Figures): Place[] => {
    const [x, y] = [MEASURES[pair.x].value(f), MEASURES[pair.y].value(f)];
    return x === null || y === null ? [] : [{ x, y }];
  };

  /** The values' extent and 6% more each side (of the decades, on a log axis), room for a bubble at the edge. */
  function domain(m: Measure, values: readonly number[]): [number, number] {
    const log = MEASURES[m].log;
    const t = (v: number) => (log ? Math.log(v) : v);
    const back = (v: number) => (log ? Math.exp(v) : v);
    const [lo, hi] = [t(Math.min(...values)), t(Math.max(...values))];
    const pad = (hi - lo) * 0.06 || 1;
    return [back(lo - pad), back(hi + pad)];
  }
</script>

<Frame
  title="Do pay, hours and growth go together across industries?"
  deck="Each bubble is a private industry, sized by its jobs, in 2025. Growth is since 2019."
  {load}
  what="pay, hours and jobs by industry"
  height="600px"
>
  {#snippet children(profiles: Profiles)}
    {@const pairs = correlate(profiles.industries)}
    {@const pair = chosen(pairs)}
    {#if pair}
      {@const sx = MEASURES[pair.x]}
      {@const sy = MEASURES[pair.y]}
      {@const points = profiles.industries
        .flatMap((industry) => place(pair, industry).map((at): Point => ({ industry, ...at })))
        .toSorted((a, b) => b.industry.jobs - a.industry.jobs)}
      {@const xDomain = domain(
        pair.x,
        points.map((p) => p.x),
      )}
      {@const yDomain = domain(
        pair.y,
        points.map((p) => p.y),
      )}
      <div class="grid gap-x-6 gap-y-4 lg:grid-cols-[1fr_21rem]">
        <div class="min-w-0 space-y-2">
          <div
            class="font-chart flex flex-wrap gap-x-3 gap-y-1 text-xs"
            role="list"
            aria-label="Sectors"
          >
            {#each SECTOR_GROUPS as g (g.name)}
              <span
                role="listitem"
                class={[
                  "inline-flex cursor-default items-center gap-1.5",
                  group !== "" && group !== g.name && "opacity-40",
                ]}
                onpointerenter={() => (group = g.name)}
                onpointerleave={() => (group = "")}
              >
                <span class="size-2.5 rounded-full" style:background-color={g.colour}
                ></span>{g.name}
              </span>
            {/each}
          </div>
          <div class="relative h-[440px] sm:h-[500px]">
            <Chart
              data={points}
              x="x"
              y="y"
              xScale={sx.log ? scaleLog() : scaleLinear()}
              yScale={sy.log ? scaleLog() : scaleLinear()}
              {xDomain}
              {yDomain}
              {padding}
              tooltipContext={{ mode: "quadtree", radius: 40 }}
            >
              <Plot
                {points}
                x={pair.x}
                y={pair.y}
                {xDomain}
                {yDomain}
                names={labelsOf(profiles.industries)}
                {group}
                maxJobs={points[0]?.industry.jobs ?? 1}
              />
            </Chart>
          </div>
        </div>
        <Ladder {pairs} bind:selected />
      </div>
    {/if}
  {/snippet}
  {#snippet table(profiles: Profiles)}
    <TableView
      summary="{profiles.industries.length} industries"
      columns={[
        "Industry",
        "Sector in the key",
        "BLS supersector",
        "Jobs",
        "Hourly pay",
        "Weekly hours",
        "Weekly pay",
        "Women",
        "Production",
        `Jobs since ${String(BASE_YEAR)}`,
        `Real pay since ${String(BASE_YEAR)}`,
      ]}
      text={3}
      rows={profiles.industries
        .toSorted((a, b) => b.jobs - a.jobs)
        .map((i) => ({
          key: i.code,
          cells: [
            i.name,
            i.group.name,
            i.sector,
            formatJobs(i.jobs),
            formatDollars(i.pay),
            i.hours.toFixed(1),
            formatDollars(i.weekly, false),
            i.women === null ? "–" : MEASURES.women.format(i.women),
            i.production === null ? "–" : MEASURES.production.format(i.production),
            MEASURES.jobGrowth.format(i.jobs / i.jobsBase - 1),
            MEASURES.realPayGrowth.format(i.realPay / i.realPayBase - 1),
          ],
        }))}
    />
  {/snippet}
</Frame>
