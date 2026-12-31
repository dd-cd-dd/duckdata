<script lang="ts">
  import { regionColour } from "../areas";
  import { formatChange, formatCount, formatDollars, formatHours } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { ROWS, loadPayVsSize, regionName, type PayVsSize, type View } from "./model";

  const id = $props.id();
  let view = $state<View>("size");
  let picked = $state("");
  const KEY = ROWS.map((id) => ({ id, label: regionName(id), colour: regionColour(id) }));
  const VIEWS: readonly { readonly value: View; readonly label: string }[] = [
    { value: "size", label: "Pay against size" },
    { value: "trend", label: "Against the trend, by region" },
  ];
</script>

<Section
  title={view === "size"
    ? "Bigger metros pay more per hour"
    : "For their size, Western metros pay more and Southern ones less"}
  deck={(data: PayVsSize) =>
    view === "size"
      ? `Metros in ${String(data.year)} by jobs and private-sector hourly pay, on log scales. The line is the trend without Puerto Rico.`
      : `Each metro’s private-sector hourly pay in ${String(data.year)} against the trend for its number of jobs. The trend leaves out Puerto Rico.`}
  load={loadPayVsSize()}
  reading="metro jobs and pay"
  height="h-[480px] sm:h-[560px]"
  summary={(data: PayVsSize) => `${formatCount(data.metros.length)} metros`}
>
  {#snippet children(data: PayVsSize)}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
      <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <legend class="float-left mr-1 text-secondary">Show</legend>
        {#each VIEWS as v (v.value)}
          <label class="inline-flex cursor-pointer items-center gap-1.5">
            <input type="radio" class="accent-ink" name={id} value={v.value} bind:group={view} />
            {v.label}
          </label>
        {/each}
      </fieldset>
      <Key items={KEY} bind:picked label="Region" />
    </div>
    <Chart {data} {view} {picked} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>Metro</th>
    <th class={TABLE.th}>Region</th>
    <th class={TABLE.thNum}>Jobs</th>
    <th class={TABLE.thNum}>Hourly pay</th>
    <th class={TABLE.thNum}>Against the trend</th>
    <th class={TABLE.thNum}>Weekly hours</th>
  {/snippet}
  {#snippet rows(data: PayVsSize)}
    {#each data.metros.toSorted((a, b) => b.gap - a.gap) as m (m.code)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{m.name}</td>
        <td class="{TABLE.td} whitespace-nowrap">{regionName(m.region)}</td>
        <td class={TABLE.num}>{formatCount(m.jobs)}</td>
        <td class={TABLE.num}>{formatDollars(m.pay)}</td>
        <td class={TABLE.num}>{formatChange(m.gap, 0)}</td>
        <td class={TABLE.num}>{formatHours(m.hours)}</td>
      </tr>
    {/each}
  {/snippet}
</Section>
