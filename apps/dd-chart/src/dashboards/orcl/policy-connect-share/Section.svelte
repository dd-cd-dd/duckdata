<script lang="ts">
  // The one firm every count of client rows must set aside, shown apart from the rest: its rows and
  // all other firms' by quarter, as counts or as shares of the quarter. Every figure in the words
  // comes from what the chart draws (words.ts).
  import { formatCount, formatPercent, formatQuarter } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRegister, type Register, type Show } from "./load";
  import { DECK, note, title } from "./words";

  const load = loadRegister();
  /** The register once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Register>();
  void load.then(
    (register) => (read = register),
    () => undefined,
  );
  let show = $state<Show>("rows");
</script>

<Frame
  title={title(read)}
  deck={DECK}
  {load}
  what="client rows by quarter"
  height="360px"
  note={note(read)}
>
  {#snippet controls()}
    <RadioGroup
      label="Show"
      options={[
        { value: "rows", label: "client rows" },
        { value: "share", label: "share of the quarter" },
      ]}
      bind:value={show}
    />
  {/snippet}
  {#snippet children(register: Register)}
    <Chart {register} {show} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView summary="{register.quarters.filter((q) => !q.missing).length} quarters">
      <thead>
        <!-- The long heads are broken by hand, so the firms' names keep a line each. -->
        <tr class="align-bottom">
          <th>Quarter</th>
          <th>Policy Connect</th>
          <th>Its share</th>
          <th>All other firms</th>
          <th>Other firms<br />naming a client</th>
          <th>Largest<br />other list</th>
          <th class="text-left">Whose, as named today</th>
          <th>Client rows</th>
          <th>Firms with<br />a return</th>
          <th>Returns that<br />say nil</th>
        </tr>
      </thead>
      <tbody>
        {#each register.quarters as q (q.quarter)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(q.quarter)}</td>
            {#if q.missing}
              <td colspan="9" class="text-secondary">not published</td>
            {:else}
              <td>{formatCount(q.policyConnect)}</td>
              <td>{formatPercent(q.share)}</td>
              <td>{formatCount(q.others)}</td>
              <td>{formatCount(q.firms)}</td>
              <td>{formatCount(q.largest)}</td>
              <td class="text-left">{q.largestFirms}</td>
              <td>{formatCount(q.total)}</td>
              <td>{formatCount(q.filed)}</td>
              <td>{formatCount(q.nil)}</td>
            {/if}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
