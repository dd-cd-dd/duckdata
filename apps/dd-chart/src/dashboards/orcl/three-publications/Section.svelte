<script lang="ts">
  // How far the register's three publications of one declaration agree, as an UpSet plot: the
  // picture behind the rule never to add return_clients, client_page_registrants and
  // quarterly_file_clients. Every figure in the words comes from what the chart draws (words.ts).
  import { formatCount, formatQuarter } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { PUBLICATIONS, loadAgreement, type Agreement } from "./load";
  import { brief, causes, counted, deck, note, shareOf, title } from "./words";

  const load = loadAgreement();
  /** The agreement once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Agreement>();
  void load.then(
    (agreement) => (read = agreement),
    () => undefined,
  );
</script>

<Frame
  title={title(read)}
  deck={deck(read)}
  {load}
  what="the three publications"
  height="600px"
  note={note(read)}
>
  {#snippet children(agreement: Agreement)}
    <Chart {agreement} />
  {/snippet}
  {#snippet table(agreement: Agreement)}
    <TableView
      summary="{agreement.differing.length + 1} combinations and {agreement.sets
        .length} publications, {agreement.quarters.length} quarters"
    >
      <thead>
        <tr>
          <th>Publications that have the key</th>
          <th>Keys</th>
          <th>Share</th>
          <th>Register entries</th>
          <th class="text-left">Of its keys</th>
          {#each agreement.quarters as quarter (quarter)}
            <th>{formatQuarter(quarter)}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each [agreement.agreed, ...agreement.differing] as c (c.id)}
          <tr>
            <td>{brief(c.held)}</td>
            <td>{formatCount(c.keys)}</td>
            <td>{shareOf(c.keys, agreement.total)}</td>
            <td>{formatCount(c.entries)}</td>
            <td class="min-w-64 text-left text-secondary">
              {causes(c)
                .map(
                  (cause) =>
                    `${formatCount(cause.keys)}: ${cause.text}${cause.detail === "" ? "" : ` (${cause.detail})`}`,
                )
                .join("; ")}
            </td>
            {#each agreement.quarters as quarter, i (quarter)}
              <td>{formatCount(c.byQuarter[i] ?? 0)}</td>
            {/each}
          </tr>
        {/each}
        <tr class="font-semibold">
          <td>Any of the three</td>
          <td>{formatCount(agreement.total)}</td>
          <td>100%</td>
          <td>{formatCount(agreement.entries)}</td>
          <td></td>
          {#each agreement.quarters as quarter, i (quarter)}
            <td>
              {formatCount(
                [agreement.agreed, ...agreement.differing].reduce(
                  (sum, c) => sum + (c.byQuarter[i] ?? 0),
                  0,
                ),
              )}
            </td>
          {/each}
        </tr>
        {#each agreement.sets as set (set.publication)}
          <tr>
            <td>{PUBLICATIONS[set.publication].label}, in any combination</td>
            <td>{formatCount(set.keys)}</td>
            <td>{shareOf(set.keys, agreement.total)}</td>
            <td></td>
            <td class="text-left text-secondary">
              {formatCount(set.rows)} rows of
              <span class="font-mono text-xs">{PUBLICATIONS[set.publication].table}</span>
            </td>
            {#each agreement.quarters as quarter, i (quarter)}
              <td>
                {formatCount(
                  [agreement.agreed, ...agreement.differing]
                    .filter((c) => c.held[set.publication])
                    .reduce((sum, c) => sum + (c.byQuarter[i] ?? 0), 0),
                )}
              </td>
            {/each}
          </tr>
        {/each}
        <tr class="font-semibold">
          <td>The three tables added, in these {counted(agreement.quarters.length)} quarters</td>
          <td></td>
          <td></td>
          <td></td>
          <td class="text-left">
            {formatCount(agreement.rows)} rows for {formatCount(agreement.total)} keys:
            {(agreement.rows / agreement.total).toFixed(1)} times
          </td>
          <td colspan={agreement.quarters.length}></td>
        </tr>
        <tr>
          <td>The three tables added whole, every quarter</td>
          <td></td>
          <td></td>
          <td></td>
          <td class="text-left text-secondary">
            {formatCount(agreement.whole.rows)} rows for {formatCount(agreement.whole.keys)} keys:
            {(agreement.whole.rows / agreement.whole.keys).toFixed(1)} times
          </td>
          <td colspan={agreement.quarters.length}></td>
        </tr>
      </tbody>
    </TableView>
  {/snippet}
</Frame>
