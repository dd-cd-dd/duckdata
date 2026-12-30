<script lang="ts">
  // The officers table against the clients a firm names: a list that looks like a measure of a
  // firm's size. Among most firms a longer list goes with slightly more clients; the firms with the
  // longest lists of all name almost none.
  import { LATEST_FOUR } from "../data";
  import { formatCount, formatPercent, formatQuarters, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FEW, MANY, loadOfficersVsClients, type OfficersVsClients } from "./load";

  const load = loadOfficersVsClients();
  // The lists of officers are today's and the register is rewritten in place, so the firm the title
  // names is the data's and waits for it; a failure is Frame's to show.
  let data = $state.raw<OfficersVsClients>();
  load.then(
    (read) => {
      data = read;
    },
    () => undefined,
  );

  const period = formatQuarters(LATEST_FOUR[0], LATEST_FOUR[3]);
  const title = $derived.by(() => {
    const lead = `Firms with ${String(MANY)} or more ${data === undefined || data.boxed.partners ? "partners" : "officers"} barely name clients`;
    const notable = data?.notable;
    return notable === undefined
      ? lead
      : `${lead}: ${notable.short} lists ${formatCount(notable.officers)} and has never named one`;
  });
  const deck = `Each mark is a firm: the directors or partners it lists today against the client names on its last four returns, ${period}, with the median for each band of officers.`;
  const note = `An officer is a director or partner the firm lists today, not a lobbyist: a long list shows a legal form. Below ${String(MANY)} officers, firms that list more name slightly more clients, and are also older.`;

  /** A number to one decimal place at most: "3.3", "4.5", "8". */
  const oneDecimal = (v: number): string => formatCount(Math.round(v * 10) / 10);
  /**
   * Above the table: who is drawn, and what the dashed box holds (a phone has no room to say it on
   * the chart). Under it: the line's medians, the correlations and the box's returns of all years.
   */
  const words = (d: OfficersVsClients): { caption: string[]; detail: string[] } => ({
    caption: [
      `The ${plural(d.firms.length, "firm")} are those with a return for ${period}; ${formatCount(d.allFour)} have all four, and ${formatCount(d.noOfficer)} list no officer. A client name is counted once for a firm, as typed. The ${formatCount(d.none.firms)} firms drawn as squares named no client: every return they filed for those quarters is nil, and ${formatCount(d.none.allFour)} of them filed all four.`,
      `The dashed box holds the ${formatCount(d.boxed.firms.length)} firms listing ${String(MANY)} or more officers${d.boxed.partners ? ", whose officers are all entered as partners" : ""}: ${formatCount(d.boxed.officers)} of the ${formatCount(d.officers)} officers (${formatPercent(d.boxed.officers / d.officers)}) and ${plural(d.boxed.names, "client name")}${d.boxed.top === undefined || d.boxed.top.names === 0 ? "" : `, ${formatCount(d.boxed.top.names)} of them ${d.boxed.top.short}'s`}; ${formatCount(d.boxed.none)} of the ${formatCount(d.boxed.firms.length)} named no client.`,
    ],
    detail: [
      `The line is the median number of client names in each band of officers: ${d.bands.map((b) => `${oneDecimal(b.median)} for the ${plural(b.firms, "firm")} listing ${b.label}`).join(", ")}. It is dashed where a band has under ${String(FEW)} firms.`,
      `The rank correlation of the two counts is ${d.correlation.all.toFixed(2)} over all ${formatCount(d.firms.length)} firms and ${d.correlation.under.toFixed(2)} for the ${formatCount(d.correlation.firms)} listing under ${String(MANY)} officers. The median firm listing one officer registered ${oneDecimal(d.years.one)} years before the register was read; the median firm listing four or more, ${oneDecimal(d.years.fourOrMore)} years.`,
      `Over all years the firms in the box filed ${plural(d.filed.boxed.returns, "return")}, ${formatCount(d.filed.boxed.nil)} of them nil (${formatPercent(d.filed.boxed.nil / d.filed.boxed.returns)}), against ${formatCount(d.filed.rest.nil)} of ${formatCount(d.filed.rest.returns)} (${formatPercent(d.filed.rest.nil / d.filed.rest.returns)}) for every other firm in the data.`,
    ],
  });
</script>

<Frame
  kind="notable"
  position={9}
  {title}
  {deck}
  {load}
  what="officers and client names by firm"
  height="480px"
  {note}
>
  {#snippet children(data: OfficersVsClients)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: OfficersVsClients)}
    <TableView
      summary="{formatCount(data.firms.length)} firms, most officers first"
      {...words(data)}
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th>Officers listed today</th>
          <th>Client names, last four returns</th>
          <th>Returns, all years</th>
          <th>Of them nil</th>
          <th class="text-left">Type as declared</th>
        </tr>
      </thead>
      <tbody>
        {#each data.firms as f (f.id)}
          <tr>
            <td>{f.name}</td>
            <td>{formatCount(f.officers)}</td>
            <td>{formatCount(f.names)}</td>
            <td>{formatCount(f.returns)}</td>
            <td>{formatCount(f.nil)}</td>
            <td class="text-left">{f.type}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
