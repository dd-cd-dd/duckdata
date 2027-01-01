<script lang="ts">
  import { formatCount, formatDollars, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadSize, type Size } from "./load";

  const load = loadSize();
  let pointed = $state("");
  const KEY = [
    ["bg-ink", "Metro area"],
    ["border border-ink", "Non-metro area"],
    ["bg-mixed", "US territory"],
  ] as const;
</script>

<Frame
  title="Bigger places pay more, mostly at the top"
  deck={(may: string) =>
    `The 10th-percentile, median and 90th-percentile annual pay in each metro and non-metro area in ${may}, against its number of jobs. Lines are fitted over the metros, territories excluded.`}
  {load}
  reading="pay and jobs for every area"
  height="h-[484px] md:h-[544px]"
  summary={(size: Size) => `${String(size.areas.length)} areas`}
>
  {#snippet children(size: Size)}
    <ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-secondary">
      {#each KEY as [dot, label] (label)}
        <li class="inline-flex items-center gap-1.5">
          <span class="on-white grid size-4 place-items-center rounded-[2px]">
            <span class={["size-2 rounded-full", dot]}></span>
          </span>
          {label}
        </li>
      {/each}
    </ul>
    <Chart {size} bind:pointed />
  {/snippet}
  {#snippet table(size: Size)}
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
            {a.name}
            {#if a.territory || a.nonmetro}
              <span class="text-secondary">· {a.territory ? "territory" : "non-metro"}</span>
            {/if}
          </td>
          <td>{formatCount(a.jobs)}</td>
          <td>{formatDollars(a.p10)}</td>
          <td>{formatDollars(a.median)}</td>
          <td>{formatDollars(a.p90)}</td>
          <td>{formatTimes(a.p90 / a.p10)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
