<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Lines from "./Lines.svelte";
  import { GROUPS, loadYears, yearLabel, type Year } from "./load";
  import Loop from "./Loop.svelte";

  const load = loadYears();
  // The year under the pointer or keyboard in either chart; both charts mark it.
  let active = $state.raw<Year>();
</script>

<Frame
  title="After 2008 the largest banks' mortgages went bad far more than the rest"
  deck="Share of banks' single-family mortgages 30+ days past due or not accruing (delinquent), and share charged off, net of recoveries. Yearly averages."
  {load}
  what="the delinquency and charge-off rates"
  height="464px"
  summary={(years: readonly Year[]) => `${String(years.length)} years`}
>
  {#snippet children(years: readonly Year[])}
    <ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-secondary">
      {#each GROUPS as g (g.key)}
        <li class="inline-flex items-center gap-1.5">
          <span class="inline-block h-0.5 w-4" style:background-color={g.color}></span>
          {g.name}
        </li>
      {/each}
    </ul>
    <div class="grid gap-x-8 gap-y-4 *:min-w-0 lg:grid-cols-[3fr_2fr]">
      <Loop {years} bind:active />
      <Lines {years} bind:active />
    </div>
  {/snippet}
  {#snippet table(years: readonly Year[])}
    <thead>
      <tr>
        <th rowspan="2">Year</th>
        {#each GROUPS as g (g.key)}
          <th colspan="2">{g.name}</th>
        {/each}
      </tr>
      <tr>
        {#each GROUPS as g (g.key)}
          <th>Delinquent</th>
          <th>Charged off</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each years.toReversed() as d (d.year)}
        <tr>
          <td class="whitespace-nowrap">{yearLabel(d)}</td>
          {#each GROUPS as g (g.key)}
            <td>{formatPercent(d[g.key].delinquency)}</td>
            <td>{formatPercent(d[g.key].chargeOff)}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
