<script lang="ts">
  // The officers table against the clients a firm names: a list that looks like a measure of a
  // firm's size, yet most of the firms with the longest lists name no client.
  import { formatCount, formatDay, formatPercentWhole, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MANY, loadOfficersVsClients, type Firm, type OfficersVsClients } from "./load";

  const load = loadOfficersVsClients();
  const silent = (firms: readonly Firm[]): number => firms.filter((f) => f.names === 0).length;
  const finding = ({ boxed, partners, notable }: OfficersVsClients): string =>
    `${formatCount(silent(boxed))} of the ${plural(boxed.length, "firm")} with ${String(MANY)} or more ${partners ? "partners" : "officers"} named no client in the last four quarters${notable === undefined ? "" : `: ${notable.short} lists ${formatCount(notable.officers)} and has never named one`}`;

  /** Who is drawn, and what the dashed box holds. */
  const caption = ({ firms, boxed, officers, period }: OfficersVsClients): string[] => {
    const inside = boxed.reduce((sum, f) => sum + f.officers, 0);
    const top = boxed.toSorted((a, b) => b.names - a.names)[0];
    return [
      `The ${plural(firms.length, "firm")} are those with a return for ${period}: ${formatCount(firms.filter((f) => f.quarters === 4).length)} have one for all four quarters, ${formatCount(silent(firms))} filed only nil returns, and ${formatCount(firms.filter((f) => f.left).length)} have left the register. A client name is counted once for a firm, as typed.`,
      `The ${plural(boxed.length, "firm")} in the dashed box list ${formatCount(inside)} of the register's ${formatCount(officers)} officers (${formatPercentWhole(inside / officers)}) and named ${plural(
        boxed.reduce((sum, f) => sum + f.names, 0),
        "client",
      )}${top === undefined || top.names === 0 ? "" : `, ${formatCount(top.names)} of them on ${top.short}'s returns`}.`,
    ];
  };
</script>

<Frame
  position={9}
  title="The officers a firm lists against the clients it names"
  {finding}
  deck={({ period }: OfficersVsClients) =>
    `Each mark is a firm: the directors or partners it lists against the client names on its returns for ${period}, with the median for each band of officers.`}
  {load}
  what="officers and client names by firm"
  height="480px"
  note="An officer is a director or partner, not a lobbyist: a long list usually means a partnership."
>
  {#snippet children(data: OfficersVsClients)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: OfficersVsClients)}
    <TableView
      summary="{formatCount(data.firms.length)} firms, most officers first"
      caption={caption(data)}
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th>Officers listed</th>
          <th>Client names, last four quarters</th>
          <th>Quarters with a return, of four</th>
          <th>Returns, all years</th>
          <th>Of them nil</th>
          <th class="text-left">Type as declared</th>
          <th>Left the register</th>
        </tr>
      </thead>
      <tbody>
        {#each data.firms as f (f.id)}
          <tr>
            <td>{f.name}</td>
            <td>{formatCount(f.officers)}</td>
            <td>{formatCount(f.names)}</td>
            <td>{f.quarters}</td>
            <td>{formatCount(f.returns)}</td>
            <td>{formatCount(f.nil)}</td>
            <td class="text-left">{f.type}</td>
            <td>{f.left && f.ceased !== undefined ? formatDay(f.ceased) : ""}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
