<script lang="ts">
  import { formatChange, formatCount, formatMonth, formatPercent, formatR } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadShock, type Shock } from "./model";

  function caption(d: Shock): string {
    const { deepest, rebounded, offTrend } = d.named;
    const behind = d.metros.filter((m) => m.since < 0).length;
    const lost = (v: number): string => formatPercent(Math.abs(v), 0);
    return [
      `${deepest.label} fell furthest, losing ${lost(deepest.fall)} of its jobs in two months${
        rebounded !== deepest && rebounded.since > 0
          ? `, yet ${rebounded.label}, which lost ${lost(rebounded.fall)}, now has ${lost(rebounded.since)} more than before.`
          : "."
      }`,
      `How far a metro fell barely sorts where it stands now (correlation ${formatR(d.fits.fall.r)}); how fast it grew in the five years before sorts it far better (${formatR(d.fits.before.r)}).`,
      offTrend.since < 0
        ? `${offTrend.label} is the big exception, up ${lost(offTrend.before)} before and down ${lost(offTrend.since)} since.`
        : "",
      `${String(behind)} of ${String(d.metros.length)} metros still have fewer jobs than in February 2020.`,
    ]
      .filter((t) => t !== "")
      .join(" ");
  }
</script>

<Section
  title="The 2020 shock and what came after, metro by metro"
  deck="Each dot is one U.S. metro, sized by its jobs in February 2020, and sits at the same height in both panels: its seasonally adjusted total nonfarm jobs now against February 2020. Puerto Rico's six metros are left out."
  load={loadShock()}
  reading="metro jobs"
  height="h-[490px]"
>
  {#snippet children(data: Shock)}
    <Chart {data} />
    <p class="text-sm text-[#666]">{caption(data)}</p>
    <TableView summary="{data.metros.length} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.thNum}>Jobs, Feb 2020</th>
          <th class={TABLE.thNum}>Feb to Apr 2020</th>
          <th class={TABLE.thNum}>Feb 2020 to {formatMonth(data.latest)}</th>
          <th class={TABLE.thNum}>Feb 2015 to Feb 2020</th>
        </tr>
      </thead>
      <tbody>
        {#each data.metros as m (m.code)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{m.name}</td>
            <td class={TABLE.num}>{formatCount(m.jobs)}</td>
            <td class={TABLE.num}>{formatChange(m.fall)}</td>
            <td class={TABLE.num}>{formatChange(m.since)}</td>
            <td class={TABLE.num}>{formatChange(m.before)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
