<script lang="ts">
  // Chart 6: the page's time series by quarter, and the one firm every count of client names must
  // set apart. Policy Connect's declarations and all other firms', as counts or as shares.
  import { POLICY_CONNECT, SURVIVORSHIP_POINTER } from "../data";
  import {
    formatCount,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    inWords,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadQuarters, type Quarter, type Show } from "./load";

  let show = $state<Show>("declarations");

  /** The unbroken run of quarters, from its first long list, with over two fifths of the declarations. */
  function finding(quarters: readonly Quarter[]): string {
    const since = quarters.filter((q) => q.quarter >= POLICY_CONNECT.from);
    // The run always ends: the unpublished quarter has a share of 0.
    const run = since.slice(
      0,
      since.findIndex((q) => q.share <= 0.4),
    );
    const shares = run.map((q) => q.share);
    return `For ${inWords(run.length)} quarters from ${formatQuarter(POLICY_CONNECT.from)}, Policy Connect alone made ${formatPercentWhole(Math.min(...shares))} to ${formatPercentWhole(Math.max(...shares))} of client declarations`;
  }
</script>

<Frame
  position={6}
  title="Policy Connect's share of client declarations by quarter"
  {finding}
  deck="Client declarations by quarter: each is one client name on one firm's return."
  load={loadQuarters()}
  what="declarations by quarter"
  height="360px"
  note="Policy Connect appears to list the paying members of the parliamentary groups it runs, judging by the names. Its early share is overstated, as {SURVIVORSHIP_POINTER}."
>
  {#snippet controls()}
    <RadioGroup
      label="Show"
      options={[
        { value: "declarations", label: "Declarations" },
        { value: "share", label: "Share of the quarter" },
      ]}
      bind:value={show}
    />
  {/snippet}
  {#snippet children(quarters: readonly Quarter[])}
    <Chart {quarters} {show} />
  {/snippet}
  {#snippet table(quarters: readonly Quarter[])}
    <TableView summary={plural(quarters.filter((q) => !q.missing).length, "quarter")}>
      <thead>
        <tr>
          <th>Quarter</th>
          <th>Policy Connect</th>
          <th>All other firms</th>
          <th>Total</th>
          <th>Policy Connect's share</th>
        </tr>
      </thead>
      <tbody>
        {#each quarters as q (q.quarter)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(q.quarter)}</td>
            {#if q.missing}
              <td colspan="4" class="text-secondary">not published</td>
            {:else}
              <td>{q.nil ? "nil return" : formatCount(q.policyConnect)}</td>
              <td>{formatCount(q.total - q.policyConnect)}</td>
              <td>{formatCount(q.total)}</td>
              <td>{formatPercent(q.share)}</td>
            {/if}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
