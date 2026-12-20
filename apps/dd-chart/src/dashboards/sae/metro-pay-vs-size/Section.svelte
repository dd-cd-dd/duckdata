<script lang="ts">
  import type { Region } from "../areas";
  import { formatChange, formatCount, formatDollars, formatHours, formatPercent } from "../format";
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

  function takeaway(d: PayVsSize): string {
    return `In ${String(d.year)}, each doubling of a metro's jobs went with about ${formatPercent(d.perDoubling, 0)} higher average hourly pay; the median of ${formatCount(d.usCount)} U.S. metros was ${formatDollars(d.medianPay)}.`;
  }

  function caption(d: PayVsSize): string {
    const share = (region: Region, above: boolean) => {
      const inRegion = d.metros.filter((m) => m.region === region);
      const n = inRegion.filter((m) => m.gap >= 0 === above).length;
      return formatPercent(n / inRegion.length, 0);
    };
    const us = d.metros.filter((m) => m.region !== "Territory").toSorted((p, q) => q.gap - p.gap);
    const [top, bottom] = [us.at(0), us.at(-1)];
    const pr = d.metros.filter((m) => m.region === "Territory").map((m) => m.pay);
    return [
      `${share("West", true)} of Western metros pay more than the trend for their size, and ${share("South", false)} of Southern ones less.`,
      top && bottom
        ? `The extremes are ${top.short} at ${formatChange(top.gap, 0)} and ${bottom.short} at ${formatChange(bottom.gap, 0)}.`
        : "",
      pr.length > 0
        ? `Puerto Rico's ${String(pr.length)} metros, left out of the trend, pay ${formatDollars(Math.min(...pr))} to ${formatDollars(Math.max(...pr))}.`
        : "",
      "These are averages over every private job, so a metro's mix of industries and occupations moves them as much as its size does, and they are not adjusted for living costs.",
    ]
      .filter((t) => t !== "")
      .join(" ");
  }
</script>

<Section
  title="Bigger metros pay more per hour"
  deck={view === "size"
    ? "Each dot is a metro: further right has more jobs, higher pays more per hour on average across all private employees (both on log scales). The line is the trend through the U.S. metros."
    : "Each dot is a metro, placed by how far its hourly pay sits above or below what the trend predicts for a metro of its size, one row per Census region of its first-named state."}
  load={loadPayVsSize()}
  reading="metro jobs and pay"
  height="h-[480px] sm:h-[560px]"
>
  {#snippet children(data: PayVsSize)}
    <p class="text-sm">{takeaway(data)}</p>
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
            <span
              class="inline-block size-2.5 rounded-full border"
              style:border-color={k.stroke}
              style:background-color={k.fill}
            ></span>
            {k.label}
          </span>
        {/each}
      </div>
    </div>
    <Chart {data} {view} />
  {/snippet}
  {#snippet notes(data: PayVsSize)}
    <p class="text-sm text-secondary">{caption(data)}</p>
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
