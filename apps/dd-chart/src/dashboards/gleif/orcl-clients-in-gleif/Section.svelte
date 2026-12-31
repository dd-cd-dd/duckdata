<script lang="ts">
  // What an LEI adds to a list of typed names: the clients of the UK's consultant lobbyists, matched
  // by name to entities in GLEIF, and the country of the ultimate parent that each entity reports.
  import { countryName } from "../data";
  import { formatCount, formatPercent, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadClients, formatQuarter, type Clients } from "./load";
  import { rowsOf } from "./rows";

  let { position }: { position: number } = $props();

  const load = loadClients();

  /** The three the title names, by LEI: each was named as a client in the last quarters held. */
  const TITLE = [
    { lei: "213800E8KX2VV9YDY362", name: "Gatwick" },
    { lei: "2138003TS48MQKF4BZ29", name: "Sky" },
    { lei: "213800R9N5F2WRMGTR50", name: "Greene King" },
  ] as const;
  /**
   * Why the UK entities without an ultimate parent say they name none, counted on 2026-12-30: the
   * `lei` of the exceptions is 28 MB, too much to read here for one sentence.
   */
  const REASONS =
    "by the first reason each gives, 387 say that no person is known to control them, 337 that the entities controlling them need not consolidate accounts, 110 that natural persons control them, 92 that the parent has no LEI, 26 that something prevents naming it, and 20 give no reason";
  /**
   * A hand reading of client names drawn at random from those a first version of matches.sql left
   * unmatched: those that do have an entity in GLEIF, and those of them it now finds.
   */
  const MISSED = { read: 100, found: 22, since: 6 } as const;
  /**
   * Two owners that GLEIF of 2026-12-30 does not have yet, from the buyers' announcements: Santander UK
   * completed the purchase of TSB on 2026-04-30, EP Group that of Royal Mail's parent in June 2025.
   */
  const BEHIND =
    "GLEIF can be behind: TSB Bank still reports Banco de Sabadell, which sold it to Santander in April 2026, and Royal Mail reports International Distribution Services, which itself names no parent though the Czech EP Group bought it in June 2025";
  /** Two well-known clients that name no ultimate parent, by LEI, for the note. */
  const SILENT = [
    { lei: "549300J5R8AWMHPE7O05", name: "Heathrow Airport" },
    { lei: "529900JSAXHBYN4WOI25", name: "EDF Energy" },
  ] as const;
  /** Vinci SA, the group of Gatwick Airport. */
  const VINCI = "213800WFQ334R8UXUG83";

  const headline = (abroad: number): string =>
    `Gatwick, Sky and Greene King are among ${formatCount(abroad)} UK clients of lobbyists with a parent abroad`;
  const caveat = (
    matched: number,
    names: number,
    unnamed: number,
    silent: readonly string[],
  ): string =>
    `The ${formatCount(unnamed)} that name no ultimate parent${silent.length === 0 ? "" : `, ${listed.format(silent)} among them,`} need not be UK owned. Only ${formatCount(matched)} of ${formatCount(names)} client names were matched, and a brand goes to its UK entity even if the client was the parent.`;
  /** "a", "a and b", "a, b and c". */
  const listed = new Intl.ListFormat("en-GB", { type: "conjunction" });
  // The words as the data of 30 Dec 2026 gives them, until the rows are read.
  let title = $state(headline(142));
  let note = $state(
    caveat(
      1_927,
      6_776,
      972,
      SILENT.map((s) => s.name),
    ),
  );
  load.then(
    (c) => {
      title = TITLE.every((named) => c.abroad.some((t) => t.recent && t.lei === named.lei))
        ? headline(c.abroad.length)
        : `${formatCount(c.abroad.length)} UK clients of lobbyists name an ultimate parent abroad`;
      note = caveat(
        c.matched,
        c.names,
        c.unnamed.length,
        SILENT.filter((s) => c.unnamed.includes(s.lei)).map((s) => s.name),
      );
    },
    () => undefined,
  );

  /** Above the table: how the names were matched and what was left out. Under it: checks and asides. */
  function words(c: Clients): { caption: string[]; detail: string[] } {
    const vinci = c.groups.find((g) => g.lei === VINCI);
    return {
      caption: [
        `The returns give a client's name and no identifier. Names were compared with those in GLEIF, today's, former and trading, ignoring case, punctuation and legal form, and for UK entities also a missing “UK” or “Group”; a UK entity was taken before one abroad. A name that unrelated entities share was left out, as were pairs that read as two organisations. ${formatCount(c.matched)} of ${formatCount(c.names)} names (${formatPercent(c.matched / c.names, 0)}) found ${formatCount(c.entities)} entities, ${formatCount(c.uk)} of them under UK law.`,
        `The ultimate parent is the highest one whose accounts consolidate the entity, as the entity reports it, in records kept up to date at 30 December 2026: not at the time of lobbying. The ${formatCount(c.lapsed)} that name one only in a record since lapsed have no dot. Its country is the one whose law it is under, which is not always where it is run from. Clients are those named on returns from ${formatQuarter(c.first)} to ${formatQuarter(c.last)}.`,
      ],
      detail: [
        `Matched names are on ${formatCount(c.matchedRows)} of the ${formatCount(c.rows)} rows of the returns, a client in a quarter. Of ${String(MISSED.read)} names drawn at random from those a first version left unmatched, ${String(MISSED.found)} do have an entity in GLEIF, mostly short names of large groups, and ${String(MISSED.since)} of them are matched here; so some clients with a parent abroad are missing. The rest are largely charities, trade bodies, parliamentary groups and small firms. Confidence is high where the entity’s legal name today is the client’s, legal form included or in two words or more, and medium for every other match.`,
        `Of the ${formatCount(c.unnamed.length)} UK entities that name no ultimate parent, ${REASONS}. Heathrow Airport and EDF Energy are among the 337. ${BEHIND}.`,
        `${plural(c.groups.length, "group")}, of any country, ${c.groups.length === 1 ? "has" : "have"} two or more entities among the clients.${vinci === undefined ? "" : ` Vinci's are ${listed.format(vinci.clients)}, named by ${plural(vinci.firms, "lobbyist")} over all the years.`}`,
      ],
    };
  }
</script>

<Frame
  kind="mapping"
  {position}
  {title}
  deck="Each dot is a UK entity that a consultant lobbyist has named as a client since 2015, matched by name to GLEIF and placed by the country of its ultimate parent."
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
      summary={`${formatCount(clients.home.length + clients.abroad.length)} UK entities that name an ultimate parent`}
      {...words(clients)}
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
        {#each rowsOf(clients).flatMap((r) => r.dots) as t (t.lei)}
          <tr class="align-top">
            <td class="min-w-44">{t.clients.map((m) => m.client).join("; ")}</td>
            <td class="min-w-44 text-left!">{t.legalName}</td>
            <td class="min-w-36 text-left!">{t.parent.name}</td>
            <td class="text-left! whitespace-nowrap">{countryName(t.parent.country)}</td>
            <td>{formatCount(t.firms)}</td>
            <td class="whitespace-nowrap">{formatQuarter(t.first)}</td>
            <td class="whitespace-nowrap">{formatQuarter(t.last)}</td>
            <td class="text-left! whitespace-nowrap">{t.clients[0].method}</td>
            <td class="text-left!">{t.clients[0].confidence}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
