<script lang="ts">
  import { formatChange, formatCount, formatDollars, formatHours } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { KEY, loadPayVsSize, regionName, type PayVsSize, type View } from "./model";

  const id = $props.id();
  let view = $state<View>("size");
  const VIEWS: readonly { readonly value: View; readonly label: string }[] = [
    { value: "size", label: "Pay against size" },
    { value: "trend", label: "Against the trend, by region" },
  ];

  const load = loadPayVsSize();
  let year = $state("the latest year");
  load.then(
    (d) => (year = String(d.year)),
    () => undefined,
  );
</script>

<Section
  title={view === "size"
    ? "Bigger metros pay more per hour"
    : "For their size, Western metros pay more and Southern ones less"}
  deck={view === "size"
    ? `Each dot is a metro, by its nonfarm jobs and the average hourly pay of its private-sector employees in ${year}, on log scales. The line is the trend, Puerto Rico left out.`
    : `Each dot is a metro, by how far its average hourly pay in ${year} sits above or below the trend for a metro with its number of jobs.`}
  {load}
  reading="metro jobs and pay"
  height="h-[480px] sm:h-[560px]"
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
      <div
        class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
        aria-label="Colour key"
      >
        {#each KEY as k (k.label)}
          <span class="inline-flex items-center gap-1.5">
            <span class="inline-block size-2.5 rounded-full" style:background-color={k.fill}></span>
            {k.label}
          </span>
        {/each}
      </div>
    </div>
    <Chart {data} {view} />
  {/snippet}
  {#snippet table(data: PayVsSize)}
    <TableView summary="{formatCount(data.metros.length)} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.th}>Region</th>
          <th class={TABLE.thNum}>Jobs</th>
          <th class={TABLE.thNum}>Hourly pay</th>
          <th class={TABLE.thNum}>Against the trend</th>
          <th class={TABLE.thNum}>Weekly hours</th>
        </tr>
      </thead>
      <tbody>
        {#each data.metros.toSorted((a, b) => b.gap - a.gap) as m (m.code)}
          <tr class={TABLE.row}>
            <td class="{TABLE.td} whitespace-nowrap">{m.name}</td>
            <td class="{TABLE.td} whitespace-nowrap">{regionName(m.region)}</td>
            <td class={TABLE.num}>{formatCount(m.jobs)}</td>
            <td class={TABLE.num}>{formatDollars(m.pay)}</td>
            <td class={TABLE.num}>{formatChange(m.gap, 0)}</td>
            <td class={TABLE.num}>{formatHours(m.hours)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
