<script lang="ts">
  import { formatCount, formatSignedCount } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatGrowth, loadNycIndustries, type NycIndustries } from "./model";
  import Trend from "./Trend.svelte";

  // The part under the pointer, on the chart or in the table view, and the group picked.
  let pointed = $state("");
  let group = $state("");
</script>

<Section
  title="New York City's care jobs boomed while its factories emptied"
  deck={(data: NycIndustries) =>
    `Each dot is an industry's jobs in ${String(data.first)} (across) and ${String(data.last)} (up), on log scales. Above the solid line it grew; above the City line, faster than the city. A ring is the rest of a broader industry.`}
  load={loadNycIndustries()}
  reading="New York City's industries"
  height="h-[700px] lg:h-[740px]"
  summary={(data: NycIndustries) => `${String(data.parts.length)} industries`}
>
  {#snippet children(data: NycIndustries)}
    <!-- Narrow: key, chart, history. Wide: the chart, with the key and the history beside it. -->
    <div class="grid gap-x-6 gap-y-3 lg:grid-cols-[730px_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
      <div class="self-start lg:col-start-2 lg:row-start-1 lg:pt-5">
        <p class="font-chart axis-title">Growth in jobs, {data.first} to {data.last}</p>
        <Key
          items={data.groups.map(({ name, colour, growth }) => ({
            ...{ id: name, colour },
            label: `${name} ${formatGrowth(growth)}`,
          }))}
          bind:picked={group}
          label="Colour key: pick a group of industries"
          class="lg:flex-col lg:items-start"
        />
      </div>
      <div class="min-w-0 lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <Chart {data} bind:pointed {group} />
      </div>
      <div class="min-w-0 lg:col-start-2">
        <p class="font-chart axis-title">All jobs in the city</p>
        <Trend {data} />
      </div>
    </div>
  {/snippet}
  {#snippet head(data: NycIndustries)}
    <th class={TABLE.th}>Industry</th>
    <th class={TABLE.thNum}>{data.first}</th>
    <th class={TABLE.thNum}>{data.last}</th>
    <th class={TABLE.thNum}>Growth</th>
    <th class={TABLE.thNum}>Change</th>
  {/snippet}
  {#snippet rows(data: NycIndustries)}
    {#each data.parts as p (p.code)}
      <tr
        class="{TABLE.row} {p.code === pointed ? 'bg-track' : ''}"
        onpointerenter={() => (pointed = p.code)}
        onpointerleave={() => (pointed = "")}
      >
        <td class={TABLE.td}>
          {p.name}
          <span class="block text-xs text-secondary">{p.supersector}</span>
        </td>
        <td class={TABLE.num}>{formatCount(p.before)}</td>
        <td class={TABLE.num}>{formatCount(p.after)}</td>
        <td class={TABLE.num}>{formatGrowth(p.growth)}</td>
        <td class={TABLE.num}>{formatSignedCount(p.after - p.before)}</td>
      </tr>
    {/each}
  {/snippet}
</Section>
