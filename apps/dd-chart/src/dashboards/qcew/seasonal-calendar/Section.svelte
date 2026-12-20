<script lang="ts">
  import { MONTHS, formatCompact, formatCount } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import {
    EDGES,
    QUARTERS,
    SEASONAL,
    fill,
    formatOff,
    loadCalendar,
    type Calendar,
    type Industry,
    type Sector,
  } from "./load";

  const load = loadCalendar();
  /** The width of a swatch in the key. */
  const SWATCH = 42;
</script>

{#snippet jobsTip(i: Industry, col: number, c: Calendar)}
  {@const sector = c.pay.flatMap((g) => g.rows).find((s) => s.code === i.sector)}
  <p class="text-secondary">NAICS {i.code}{sector ? ` · ${sector.name}` : ""}</p>
  <p class="mt-1.5">
    <span class="font-semibold tabular-nums">{formatOff(i.months[col] ?? 100)}</span>
    against trend in {MONTHS[col]}
  </p>
  <p class="text-secondary">
    From {formatOff(i.months[i.low] ?? 100)} in {MONTHS[i.low]} to {formatOff(
      i.months[i.high] ?? 100,
    )} in {MONTHS[i.high]}; {formatCompact(i.jobs)} jobs on average
  </p>
{/snippet}

{#snippet payTip(s: Sector, col: number)}
  <p class="mt-1.5">
    Pay per job <span class="font-semibold tabular-nums">{formatOff(s.quarters[col] ?? 100)}</span>
    against trend in {QUARTERS[col]}
  </p>
  {#if s.widest.length > 0}
    <p class="mt-1.5 text-secondary">Widest pay calendars inside it, in {QUARTERS[col]}:</p>
    {#each s.widest as i (i.code)}
      <p class="mt-0.5 flex items-baseline justify-between gap-3 leading-snug">
        <span>{i.name}</span>
        <span class="tabular-nums">{formatOff(i.quarters[col] ?? 100)}</span>
      </p>
    {/each}
  {/if}
{/snippet}

<Section
  title="Most industries barely have a season; a few live by one"
  deck="Each private industry's jobs by month, and each sector's pay per job by quarter, against their own trend. Only industries with a month {SEASONAL}% or more off trend are listed."
  {load}
  what="the national quarterly figures since 2022"
  height="1002px"
>
  {#snippet children(calendar: Calendar)}
    <div class="space-y-3">
      <!-- The key: one swatch a class, its edges marked between them. -->
      <div class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1" aria-hidden="true">
        <span class="axis-title">Above or below trend</span>
        <svg width={7 * SWATCH} height="26">
          {#each [-3, -2, -1, 0, 1, 2, 3] as off, i (off)}
            {@const edge = off === 0 ? 0 : (EDGES[Math.abs(off) - 1] ?? 0)}
            <rect
              x={i * SWATCH}
              width={SWATCH}
              height="12"
              fill={fill(100 + Math.sign(off) * edge)}
            />
            {#if off !== 0}
              <text x={(i + (off < 0 ? 1 : 0)) * SWATCH} y="25" text-anchor="middle" class="tick"
                >{off < 0 ? "−" : "+"}{edge}%</text
              >
            {/if}
          {/each}
        </svg>
      </div>
      <div class="grid gap-8 lg:grid-cols-[2fr_1fr]">
        <div class="min-w-0">
          <h3 class="axis-title mb-1">Jobs by month</h3>
          <Heatmap
            groups={calendar.seasonal}
            columns={MONTHS}
            values={(i: Industry) => i.months}
            label="Jobs by month against trend for the private industries with a month {SEASONAL}% or more off it"
          >
            {#snippet tip(i: Industry, col: number)}{@render jobsTip(i, col, calendar)}{/snippet}
          </Heatmap>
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
    </div>
  {/snippet}
  {#snippet table(calendar: Calendar)}
    <TableView
      summary="{formatCount(
        calendar.seasonal.reduce((n, g) => n + g.rows.length, 0),
      )} seasonal industries, jobs by month against trend"
      columns={["Industry", "Season", ...MONTHS.map((m) => m.slice(0, 3))]}
      text={2}
      rows={calendar.seasonal.flatMap((g) =>
        g.rows.map((i) => ({
          key: i.code,
          cells: [`${i.code} ${i.name}`, g.label, ...i.months.map(formatOff)],
        })),
      )}
    />
  {/snippet}
</Section>
