<script lang="ts">
  // Chart 6: the page's time series by quarter, and the one firm every count of client names must
  // set apart. Policy Connect's declarations and all other firms', as counts or as shares of the
  // quarter. Every figure in the words comes from what the chart draws (words.ts).
  import { formatCount, formatPercent, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRegister, type Register, type Show } from "./load";
  import { DECK, NOTE, UNREAD, title, words } from "./words";

  const load = loadRegister();
  /**
   * The register once read, for the title. `Frame` reports a failure; here it only takes the
   * figures out of the title, so no finding stands over a chart that is not there.
   */
  let read = $state.raw<Register>();
  let failed = $state(false);
  load.then(
    (register) => {
      read = register;
    },
    () => {
      failed = true;
    },
  );
  let show = $state<Show>("declarations");
</script>

<Frame
  kind="notable"
  position={6}
  title={failed ? UNREAD : title(read)}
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
      {...words(register)}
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
