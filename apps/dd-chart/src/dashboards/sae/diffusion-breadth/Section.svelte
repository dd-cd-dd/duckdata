<script lang="ts">
  import { formatMonth } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatIndex, loadSpells, type Diffusion } from "./model";
</script>

<Section
  title="How widespread is job growth?"
  deck={() =>
    "The diffusion index: the share of states (with DC) and of metros with more jobs than a year earlier, an unchanged one counting half. Below 50, more are losing jobs than gaining."}
  load={loadSpells()}
  reading="the diffusion index"
  height="h-[390px] sm:h-[450px]"
  summary={(data: Diffusion) => `${String(data.spells.length)} spells under 50`}
>
  {#snippet children(data: Diffusion)}
    <Ramp low="Strips: 0" centre="50" high="100" />
    <Chart {data} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>States index under 50</th>
    <th class={TABLE.thNum}>Months under 50</th>
    <th class={TABLE.thNum}>States low</th>
    <th class={TABLE.thNum}>Metros low</th>
  {/snippet}
  {#snippet rows(data: Diffusion)}
    {#each data.spells as { from, to, below, statesLow, metrosLow } (from.t)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}
          >{formatMonth(from)} to {to === data.latest ? "now" : formatMonth(to)}</td
        >
        <td class={TABLE.num}>{below}</td>
        <td class={TABLE.num}
          >{formatIndex(statesLow.index.states[12])}, {formatMonth(statesLow)}</td
        >
        <td class={TABLE.num}>{formatIndex(metrosLow.index.msas[12])}, {formatMonth(metrosLow)}</td>
      </tr>
    {/each}
  {/snippet}
</Section>
