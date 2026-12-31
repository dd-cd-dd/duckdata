<script lang="ts">
  import { countryName } from "../data";
  import { formatCount, formatPercent, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadOwnership, SHOWN, type Lead, type Ownership } from "./load";
  import { groupsOf, listed, place } from "./words";

  let { position }: { position: number } = $props();

  const load = loadOwnership();
  /** The title on the publish of 2026-12-30, until the data is in. */
  const STATED =
    "US groups are the most common foreign owner in 15 of 24 countries, German groups in 6";
  /**
   * Bermuda's ties across a border, those whose parent has its headquarters (address HQL) outside
   * Bermuda, and those of its largest group, Aegon Ltd. (O4QK7KMMK83ITNTHUG69). Counted on the
   * publish of 2026-12-30: the addresses' lei is 30 MB, too much to read here for one figure.
   */
  const BERMUDA = { ties: 841, elsewhere: 436, aegon: 294 } as const;
  /** With the ties of lapsed records added, on the same countries, counted on 2026-12-30. */
  const WITH_LAPSED = { crossing: 53_899, us: 15, german: 5 } as const;
  /** A country's first two owners closer than this are named as near ties. */
  const NEAR = 0.05;

  let read = $state.raw<Ownership>();
  load.then(
    (ownership) => {
      read = ownership;
    },
    () => undefined,
  );
  let view = $state<"entities" | "share">("entities");

  const title = $derived.by(() => {
    if (read === undefined) return STATED;
    const [first, second] = read.leads;
    return first === undefined || second === undefined
      ? `Whose groups own entities in ${String(SHOWN)} countries`
      : `${groupsOf(first.owner)} are the most common foreign owner in ${String(first.hosts.length)} of ${String(SHOWN)} countries, ${groupsOf(second.owner)} in ${String(second.hosts.length)}`;
  });
  const deck = $derived(
    view === "entities"
      ? `Each cell counts entities under one country's law whose ultimate parent is under another's, among the ${String(SHOWN)} countries with most such ties; a frame marks each column's largest.`
      : `Each cell is the share of a country's foreign-owned entities with an ultimate parent under another's law, among the ${String(SHOWN)} with most such ties; a frame marks each column's largest.`,
  );
  const note = `Only entities that hold an LEI and name a parent are seen, so a column's total also reflects who must hold one. A parent's country is the law it is formed under: ${formatPercent(BERMUDA.elsewhere / BERMUDA.ties, 0)} of Bermuda's ties lead to groups headquartered elsewhere.`;

  /** "US groups in 17, German groups in 5 and UK groups in 1". */
  const led = (leads: readonly Lead[]): string =>
    listed(leads.map((l) => `${groupsOf(l.owner)} in ${String(l.hosts.length)}`));

  /** What the table says around its rows: the method above it, the checks on the title under it. */
  const words = (o: Ownership): { caption: string[]; detail: string[] } => {
    const near = o.countries.flatMap((c) => {
      const [a, b] = c.owners;
      return a !== undefined && b !== undefined && b.entities > a.entities * (1 - NEAR)
        ? [
            `${place(c.code)} (${groupsOf(a.owner)} ${formatCount(a.entities)}, ${groupsOf(b.owner)} ${formatCount(b.entities)})`,
          ]
        : [];
    });
    const india = o.pair("US", "IN");
    return {
      caption: [
        `An owner is the ultimate parent an entity reports: the highest one whose accounts consolidate it. ${formatCount(o.ties)} entities name one in a tie that is active and kept up; ${formatCount(o.crossing)} of the ties (${formatPercent(o.crossing / o.ties)}) cross a border, over ${formatCount(o.pairs)} pairs of countries. A parent without an LEI, or withheld, is not seen.`,
        `The ${String(SHOWN)} countries are those with most ties across a border, owned and hosted together, and hold both ends of ${formatCount(o.inside)}. Those whose groups own most abroad come first. The totals and the first owner here are over all countries, not only these.`,
      ],
      detail: [
        `By entities, the leading foreign owners are ${led(o.leads)}. Counting groups instead of entities: ${led(o.leadsByGroups)}. Leaving out the largest group of every pair: ${led(o.leadsWithoutLargest)}. With the ties of lapsed records added there are ${formatCount(WITH_LAPSED.crossing)} across a border, and US groups lead in ${String(WITH_LAPSED.us)} and German groups in ${String(WITH_LAPSED.german)}.`,
        ...(near.length === 0
          ? []
          : [`The first two owners are within ${formatPercent(NEAR, 0)} in ${listed(near)}.`]),
        `US groups own ${formatCount(india.entities)} entities in India, from ${plural(india.groups, "group")}. One group can also make a cell: Aegon Ltd., under Bermuda law, owns ${formatCount(BERMUDA.aegon)} of the ${formatCount(BERMUDA.ties)} that Bermuda groups have abroad. The tooltip gives each cell's largest group.`,
      ],
    };
  };
</script>

<Frame
  kind="gleif"
  {position}
  {title}
  {deck}
  {load}
  what="ultimate parents by country"
  height="clamp(626px, calc((100vw - 690px) * 1000), 812px)"
  {note}
>
  {#snippet controls()}
    <RadioGroup
      label="Cells show"
      bind:value={view}
      options={[
        { value: "entities", label: "Entities" },
        { value: "share", label: "Share of the country's foreign-owned" },
      ]}
    />
  {/snippet}
  {#snippet children(ownership: Ownership)}
    <Chart {ownership} {view} />
  {/snippet}
  {#snippet table(ownership: Ownership)}
    <TableView
      summary={plural(ownership.countries.length, "country", "countries")}
      {...words(ownership)}
    >
      <thead>
        <tr>
          <th>Country</th>
          <th>Owned abroad</th>
          <th>In countries</th>
          <th>Foreign-owned</th>
          <th>From countries</th>
          <th class="text-left">Most common foreign owner</th>
          <th>Its entities</th>
          <th>Its groups</th>
          <th>Its share</th>
        </tr>
      </thead>
      <tbody>
        {#each ownership.countries as c (c.code)}
          {@const lead = c.owners[0]}
          <tr>
            <td class="whitespace-nowrap">{countryName(c.code)}</td>
            <td>{formatCount(c.owned)}</td>
            <td>{formatCount(c.ownedIn)}</td>
            <td>{formatCount(c.hosted)}</td>
            <td>{formatCount(c.ownersFrom)}</td>
            <td class="text-left whitespace-nowrap"
              >{lead === undefined ? "None" : countryName(lead.owner)}</td
            >
            <td>{formatCount(lead?.entities ?? 0)}</td>
            <td>{formatCount(lead?.groups ?? 0)}</td>
            <td>{formatPercent((lead?.entities ?? 0) / Math.max(1, c.hosted))}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
