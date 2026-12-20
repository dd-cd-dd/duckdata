<script lang="ts">
  import { Chart } from "layerchart";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { SECTOR_GROUPS } from "../data";
  import { formatDollars, formatJobs, formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Ladder from "./Ladder.svelte";
  import {
    BASE_YEAR,
    MEASURES,
    correlate,
    formatR,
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
  const padding = { left: 64, right: 16, top: 12, bottom: 44 };

  /** The headline: weekly pay spreads further than hourly pay, because hours and pay rise together. */
  function takeaway(p: Profiles): string {
    const by = (f: (i: Profiles["industries"][number]) => number) =>
      p.industries.toSorted((a, b) => f(a) - f(b));
    const [weekLow, weekHigh] = [by((i) => i.weekly)[0], by((i) => i.weekly).at(-1)];
    const [payLow, payHigh] = [by((i) => i.pay)[0], by((i) => i.pay).at(-1)];
    if (!weekLow || !weekHigh || !payLow || !payHigh) return "";
    const fold = (a: number, b: number) => `${(b / a).toFixed(1)}-fold`;
    const hp = correlate(p.industries).find((q) => q.x === "hours" && q.y === "pay");
    return `Weekly pay runs ${fold(weekLow.weekly, weekHigh.weekly)}, from ${formatDollars(weekLow.weekly, false)} in ${lower(weekLow.name)} to ${formatDollars(weekHigh.weekly, false)} in ${lower(weekHigh.name)}, while hourly pay runs only ${fold(payLow.pay, payHigh.pay)}${hp && hp.r > 0.3 ? `: the industries that pay more an hour also work longer weeks (r = ${formatR(hp.r)})` : ""}.`;
  }

  /** The chosen pair: the plot draws it and the note below explains it. */
  const chosen = (pairs: readonly Pair[]) => pairs.find((p) => pairKey(p) === selected) ?? pairs[0];
  const place = (pair: Pair, f: Figures): Place[] => {
    const [x, y] = [MEASURES[pair.x].value(f), MEASURES[pair.y].value(f)];
    return x === null || y === null ? [] : [{ x, y }];
  };
  /** All private industries together, where the pair has a figure for them. */
  const total = (pair: Pair, p: Profiles): Place | undefined =>
    pair.x === "jobs" || pair.y === "jobs" ? undefined : place(pair, p.total)[0];

  const lower = (name: string) => (name.split(",")[0] ?? name).toLowerCase();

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
  title="Pay, hours and who works there: industries compared"
  deck="Each bubble is a private industry, sized by its jobs and coloured by sector. Choose a pair of measures from the list to redraw it."
  {load}
  what="pay, hours and jobs by industry"
  height="600px"
  {takeaway}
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
                <span
                  class="size-2.5 rounded-full border-[0.75px] border-ink"
                  style:background-color={g.colour}
                ></span>{g.name}
              </span>
            {/each}
          </div>
          <p class="text-sm">
            <span class="font-semibold">r = {formatR(pair.r)}</span> between {sy.name} and {sx.name} across
            {pair.n} industries, weighted by jobs ({formatR(pair.rEach)} counting each industry once).
          </p>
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
                total={total(pair, profiles)}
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
  {#snippet notes(profiles: Profiles)}
    {@const pair = chosen(correlate(profiles.industries))}
    {@const paid = profiles.industries.reduce((s, i) => s + i.jobs, 0)}
    {#if pair}
      <p class="text-sm text-secondary">
        {pair.x === "hours" && pair.y === "pay"
          ? "The dashed curves are weekly pay, hours times hourly pay: bubbles up and to the right earn several times as much a week as those down and to the left."
          : "Hover a bubble for all of an industry's figures."}
        {total(pair, profiles) ? "The cross is all private industries together." : ""}
      </p>
    {/if}
    <p class="text-xs text-secondary">
      {profiles.year} annual averages for the {profiles.industries.length} industries that, with the ones
      that publish no pay, add up to private employment; they hold {formatPercent(
        paid / (paid + profiles.unpaidJobs),
        0,
      )} of its jobs ({formatJobs(profiles.unpaidJobs)} jobs, mostly private education, have no hours
      or earnings, and government has none at all). Growth is {BASE_YEAR} to {profiles.year}; real
      pay is deflated by the CPI-U{profiles.omitOctober
        ? `, and its ${String(profiles.year)} averages leave out October, which was never collected`
        : ""}. Correlations weight each industry by its jobs, on logs for pay and jobs as plotted.
      Colours follow BLS's ten private supersectors, with mining and logging joined to construction,
      information to financial activities, and leisure and hospitality to other services.
    </p>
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
