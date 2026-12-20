<script lang="ts">
  import { REGIONS } from "../areas";
  import { formatCompact, formatCount, formatMultiple, listing } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { growth, loadStateJobs, type StateJobs } from "./model";

  // The state under the pointer, on the chart or in the table view, and the region picked in the key.
  let pointed = $state("");
  let region = $state("");

  function takeaway(d: StateJobs): string {
    const [top] = d.states;
    const passed = d.passings.map((p) => `${p.state.name} in ${String(p.year)}`);
    return [
      top
        ? `In ${String(d.lastYear)} ${top.name} had ${formatCompact(top.last.jobs)} jobs, ${formatMultiple(top.last.jobs / d.smallest.last.jobs)} as many as ${d.smallest.name}.`
        : "",
      passed.length > 0
        ? `${d.leader.name}, the largest in ${String(d.firstYear)}, was passed by ${listing(passed)}.`
        : "",
    ].join(" ");
  }
</script>

<Section
  title="Where the jobs are, since 1939"
  deck="Annual average nonfarm jobs in each state, DC, Puerto Rico and the Virgin Islands, on a log scale: equal slopes are equal rates of growth. Colour is the Census region."
  load={loadStateJobs()}
  reading="state jobs"
  height="h-[470px] sm:h-[570px]"
>
  {#snippet children(data: StateJobs)}
    <p class="text-sm">{takeaway(data)}</p>
    <Key items={REGIONS} bind:picked={region} label="Colour key: pick a region" />
    <Chart {data} bind:pointed {region} />
  {/snippet}
  {#snippet notes(data: StateJobs)}
    <p class="text-sm text-secondary">
      Steeper is faster: since {data.baseYear}, the first year with every state, jobs have grown
      {listing(data.regionGrowth.map((r) => `${formatMultiple(r.growth)} in the ${r.region}`))}. The
      dots are where {data.leader.name} was passed. Pick a region in the key to see its states.
    </p>
    <TableView summary="{data.states.length} units">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>State</th>
          <th class={TABLE.th}>Region</th>
          <th class={TABLE.thNum}>Jobs {data.lastYear}</th>
          <th class={TABLE.thNum}>Rank</th>
          <th class={TABLE.thNum}>First year</th>
          <th class={TABLE.thNum}>Jobs then</th>
          <th class={TABLE.thNum}>Growth</th>
        </tr>
      </thead>
      <tbody>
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
      </tbody>
    </TableView>
  {/snippet}
</Section>
