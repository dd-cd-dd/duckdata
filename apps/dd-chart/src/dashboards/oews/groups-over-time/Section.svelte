<script lang="ts">
  import { ink } from "../../../palette";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatChange, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { MOVED_IN, NEW_ESTIMATOR, PANDEMIC, loadGroups, type Groups } from "./model";
</script>

<Frame
  title="Office support jobs shrank while management boomed"
  deck="Jobs in each major occupation group over time; the grey line is all jobs. Jobs reclassified in {MOVED_IN} count in their new group throughout."
  load={loadGroups()}
  reading="national occupation totals by year"
  height="h-[1800px] md:h-[700px]"
  summary={(data: Groups) => `${String(data.groups.length)} groups, jobs each May`}
>
  {#snippet children(data: Groups)}
    <FamilyKey />
    <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
      <span class="inline-flex items-center gap-1.5">
        <span class="w-4 border-t-2 border-dotted" style:border-color={ink.tinted}></span>
        As published before {MOVED_IN}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="h-3 w-2" style:background-color={ink.wash}></span>
        Pandemic, May {PANDEMIC}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="h-3 w-px" style:background-color={ink.axis}></span>
        New estimator, May {NEW_ESTIMATOR}
      </span>
    </div>
    <Chart {data} />
  {/snippet}
  {#snippet table({ groups, total }: Groups)}
    <thead>
      <tr>
        <th>Group</th>
        {#each total.points as p (p.year)}
          <th>{p.year}</th>
        {/each}
        <th>Change</th>
      </tr>
    </thead>
    <tbody>
      {#each [...groups, total] as g (g.code)}
        <tr class={g === total ? "font-medium" : ""}>
          <td class="whitespace-nowrap">{g.name}</td>
          {#each g.points as p (p.year)}
            <td>{formatJobs(p.jobs)}</td>
          {/each}
          <td>{formatChange(g.last / g.first)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
