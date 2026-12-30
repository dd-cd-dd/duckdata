<script lang="ts">
  // The officers table against the clients a firm has named: a list that looks like a measure of a
  // firm's size and is not one. The point is the two empty corners, not a trend.
  import { EARLIEST_CEASED, FIRST_QUARTER, POLICY_CONNECT, quarterYear } from "../data";
  import { formatCount, formatDay, formatQuarter, formatShare, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadOfficersVsClients, type OfficersVsClients } from "./load";

  const load = loadOfficersVsClients();
  // The officers are today's and the register is rewritten in place, so every number in the words
  // around the chart is the lake's and waits for it; a failure is Frame's to show.
  let data = $state.raw<OfficersVsClients>();
  load.then(
    (read) => {
      data = read;
    },
    () => undefined,
  );

  const WORDS = [
    "No",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
  ];
  const title = $derived.by(() => {
    if (data === undefined) return "The officers a firm lists against the clients it has named";
    const { listers, notable } = data;
    return `${WORDS[listers.firms.length] ?? formatCount(listers.firms.length)} ${listers.kind} list ${formatShare(listers.officers, data.officers)} of the register's officers and have declared ${plural(listers.clients, "client name")} between them; ${notable.short}, with ${formatCount(notable.officers)} ${notable.partners === notable.officers ? "partners" : "officers"} listed, has named none`;
  });
  const deck = $derived(
    `Each dot is ${data === undefined ? "a register entry" : `one of the ${formatCount(data.firms.length)} register entries`} with a return: the directors or partners its profile lists today against the distinct client names on all its returns since ${String(quarterYear(FIRST_QUARTER))}; the law asks a firm to list its officers, who are not its lobbyists, so a long list shows a firm's legal form and not how much it lobbies.`,
  );
  /** The note is a prop Frame takes or does not: none until the lake has answered. */
  const noted = $derived.by(() => {
    if (data === undefined) return {};
    const { listers, policyConnect } = data;
    const mistyped = listers.firms.filter((f) => f.group !== "partnership");
    return {
      note: [
        "A nil return says that no communication with a minister or permanent secretary met the legal definition, not that the firm has no clients; registering as a precaution is lawful.",
        `Client names are counted as typed, case and spacing aside, over up to ${formatCount(data.quarters)} quarters, so the count grows with time on the register and counts a respelt client twice.`,
        `Policy Connect runs the secretariats of parliamentary groups and has named ${formatCount(policyConnect.low)} to ${formatCount(policyConnect.high)} clients a quarter since ${formatQuarter(POLICY_CONNECT.from)}, by all appearances the groups' members.`,
        "A list of officers has no date and no identifier of a person, and a ceased entry still shows its last.",
        `The type is what the firm declared${mistyped.length === 0 ? "" : `: ${mistyped.map((f) => `${f.name} is entered as ${/^[aeiou]/i.test(f.declared) ? "an" : "a"} ${f.declared.toLowerCase()}`).join(", ")}`}.`,
        `Firms that left before ${formatDay(EARLIEST_CEASED)} are gone from the register and are not plotted.`,
      ].join(" "),
    };
  });
</script>

<Frame {title} {deck} {load} what="officers and clients by entry" height="508px" {...noted}>
  {#snippet children(data: OfficersVsClients)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: OfficersVsClients)}
    <TableView summary="{data.firms.length} entries, most officers first">
      <thead>
        <tr>
          <th>Entry</th>
          <th class="text-left">Declared type</th>
          <th class="text-left">Status</th>
          <th>Officers listed</th>
          <th>Client names ever</th>
          <th>Quarters with a return</th>
          <th>Nil quarters</th>
        </tr>
      </thead>
      <tbody>
        {#each data.firms as f (f.id)}
          <tr>
            <td>{f.name}</td>
            <td class="text-left">{f.declared}</td>
            <td class="text-left whitespace-nowrap">{f.status}</td>
            <td>{formatCount(f.officers)}</td>
            <td>{formatCount(f.clients)}</td>
            <td>{formatCount(f.quarters)}</td>
            <td>{formatCount(f.nil)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
