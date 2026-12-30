<script lang="ts">
  // The foundation's worked example, to be deleted once real sections stand: one read, one chart
  // with a key and a tooltip, one table.
  import { OUTCOMES } from "../data";
  import { formatCount, formatQuarter, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { STACK, loadFiled, type Filed } from "./load";

  const load = loadFiled();
</script>

<Frame
  title="Three in ten returns declare no lobbying"
  deck="Returns on the register for each quarter since 2015, by what they say: clients named, nil (no lobbying that the law counts), or a blank page."
  {load}
  what="returns by quarter"
  height="348px"
  note="Firms that left the register before February 2025 are gone from it with all their returns, so the early columns are too low. April to June 2023 was never published."
>
  {#snippet children(filed: Filed)}
    <Chart {filed} />
  {/snippet}
  {#snippet table(filed: Filed)}
    <TableView summary="{filed.quarters.length} quarters">
      <thead>
        <tr>
          <th>Quarter</th>
          {#each STACK as outcome (outcome)}
            <th>{OUTCOMES[outcome].label}</th>
          {/each}
          <th>Returns</th>
          <th>Nil share</th>
        </tr>
      </thead>
      <tbody>
        {#each filed.quarters as q (q.quarter)}
          <tr>
            <td>{formatQuarter(q.quarter)}</td>
            {#if q.missing}
              <td colspan={STACK.length + 2} class="text-secondary">not published</td>
            {:else}
              {#each STACK as outcome (outcome)}
                <td>{formatCount(q.counts[outcome])}</td>
              {/each}
              <td>{formatCount(q.total)}</td>
              <td>{formatShare(q.counts.nil, q.total)}</td>
            {/if}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
