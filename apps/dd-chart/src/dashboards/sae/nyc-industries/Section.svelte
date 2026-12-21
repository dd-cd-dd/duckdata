<script lang="ts">
  import { formatCount, formatSignedCount } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatGrowth, loadNycIndustries, type NycIndustries, type Part } from "./model";
  import Trend from "./Trend.svelte";

  // The part under the pointer, on the chart or in the table view, and the group picked.
  let pointed = $state("");
  let group = $state("");

  const multiple = (p: Part) => p.after / p.before;
</script>

<Section
  title="New York City's care jobs boomed while its factories emptied"
  deck="Each dot is an industry, by its jobs in 1990 (across) and now (up), on log scales. Above the solid diagonal it grew; above the black dashed line it outgrew the city. A ring is the rest of a broader industry."
  load={loadNycIndustries()}
  reading="New York City's industries"
  height="h-[700px] lg:h-[740px]"
>
  {#snippet children(data: NycIndustries)}
    <!-- Narrow: key, chart, history. Wide: the chart, with the key and the history beside it. -->
    <div class="grid gap-x-6 gap-y-3 lg:grid-cols-[730px_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
      <Key
        items={data.groups.map((g) => ({ id: g.name, label: g.name, colour: g.colour }))}
        bind:picked={group}
        label="Colour key: pick a group of industries"
        class="self-start lg:col-start-2 lg:row-start-1 lg:flex-col lg:items-start lg:pt-5"
      />
      <div class="min-w-0 lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <Chart {data} bind:pointed {group} />
      </div>
      <div class="min-w-0 lg:col-start-2">
        <p class="font-chart axis-title">All jobs in the city</p>
        <Trend {data} />
      </div>
    </div>
  {/snippet}
  {#snippet table(data: NycIndustries)}
    <TableView summary="{data.parts.length} industries">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Industry</th>
          <th class={TABLE.th}>Supersector</th>
          <th class={TABLE.thNum}>{data.first}</th>
          <th class={TABLE.thNum}>{data.last}</th>
          <th class={TABLE.thNum}>Change</th>
          <th class={TABLE.thNum}>Growth</th>
        </tr>
      </thead>
      <tbody>
        {#each data.parts.toSorted((a, b) => multiple(b) - multiple(a)) as p (p.key)}
          <tr
            class="{TABLE.row} {p.key === pointed ? 'bg-track' : ''}"
            onpointerenter={() => (pointed = p.key)}
            onpointerleave={() => (pointed = "")}
          >
            <td class={TABLE.td}>{p.name}</td>
            <td class="{TABLE.td} whitespace-nowrap text-secondary">{p.supersector.name}</td>
            <td class={TABLE.num}>{formatCount(p.before)}</td>
            <td class={TABLE.num}>{formatCount(p.after)}</td>
            <td class={TABLE.num}>{formatSignedCount(p.after - p.before)}</td>
            <td class={TABLE.num}>{formatGrowth(multiple(p))}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
