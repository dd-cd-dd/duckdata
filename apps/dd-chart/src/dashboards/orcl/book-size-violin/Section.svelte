<script lang="ts">
  // How long the client lists of one quarter are, firm by firm, on the quarter and the firms of the
  // treemap before it.
  import { SURVIVORSHIP_POINTER } from "../data";
  import { formatCount, formatDay, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadBooks, type Books } from "./load";
</script>

<Frame
  position={4}
  title="Client lists in the latest quarter, by the year each firm registered"
  finding={({ quarter, all, groups }: Books) =>
    `Firms that named clients for ${formatQuarter(quarter)} listed a median of ${formatCount(all.median)}, and ${formatCount(groups.at(-1)?.median ?? 0)} if registered since ${String(groups.at(-1)?.from)}`}
  deck={({ quarter }: Books) =>
    `Each dot is a firm's number of clients for ${formatQuarter(quarter)}, grouped by the year it registered; squares are nil returns.`}
  load={loadBooks()}
  what="returns for the latest quarter"
  height="480px"
  note="The older groups are survivors: {SURVIVORSHIP_POINTER}, so this does not show that lists grow with age."
>
  {#snippet children(books: Books)}
    <Chart {books} />
  {/snippet}
  {#snippet table({ quarter, groups, all }: Books)}
    <TableView
      summary="{plural(all.naming.length + all.nil.length, 'firm')} for {formatQuarter(quarter)}"
      caption={[
        `The firms of chart 3: ${formatCount(all.naming.length)} naming clients (median ${formatCount(all.median)}, middle half ${formatCount(all.q1)} to ${formatCount(all.q3)}) and ${formatCount(all.nil.length)} filing nil.`,
      ]}
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th class="text-left">Group, by year registered</th>
          <th>Registered on</th>
          <th>Clients named, {formatQuarter(quarter)}</th>
        </tr>
      </thead>
      <tbody>
        {#each groups as g (g.from)}
          {#each [...g.naming.toReversed(), ...g.nil] as firm (firm.id)}
            <tr>
              <td>{firm.name}</td>
              <td class="text-left">{g.label}</td>
              <td>{formatDay(firm.registered)}</td>
              <td>{firm.clients === 0 ? "nil" : formatCount(firm.clients)}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
