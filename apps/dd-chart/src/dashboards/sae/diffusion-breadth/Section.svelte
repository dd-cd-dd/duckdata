<script lang="ts">
  import { ink } from "../../../palette";
  import { formatMonth } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatIndex, loadSpells, type Diffusion } from "./model";
</script>

<Section
  title="How widespread is job growth?"
  deck="The diffusion index: the share of the 50 states and DC, and of the 387 US metros, with more jobs than a year before, counting an unchanged one as half. Below 50, more are losing jobs than gaining."
  load={loadSpells()}
  reading="the diffusion index"
  height="h-[390px] sm:h-[450px]"
>
  {#snippet children(data: Diffusion)}
    <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
      <span class="inline-flex items-center gap-1.5">
        <span class="inline-block size-2.5" style:background-color={ink.axis}></span>
        States index under 50
      </span>
      <Ramp low="Strips: 0" centre="50" high="100" />
    </div>
    <Chart {data} />
  {/snippet}
  {#snippet table(data: Diffusion)}
    <TableView summary="{data.spells.length} spells under 50">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>States index under 50</th>
          <th class={TABLE.thNum}>Months</th>
          <th class={TABLE.thNum}>Low</th>
          <th class={TABLE.thNum}>Metros low</th>
          <th class={TABLE.thNum}>1-month over 50 from</th>
          <th class={TABLE.thNum}>12-month over 50 from</th>
        </tr>
      </thead>
      <tbody>
        {#each data.spells as s (s.from.t)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{formatMonth(s.from)} to {formatMonth(s.to)}</td>
            <td class={TABLE.num}>{s.below}</td>
            <td class={TABLE.num}>{formatIndex(s.low.index.states[12])}, {formatMonth(s.low)}</td>
            <td class={TABLE.num}
              >{formatIndex(s.metroLow.index.msas[12])}, {formatMonth(s.metroLow)}</td
            >
            <td class={TABLE.num}>{s.turn ? formatMonth(s.turn) : "–"}</td>
            <td class={TABLE.num}>{s.back ? formatMonth(s.back) : "not yet"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
