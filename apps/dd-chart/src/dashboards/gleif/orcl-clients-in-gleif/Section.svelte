<script lang="ts">
  // What an LEI adds to a list of typed names: the clients of the UK's consultant lobbyists, matched
  // by name to entities in GLEIF, and the country of the ultimate parent that each entity reports.
  import { countryName } from "../data";
  import { formatCount, formatDay, listed } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadClients, formatQuarter, type Clients } from "./load";

  let { position }: { position: number } = $props();

  const load = loadClients();

  /** Two well-known clients that name no ultimate parent, by LEI, for the note. */
  const SILENT = [
    { lei: "549300J5R8AWMHPE7O05", name: "Heathrow Airport" },
    { lei: "529900JSAXHBYN4WOI25", name: "EDF Energy" },
  ] as const;

  /** It names the best-known client of each of the three countries abroad with most. */
  const title = (c?: Clients): string =>
    c === undefined
      ? "UK clients of lobbyists, by the country of their ultimate parent"
      : `${listed(c.rows.slice(1, 4).flatMap((r) => r.labels.slice(0, 1).map((l) => l.client)))} are among ${formatCount(c.abroad)} UK clients of lobbyists with a parent abroad`;
  const note = (c?: Clients): string => {
    if (c === undefined)
      return "Those that name no ultimate parent need not be UK owned. Not every client name was matched.";
    const silent = SILENT.filter((s) => c.unnamed.includes(s.lei)).map((s) => s.name);
    return `The ${formatCount(c.unnamed.length)} that name no ultimate parent${silent.length === 0 ? "" : `, ${listed(silent)} among them,`} need not be UK owned. Only ${formatCount(c.matched)} of ${formatCount(c.names)} client names were matched.`;
  };
</script>

<Frame
  {position}
  {title}
  deck="Each dot is a UK entity named as a lobbyist's client, matched by name to GLEIF and placed by the law its ultimate parent is under."
  {load}
  what="lobbyists' clients in GLEIF"
  height="clamp(540px, calc((670px - 100vw) * 1000), 1110px)"
  {note}
>
  {#snippet children(clients: Clients)}
    <Chart {clients} />
  {/snippet}
  {#snippet table(clients: Clients)}
    <TableView
      summary={`${formatCount(clients.home + clients.abroad)} UK entities that name an ultimate parent`}
      caption={[
        "The returns give a client's name and no identifier. Names were compared with those in GLEIF, today's, former and trading, ignoring case, punctuation and legal form. A name that a parent and its UK entity share goes to the UK entity, and one that unrelated entities share was left out.",
        `The ultimate parent is the highest one whose accounts consolidate the entity, as it reports it on ${formatDay(clients.asOf)}, not at the time of lobbying. The ${formatCount(clients.lapsed)} that name one only in a lapsed record have no dot. The law a parent is under is not always that of the country it is run from. Clients are those named on returns from ${formatQuarter(clients.first)} to ${formatQuarter(clients.last)}.`,
      ]}
      detail={[
        "Some clients with a parent abroad are missing, mostly short names of large groups. A parent can be out of date: in December 2026 TSB still named Banco de Sabadell, which had sold it in April. Confidence is high where the entity's legal name today is the client's, legal form included or in two words or more, else medium.",
      ]}
    >
      <thead>
        <tr>
          <th>Client, as named on returns</th>
          <th class="text-left!">Entity in GLEIF</th>
          <th class="text-left!">Ultimate parent</th>
          <th class="text-left!">Parent under the law of</th>
          <th>Lobbyists</th>
          <th>First named</th>
          <th>Last named</th>
          <th class="text-left!">Matched by</th>
          <th class="text-left!">Confidence</th>
        </tr>
      </thead>
      <tbody>
        {#each clients.rows.flatMap((r) => r.dots) as t (t.lei)}
          <tr class="align-top">
            <td class="min-w-44">{t.clients.join("; ")}</td>
            <td class="min-w-44 text-left!">{t.legalName}</td>
            <td class="min-w-36 text-left!">{t.parent.name}</td>
            <td class="text-left! whitespace-nowrap">{countryName(t.parent.country)}</td>
            <td>{formatCount(t.firms)}</td>
            <td class="whitespace-nowrap">{formatQuarter(t.first)}</td>
            <td class="whitespace-nowrap">{formatQuarter(t.last)}</td>
            <td class="text-left! whitespace-nowrap">{t.method}</td>
            <td class="text-left!">{t.confidence}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
