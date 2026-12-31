<script lang="ts">
  import { REGIONS } from "../areas";
  import { formatCount, formatMultiple } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { growth, loadStateJobs, type StateJobs } from "./model";

  // The state under the pointer, on the chart or in the table view, and the region picked in the key.
  let pointed = $state("");
  let region = $state("");
</script>

<Section
  title="California, Texas and Florida have all overtaken New York"
  deck={() =>
    "Annual average nonfarm jobs in each state, DC, Puerto Rico and the Virgin Islands, on a log scale, so equal slopes are equal growth."}
  load={loadStateJobs()}
  reading="state jobs"
  height="h-[490px] sm:h-[590px]"
  summary={(data: StateJobs) => `${String(data.states.length)} units`}
>
  {#snippet children(data: StateJobs)}
    <Key items={REGIONS} bind:picked={region} label="Colour key: pick a region" />
    <Chart {data} bind:pointed {region} />
  {/snippet}
  {#snippet head(data: StateJobs)}
    <th class={TABLE.th}>State</th>
    <th class={TABLE.th}>Region</th>
    <th class={TABLE.thNum}>Jobs {data.lastYear}</th>
    <th class={TABLE.thNum}>Rank</th>
    <th class={TABLE.thNum}>First year</th>
    <th class={TABLE.thNum}>Jobs then</th>
    <th class={TABLE.thNum}>Growth</th>
  {/snippet}
  {#snippet rows(data: StateJobs)}
    {#each data.states as s (s.fips)}
      <tr
        class="{TABLE.row} {s.fips === pointed ? 'bg-track' : ''}"
        onpointerenter={() => (pointed = s.fips)}
        onpointerleave={() => (pointed = "")}
      >
        <td class={TABLE.td}>{s.name}</td>
        <td class="{TABLE.td} text-secondary">{s.region}</td>
        <td class={TABLE.num}>{formatCount(s.last.jobs)}</td>
        <td class={TABLE.num}>{s.last.rank}</td>
        <td class={TABLE.num}>{s.first.year}</td>
        <td class={TABLE.num}>{formatCount(s.first.jobs)}</td>
        <td class={TABLE.num}>{formatMultiple(growth(s))}</td>
      </tr>
    {/each}
  {/snippet}
</Section>
