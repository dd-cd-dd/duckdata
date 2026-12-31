<script lang="ts">
  // Chart 6: the page's time series by quarter, and the one firm every count of client names must
  // set apart. Policy Connect's declarations and all other firms', as counts or as shares.
  import { formatCount, formatPercent, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRegister, type Register, type Show } from "./load";
  import { DECK, NOTE, finding, words } from "./words";

  const load = loadRegister();
  let show = $state<Show>("declarations");
</script>

<Frame
  position={6}
  title="Policy Connect's share of client declarations by quarter"
  {finding}
  deck={DECK}
  {load}
  what="declarations by quarter"
  height="360px"
  note={NOTE}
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
  {#snippet children(register: Register)}
    <Chart {register} {show} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView
      summary={plural(register.quarters.filter((q) => !q.missing).length, "quarter")}
      caption={words(register)}
    >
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
        {#each register.quarters as q (q.quarter)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(q.quarter)}</td>
            {#if q.missing}
              <td colspan="4" class="text-secondary">not published</td>
            {:else}
              <td>{q.nil ? "nil return" : formatCount(q.policyConnect)}</td>
              <td>{formatCount(q.others)}</td>
              <td>{formatCount(q.total)}</td>
              <td>{formatPercent(q.share)}</td>
            {/if}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
