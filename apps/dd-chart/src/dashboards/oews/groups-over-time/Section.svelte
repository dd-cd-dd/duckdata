<script lang="ts">
  import { ink } from "../../../palette";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatChange, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    MOVED_IN,
    NEW_ESTIMATOR,
    PANDEMIC,
    at,
    loadGroups,
    type Group,
    type Groups,
  } from "./model";

  const load = loadGroups();
  let year = $state(0);

  /** The table view's columns after the group's name. */
  function columns(d: Groups): { label: string; value: (g: Group) => string }[] {
    const jobs = (y: number) => (g: Group) => {
      const p = at(g, y);
      return p ? formatJobs(p.jobs) : "";
    };
    const change = (from: number, to: number) => (g: Group) => {
      const [a, b] = [at(g, from), at(g, to)];
      return a && b ? formatChange(b.jobs / a.jobs) : "";
    };
    const [first, last] = [d.total.first.year, d.total.last.year];
    return [
      ...[first, PANDEMIC - 1, PANDEMIC, last].map((y) => ({
        label: `May ${String(y)}`,
        value: jobs(y),
      })),
      { label: `${String(first)}–${String(last)}`, value: change(first, last) },
      {
        label: `${String(PANDEMIC - 1)}–${String(PANDEMIC)}`,
        value: change(PANDEMIC - 1, PANDEMIC),
      },
      {
        label: `Published ${String(MOVED_IN - 1)}`,
        value: (g) => {
          const p = at(g, MOVED_IN - 1);
          return p && p.published !== p.jobs ? formatJobs(p.published) : "";
        },
      },
    ];
  }
</script>

<Frame
  title="Office and sales jobs shrank while management boomed"
  deck="Jobs in each of the 22 major occupation groups, as a change from May 2011; the grey line is all jobs. Jobs reclassified in {MOVED_IN} count in their new group throughout."
  {load}
  reading="fifteen years of national occupation totals"
  height="h-[1690px] md:h-[673px]"
>
  {#snippet children(data: Groups)}
    <FamilyKey />
    <div class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
      <span class="inline-flex items-center gap-1.5">
        <svg width="16" height="4" aria-hidden="true"
          ><line
            x1="1"
            x2="15"
            y1="2"
            y2="2"
            stroke={ink.tinted}
            stroke-width="1.5"
            stroke-dasharray="0.1 3.5"
            stroke-linecap="round"
          /></svg
        >
        As published before {MOVED_IN}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="inline-block h-3 w-2" style:background-color={ink.wash}></span>
        May {PANDEMIC}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="inline-block h-3 w-px" style:background-color={ink.axis}></span>
        New estimator, May {NEW_ESTIMATOR}
      </span>
    </div>
    <p class="font-chart axis-title">
      Change in jobs, {data.total.first.year}–{year === 0 ? data.total.last.year : year}
    </p>
    <Chart {data} bind:year={() => (year === 0 ? data.total.last.year : year), (v) => (year = v)} />
  {/snippet}
  {#snippet table(data: Groups)}
    <TableView count={data.groups.length} noun="groups">
      <thead>
        <tr>
          {#each ["Group", ...columns(data).map((c) => c.label)] as h, i (i)}
            <th>{h}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each [...data.groups, data.total] as g (g.code)}
          <tr class={g === data.total ? "font-medium" : ""}>
            <td class="whitespace-nowrap">{g.name}</td>
            {#each columns(data) as c (c.label)}
              <td class="whitespace-nowrap">{c.value(g)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
