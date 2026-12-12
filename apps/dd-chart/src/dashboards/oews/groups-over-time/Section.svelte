<script lang="ts">
  import { ink, plotly } from "../../../palette";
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

  function takeaway(d: Groups): string {
    const [a, b, c] = d.groups;
    const shrank = d.groups.filter((g) => g.last.index < 1);
    const names = (list: readonly { short: string; last: { index: number } }[]) =>
      list.map((g) => `${g.short.toLowerCase()} (${formatChange(g.last.index)})`);
    const top = a && b && c ? names([a, b, c]) : [];
    const low = names(shrank.toReversed());
    return `From May ${String(d.total.first.year)} to May ${String(d.total.last.year)} jobs grew ${formatChange(d.total.last.index)}, to ${formatJobs(d.total.last.jobs)}. The fastest growing groups were ${top.slice(0, -1).join(", ")} and ${top.at(-1) ?? ""}${low.length > 0 ? `; only ${low.join(" and ")} ${low.length === 1 ? "has" : "have"} fewer jobs than in ${String(d.total.first.year)}` : ""}.`;
  }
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
  function pandemic(d: Groups): string {
    const change = (g: Group) => {
      const [then, now] = [at(g, PANDEMIC - 1), at(g, PANDEMIC)];
      return then && now ? now.jobs / then.jobs : 1;
    };
    const worst = d.groups.toSorted((x, y) => change(x) - change(y)).slice(0, 2);
    return `${worst.map((g) => `${g.short.toLowerCase()} ${formatChange(change(g))}`).join(", ")}, against ${formatChange(change(d.total))} for all jobs`;
  }
</script>

<Frame
  title="Fifteen Mays: how the mix of work changed"
  deck="Wage-and-salary jobs in each of the 22 major occupation groups, as a change from May 2011, all on one scale. Fastest growing first; the grey line in every panel is all jobs."
  {load}
  reading="fifteen years of national occupation totals"
  height="h-[1370px] md:h-[750px]"
>
  {#snippet children(data: Groups)}
    <p class="text-sm">{takeaway(data)}</p>
    <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#191919]">
      <span class="inline-flex items-center gap-1.5">
        <span
          class="inline-block h-0.5 w-4 rounded-full"
          style:background-color={plotly.categorical[0]}
        ></span>
        Group, in today's classification
      </span>
      <span class="inline-flex items-center gap-1.5">
        <svg width="16" height="4" aria-hidden="true"
          ><line
            x1="1"
            x2="15"
            y1="2"
            y2="2"
            stroke={plotly.categorical[0]}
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
    <p class="text-xs text-[#666]">
      Change in jobs from May {data.total.first.year} to May {year === 0
        ? data.total.last.year
        : year}{year === 0 || year === data.total.last.year
        ? ""
        : `; all jobs ${formatChange(at(data.total, year)?.index ?? 1)}`}
    </p>
    <Chart {data} bind:year={() => (year === 0 ? data.total.last.year : year), (v) => (year = v)} />
    <p class="text-sm text-[#666]">
      In May {PANDEMIC}, {pandemic(data)}. The dotted lines are the figures BLS published before May
      {MOVED_IN} reclassified about 2.2 million personal care aides as healthcare support and 2.1 million
      stock clerks as transportation: read naively they show a boom and a collapse that never happened,
      so the solid lines count those jobs in their new group in every year. The rule at May
      {NEW_ESTIMATOR} is a new estimator: part of management's jump that year is general and operations
      managers coded differently, not new managers. Point at a panel to read every group in that May.
    </p>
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
