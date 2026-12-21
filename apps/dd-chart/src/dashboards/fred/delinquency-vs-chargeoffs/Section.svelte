<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Lines from "./Lines.svelte";
  import { COLORS, GROUPS, loadYears, NAMES, yearLabel, type Year } from "./load";
  import Loop from "./Loop.svelte";

  const load = loadYears();
  // The year under the pointer or keyboard in either chart; both charts mark it.
  let active = $state<number>();
</script>

<Frame
  title="After 2008 the largest banks' mortgages went bad far more than the rest"
  deck="Share of banks' single-family mortgages delinquent and charged off (net of recoveries), yearly averages. The loop follows both rates year by year."
  {load}
  what="the delinquency and charge-off rates"
  height="464px"
>
  {#snippet children(years: readonly Year[])}
    <ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-secondary">
      {#each GROUPS as g (g)}
        <li class="inline-flex items-center gap-1.5">
          <span class="inline-block h-0.5 w-4" style:background-color={COLORS[g]}></span>
          {NAMES[g]}
        </li>
      {/each}
    </ul>
    <div class="grid gap-x-8 gap-y-4 *:min-w-0 lg:grid-cols-[3fr_2fr]">
      <Loop {years} bind:active />
      <Lines {years} bind:active />
    </div>
  {/snippet}
  {#snippet table(years: readonly Year[])}
    <TableView summary="{years.length} years">
      <thead>
        <tr>
          <th rowspan="2">Year</th>
          {#each GROUPS as g (g)}
            <th colspan="2">{NAMES[g]}</th>
          {/each}
        </tr>
        <tr>
          {#each GROUPS as g (g)}
            <th>Delinquent</th>
            <th>Charged off</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each years as d (d.year)}
          <tr>
            <td class="whitespace-nowrap">{yearLabel(d)}</td>
            {#each GROUPS as g (g)}
              <td>{formatPercent(d[g].delinquency)}</td>
              <td>{formatPercent(d[g].chargeOff)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
