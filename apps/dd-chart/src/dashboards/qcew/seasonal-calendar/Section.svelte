<script lang="ts">
  import { MONTHS, formatChange, formatCompact, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import {
    EDGES,
    QUARTERS,
    SEASONAL,
    fill,
    loadCalendar,
    type Calendar,
    type Industry,
    type Sector,
  } from "./load";

  const load = loadCalendar();
  /** The width of a swatch in the key. */
  const SWATCH = 42;
  const formatOff = (off = 0) => formatChange(off, 0);
</script>

{#snippet jobsTip(i: Industry, col: number)}
  {@const [low, high] = [Math.min(...i.months), Math.max(...i.months)]}
  <p class="text-secondary">NAICS {i.code} · {i.sector}</p>
  <p class="mt-1.5">
    <span class="font-semibold tabular-nums">{formatOff(i.months[col])}</span>
    against trend in {MONTHS[col]}
  </p>
  <p class="text-secondary">
    From {formatOff(low)} in {MONTHS[i.months.indexOf(low)]} to {formatOff(high)} in {MONTHS[
      i.months.indexOf(high)
    ]}; {formatCompact(i.jobs)} jobs on average
  </p>
{/snippet}

{#snippet payTip(s: Sector, col: number)}
  <p class="mt-1.5">
    Pay per job <span class="font-semibold tabular-nums">{formatOff(s.quarters[col])}</span>
    against trend in {QUARTERS[col]}
  </p>
  {#if s.widest.length > 0}
    <p class="mt-1.5 text-secondary">Its industries with the biggest pay swings:</p>
    {#each s.widest as i (i.code)}
      <p class="mt-0.5 flex items-baseline justify-between gap-3 leading-snug">
        <span>{i.name}</span>
        <span class="tabular-nums">{formatOff(i.quarters[col])}</span>
      </p>
    {/each}
  {/if}
{/snippet}

<Section
  title="Most industries barely have a season; a few live by one"
  deck={(c?: Calendar) =>
    `Private jobs by month and pay per job by quarter, against their own trend, ${c?.years ?? "in recent years"}. Listed: ${c ? `the ${String(c.listed)} of ${String(c.total)} ` : ""}industries with a month ${formatPercent(SEASONAL)} or more off trend.`}
  {load}
  what="quarterly jobs and pay by industry"
  height="1195px"
>
  {#snippet children(calendar: Calendar)}
    <!-- The key: one swatch a class, its edges marked between them. -->
    <div class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1" aria-hidden="true">
      <span class="axis-title">Above or below trend</span>
      <svg width={7 * SWATCH} height="26">
        {#each [...EDGES.map((e) => -e).toReversed(), 0, ...EDGES] as off, i (off)}
          <rect x={i * SWATCH} width={SWATCH} height="12" fill={fill(off)} />
          {#if off !== 0}
            <text x={(i + (off < 0 ? 1 : 0)) * SWATCH} y="25" text-anchor="middle" class="tick"
              >{formatOff(off)}</text
            >
          {/if}
        {/each}
      </svg>
    </div>
    <div class="grid gap-8 lg:grid-cols-[2fr_1fr]">
      <div class="min-w-0">
        <h3 class="axis-title mb-1">Jobs by month</h3>
        <Heatmap
          groups={calendar.jobs}
          columns={MONTHS}
          values={(i: Industry) => i.months}
          label="Jobs by month against trend for the private industries with a season"
          tip={jobsTip}
        />
      </div>
      <div class="min-w-0">
        <h3 class="axis-title mb-1">Pay per job by quarter, by sector</h3>
        <Heatmap
          groups={calendar.pay}
          columns={QUARTERS}
          values={(s: Sector) => s.quarters}
          label="Pay per job by quarter against trend for all private industries and each private sector"
          tip={payTip}
        />
      </div>
    </div>
  {/snippet}
  {#snippet table(calendar: Calendar)}
    <TableView
      summary="{calendar.listed} seasonal industries, jobs by month against trend"
      columns={["Industry", "Season", ...MONTHS.map((m) => m.slice(0, 3))]}
      text={2}
      rows={calendar.jobs.flatMap((g) =>
        g.rows.map((i) => ({
          key: i.code,
          cells: [`${i.code} ${i.name}`, i.season, ...i.months.map((off) => formatOff(off))],
        })),
      )}
    />
    <TableView
      summary="pay per job by quarter against trend, by sector"
      columns={["Sector", ...QUARTERS]}
      rows={calendar.pay.flatMap((g) =>
        g.rows.map((s) => ({
          key: s.code,
          cells: [s.name, ...s.quarters.map((off) => formatOff(off))],
        })),
      )}
    />
  {/snippet}
</Section>
