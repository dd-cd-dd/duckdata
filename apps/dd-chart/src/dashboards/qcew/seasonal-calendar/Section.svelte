<script lang="ts">
  import { MONTHS, formatCompact, formatCount, formatMonth } from "../format";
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

  function takeaway(c: Calendar): string {
    const shown = c.seasonal.reduce((n, g) => n + g.rows.length, 0);
    const top = c.industries.toSorted((a, b) => b.reach - a.reach)[0];
    const reaches = c.industries.map((i) => i.reach).toSorted((a, b) => a - b);
    const half = reaches[Math.floor(reaches.length / 2)] ?? 0;
    const lead =
      top === undefined
        ? ""
        : ` ${top.name} runs from ${formatOff(top.months[top.low] ?? 100)} in ${MONTHS[top.low] ?? ""} to ${formatOff(top.months[top.high] ?? 100)} in ${MONTHS[top.high] ?? ""}.`;
    return `${formatCount(shown)} of ${formatCount(c.industries.length)} private industries have a month at least ${String(SEASONAL)}% above or below their trend.${lead} The other ${formatCount(c.industries.length - shown)} never stray that far; half of all industries stay within ${half.toFixed(1)}% all year.`;
  }

  function caption(c: Calendar): string {
    const sectors = c.pay.slice(1).flatMap((g) => g.rows);
    const best = (q: number) =>
      sectors.toSorted((a, b) => (b.quarters[q] ?? 0) - (a.quarters[q] ?? 0))[0];
    const [q1, q4] = [best(0), best(3)];
    const pay =
      q1 && q4
        ? ` Pay keeps a calendar of its own: pay per job in ${q1.name.toLowerCase()} runs ${formatOff(q1.quarters[0] ?? 100)} in the first quarter, when bonuses land, and in ${q4.name.toLowerCase()} ${formatOff(q4.quarters[3] ?? 100)} in the fourth.`
        : "";
    return `Summer, the harvest and the holidays each make their own band, and the school year shows as a July hole.${pay}`;
  }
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
  title="The calendar inside each industry"
  deck="Each row is a private industry; each cell is its jobs in one month (left) or its pay per job in one quarter (right) against its own trend: green above, blue below."
  {load}
  what="the national quarterly figures since 2022"
  height="1000px"
>
  {#snippet children(calendar: Calendar)}
    <p class="text-sm">{takeaway(calendar)}</p>
    <div class="space-y-3">
      <div
        class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-secondary"
        aria-hidden="true"
      >
        <span>Below trend</span>
        <span class="flex">
          {#each [-3, -2, -1, 0, 1, 2, 3] as off (off)}
            {@const edge = off === 0 ? 0 : (EDGES[Math.abs(off) - 1] ?? 0)}
            <span class="flex flex-col items-center">
              <span
                class={[
                  "block h-3 w-10 border-y border-ink sm:w-14",
                  off === -3 && "border-l",
                  off === 3 && "border-r",
                ]}
                style:background={fill(100 + Math.sign(off) * edge)}
              ></span>
              <span class="tabular-nums"
                >{off === 0
                  ? `within ${String(EDGES[0])}`
                  : `${off > 0 ? "+" : "−"}${String(edge)}`}</span
              >
            </span>
          {/each}
        </span>
        <span>Above trend (%); the end colours take everything beyond {EDGES.at(-1)}%</span>
      </div>
      <div class="grid gap-8 lg:grid-cols-[3fr_2fr]">
        <div class="min-w-0">
          <h3 class="mb-1 text-sm font-semibold">Jobs by month</h3>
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
          <h3 class="mb-1 text-sm font-semibold">Pay per job by quarter, by sector</h3>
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
  {#snippet notes(calendar: Calendar)}
    <p class="text-sm text-secondary">{caption(calendar)}</p>
    <p class="text-xs text-secondary">
      The trend is the average of the twelve months (four quarters) centred on each one, so steady
      growth does not read as a season; a jump at the turn of the year unlike the usual one is taken
      as a reclassification and levelled out. Averaged over {formatMonth(calendar.from)} to {formatMonth(
        calendar.to,
      )}, final figures in the 2022 NAICS codes, not seasonally adjusted. Unclassified is left out{calendar.incomplete >
      0
        ? `, and so are ${formatCount(calendar.incomplete)} industries with a suppressed quarter`
        : ""}.
    </p>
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
