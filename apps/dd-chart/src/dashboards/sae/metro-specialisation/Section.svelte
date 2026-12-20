<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadSpecialisation, type Dot, type Specialisation, type Strip } from "./model";

  /**
   * The contrast the chart is about: the supersector whose middle 90% of metros is tightest, and the
   * one whose highest metro share is the most times its lowest.
   */
  function takeaway(data: Specialisation): string {
    const at = (dots: readonly Dot[], q: number) =>
      dots[Math.round(q * (dots.length - 1))]?.share ?? 0;
    const even = data.strips.reduce((a, b) =>
      at(b.dots, 0.95) / at(b.dots, 0.05) < at(a.dots, 0.95) / at(a.dots, 0.05) ? b : a,
    );
    const range = (s: Strip) => (s.dots.at(-1)?.share ?? 0) / (s.dots[0]?.share ?? 1);
    const spread = data.strips.reduce((a, b) => (range(b) > range(a) ? b : a));
    const low = spread.dots[0];
    const high = spread.dots.at(-1);
    if (low === undefined || high === undefined) return "";
    return `In ${String(data.year)}, nine metros in ten got between ${formatPercent(at(even.dots, 0.05))} and ${formatPercent(at(even.dots, 0.95))} of their jobs from ${even.label.toLowerCase()}. ${spread.label} ran from ${formatPercent(low.share)} in ${low.metro.name} to ${formatPercent(high.share)} in ${high.metro.name}.`;
  }
</script>

<Section
  title="What each metro does for a living"
  deck="One strip for each of BLS's ten supersectors, the broad industry groups that add up to all jobs, and one dot per metro, placed by the supersector's share of the metro's jobs (log scale). The black line is the median metro; the grey band spans the 50 states."
  load={loadSpecialisation()}
  reading="metro and state employment"
  height="h-[1100px]"
>
  {#snippet children(data: Specialisation)}
    <p class="text-sm">{takeaway(data)}</p>
    <Chart {data} />
  {/snippet}
  {#snippet notes(data: Specialisation)}
    <p class="text-sm text-secondary">
      Hover a metro to see its whole profile. Wide strips are the specialisms: the towns named at
      their right-hand ends live off one industry, the factory towns of manufacturing, the oil towns
      of mining, the college towns of government and the resort towns of leisure. Trade and other
      services take a similar share almost everywhere, and no state is anywhere near as lopsided.
    </p>
    <p class="text-xs text-secondary">
      Annual averages of jobs, not seasonally adjusted. Shares are of each metro's total nonfarm
      jobs. Smaller metros publish fewer supersectors, so strip counts differ. Public universities
      and hospitals count as government.
    </p>
    <TableView summary="{data.metros.length} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.thNum}>Jobs</th>
          {#each data.strips as s (s.sector)}
            <th class={TABLE.thNum}>{s.label}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each data.metros as m (m.code)}
          <tr class={TABLE.row}>
            <td class="{TABLE.td} whitespace-nowrap">{m.name}</td>
            <td class={TABLE.num}>{formatCount(m.total)}</td>
            {#each data.strips as s (s.sector)}
              {@const share = m.shares.get(s.sector)}
              <td class={TABLE.num}>{share === undefined ? "" : formatPercent(share)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
