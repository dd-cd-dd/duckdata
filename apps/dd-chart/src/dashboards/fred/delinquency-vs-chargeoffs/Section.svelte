<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import Lines from "./Lines.svelte";
  import { COLORS, GROUPS, loadYears, NAMES, tell, yearLabel, type Story, type Year } from "./load";
  import Loop from "./Loop.svelte";

  const load = loadYears().then((years) => ({ years, story: tell(years) }));
  // The year under the pointer or keyboard in either chart; both charts mark it.
  let active = $state<number>();

  function takeaway({ peaks: { large, other }, echo }: Story): string {
    const p = formatPercent;
    return [
      `In their worst years the 100 largest banks had ${p(large.delinquency.large.delinquency)} of their mortgages delinquent (${String(large.delinquency.year)}) and wrote off ${p(large.chargeOff.large.chargeOff)} (${String(large.chargeOff.year)}), ${(large.delinquency.large.delinquency / other.delinquency.other.delinquency).toFixed(1)} and ${(large.chargeOff.large.chargeOff / other.chargeOff.other.chargeOff).toFixed(1)} times the other banks' worst of ${p(other.delinquency.other.delinquency)} and ${p(other.chargeOff.other.chargeOff)}.`,
      echo &&
        `They had about as many loans delinquent in ${String(echo.later.year)} (${p(echo.later.large.delinquency)}) as in ${String(echo.crest.year)} (${p(echo.crest.large.delinquency)}), yet wrote off ${p(echo.later.large.chargeOff)} against ${p(echo.crest.large.chargeOff)}.`,
    ]
      .filter((s) => typeof s === "string")
      .join(" ");
  }
</script>

<Frame
  title="The crisis loop: delinquencies and charge-offs at large and small banks"
  deck="Single-family mortgages held by US commercial banks, yearly averages. The loop follows each group year by year: across is the share of loans behind on payments, up is the share written off as lost. The lines give the same two rates against time. Hover or use the arrow keys for any year."
>
  <Loaded {load} what="the delinquency and charge-off rates" height="464px">
    {#snippet children({ years, story }: { years: readonly Year[]; story: Story })}
      <p class="text-sm">{takeaway(story)}</p>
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
      <p class="text-sm text-secondary">
        Both paths turn clockwise: out and up as loans went bad, down as the losses were written off
        while the arrears stayed, then back along the floor. The big banks' loop is the wide one.
      </p>
      <p class="text-xs text-secondary">
        Federal Reserve, Charge-Off and Delinquency Rates on Loans and Leases at Commercial Banks
        (FRED DRSFRMT100S, CORSFRMT100S, DRSFRMOBS, CORSFRMOBS): quarterly, seasonally adjusted,
        today's revision of each quarter, averaged over each calendar year. Charge-offs are net of
        recoveries, so they dip below zero when banks recover more on old losses than they write
        off.
      </p>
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
  </Loaded>
</Frame>
