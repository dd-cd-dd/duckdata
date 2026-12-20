<script lang="ts">
  import { follow } from "../follow.svelte";
  import { formatDollars, formatHours, formatPercent, formatR } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadScatter, type Scatter } from "./model";

  function takeaway(s: Scatter): string {
    const e = s.explained;
    const formatShare = (f: number) => formatPercent(f, 0);
    return `Which industry a dot belongs to accounts for ${formatShare(e.industry.hours)} of the variation in weekly hours and ${formatShare(e.industry.pay)} of the variation in hourly pay; which state, only ${formatShare(e.state.hours)} and ${formatShare(e.state.pay)}.`;
  }
</script>

<Section
  title="Hours and hourly pay: the industry sets both"
  deck="One panel per industry, one dot per state: across, the average hours a week its private-sector employees are paid for; up, what they earn an hour. Blue dots are the panel's industry, grey dots every other one, on the same axes. Panels run from the lowest median hourly pay to the highest."
  load={loadScatter()}
  reading="state hours and earnings"
  height="h-[700px] lg:h-[900px]"
>
  {#snippet children(scatter: Scatter)}
    <p class="text-sm">{takeaway(scatter)}</p>
    <label class="flex items-center gap-2 text-sm">
      <span class="text-secondary">Follow a state</span>
      <!-- A followed unit with no published pay (the territories) shows as none. -->
      <select
        class="rounded border border-axis px-1.5 py-0.5"
        bind:value={
          () => (scatter.states.some((s) => s.fips === follow.fips) ? follow.fips : ""),
          (fips) => (follow.fips = fips)
        }
      >
        <option value="">none</option>
        {#each scatter.states as s (s.fips)}
          <option value={s.fips}>{s.name}</option>
        {/each}
      </select>
    </label>
    <Chart {scatter} followed={follow.fips} />
  {/snippet}
  {#snippet notes(scatter: Scatter)}
    <p class="text-sm text-secondary">
      Each industry keeps to its own patch: leisure and hospitality short and low paid,
      manufacturing and construction long, information well paid. Across all the dots, longer weeks
      go with higher pay (correlation {formatR(scatter.across)}), but not inside a panel ({formatR(
        scatter.within,
      )} once each industry's averages are taken out; in construction the longest weeks are among the
      worst paid): the slope runs between industries, not within them. The state mostly moves a dot up
      or down: {scatter.steady.high} sits near the top of nearly every panel and {scatter.steady
        .low} near the bottom. Follow a state to ring its dot in every panel.
    </p>
    <p class="text-xs text-secondary">
      {scatter.year} annual averages for all employees on private payrolls; hours are hours paid, not
      worked, and earnings are before benefits and irregular bonuses. BLS publishes pay for an industry
      only where its survey sample allows, so information covers {scatter.industries.find(
        (i) => i.code === "50000000",
      )?.points.length ?? 0} states; a missing dot is unpublished, not zero. Mining, logging and construction,
      published together for only seven states, is shown by construction alone. No government rows exist.
    </p>
    <TableView summary="{scatter.industries.length} industries">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Industry</th>
          <th class={TABLE.thNum}>States</th>
          <th class={TABLE.thNum}>Median hours</th>
          <th class={TABLE.thNum}>Median per hour</th>
          <th class={TABLE.th}>Lowest per hour</th>
          <th class={TABLE.th}>Highest per hour</th>
        </tr>
      </thead>
      <tbody>
        {#each scatter.industries as i (i.code)}
          {@const [top, bottom] = [i.points[0], i.points.at(-1)]}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{i.label}</td>
            <td class={TABLE.num}>{i.points.length}</td>
            <td class={TABLE.num}>{formatHours(i.hours)}</td>
            <td class={TABLE.num}>{formatDollars(i.hourly)}</td>
            <td class={TABLE.td}
              >{bottom ? `${bottom.state} ${formatDollars(bottom.hourly)}` : ""}</td
            >
            <td class={TABLE.td}>{top ? `${top.state} ${formatDollars(top.hourly)}` : ""}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
