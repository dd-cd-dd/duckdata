<script lang="ts">
  import { YEAR } from "../data";
  import { formatCount, formatDollars, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadSize, type Size } from "./load";

  const load = loadSize();
  let pointed = $state("");
</script>

<Frame
  title="Bigger places pay more, mostly at the top"
  deck="Annual pay of the 10th-percentile, median and 90th-percentile worker in every metro and non-metro area in May {YEAR}, by the area's number of jobs. Lines are fitted over the metros."
  {load}
  reading="pay and jobs for every area"
  height="h-[484px] md:h-[544px]"
>
  {#snippet children(size: Size)}
    <ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
      <li class="inline-flex items-center gap-1.5 text-secondary">
        <span class="size-2 rounded-full border border-mixed"></span>
        Non-metro area
      </li>
      <li class="inline-flex items-center gap-1.5 text-secondary">
        <span class="size-2 rounded-full bg-mixed"></span>
        Puerto Rico, Guam, Virgin Islands
      </li>
    </ul>
    <Chart {size} bind:pointed />
  {/snippet}
  {#snippet table(size: Size)}
    <TableView count={size.areas.length} noun="areas">
      <thead>
        <tr>
          <th>Area</th>
          <th>Jobs</th>
          <th>10th</th>
          <th>Median</th>
          <th>90th</th>
          <th>90th ÷ 10th</th>
        </tr>
      </thead>
      <tbody>
        {#each size.areas as a (a.code)}
          <tr
            class={a.code === pointed ? "bg-track" : ""}
            onpointerenter={() => (pointed = a.code)}
            onpointerleave={() => (pointed = "")}
          >
            <td>
              {a.name}{#if a.kind !== "metro"}<span class="text-secondary">
                  · {a.kind === "nonmetro" ? "non-metro" : "territory"}</span
                >{/if}
            </td>
            <td>{formatCount(a.jobs)}</td>
            <td>{formatDollars(a.p10)}</td>
            <td>{formatDollars(a.median)}</td>
            <td>{formatDollars(a.p90)}</td>
            <td>{formatTimes(a.p90 / a.p10)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
