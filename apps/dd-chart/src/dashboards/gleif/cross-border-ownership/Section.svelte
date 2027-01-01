<script lang="ts">
  import { countryName } from "../data";
  import { formatCount, formatPercent, listed, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadOwnership, SHOWN, type Lead, type Ownership } from "./load";
  import { groupsOf, place } from "./words";

  let { position }: { position: number } = $props();

  const load = loadOwnership();
  /** A country's first two owners closer than this are named as near ties. */
  const NEAR = 0.05;

  let view = $state<"entities" | "share">("entities");

  const title = (o?: Ownership): string => {
    const [first, second] = o?.leads ?? [];
    return first === undefined || second === undefined
      ? `Whose groups own entities in ${String(SHOWN)} countries`
      : `${groupsOf(first.owner)} are the most common foreign owner in ${String(first.hosts.length)} of ${String(SHOWN)} countries, ${groupsOf(second.owner)} in ${String(second.hosts.length)}`;
  };
  const deck = $derived(
    view === "entities"
      ? `Each cell counts entities in one country (column) whose ultimate parent is in another (row), for the ${String(SHOWN)} countries with most such entities.`
      : "Each cell is the percentage of a country's foreign-owned entities (column) whose ultimate parent is in the row's country.",
  );

  /** "US groups in 17, German groups in 5 and UK groups in 1". */
  const led = (leads: readonly Lead[]): string =>
    listed(leads.map((l) => `${groupsOf(l.owner)} in ${String(l.hosts.length)}`));

  /** The checks on the title, under the table. */
  const checks = (o: Ownership): string[] => {
    const near = o.countries.flatMap((c) => {
      const [a, b] = c.owners;
      return a !== undefined && b !== undefined && b.entities > a.entities * (1 - NEAR)
        ? [
            `${place(c.code)} (${groupsOf(a.owner)} ${formatCount(a.entities)}, ${groupsOf(b.owner)} ${formatCount(b.entities)})`,
          ]
        : [];
    });
    return [
      `By entities, the leading foreign owners are ${led(o.leads)}. Counting groups instead of entities: ${led(o.leadsByGroups)}.`,
      ...(near.length === 0
        ? []
        : [`The first two owners are within ${formatPercent(NEAR, 0)} in ${listed(near)}.`]),
    ];
  };
</script>

<Frame
  {position}
  {title}
  {deck}
  {load}
  what="ultimate parents by country"
  height="clamp(626px, calc((100vw - 690px) * 1000), 812px)"
  note="Only entities that hold an LEI and name a parent are seen, so a column's total also reflects who must hold one. A country is the one whose law an entity or parent is formed under, not where it is headquartered."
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
      caption={[
        `An owner is the ultimate parent an entity reports: the highest one whose accounts consolidate it. ${formatCount(ownership.ties)} entities name one in a tie that is active and kept up; ${formatCount(ownership.crossing)} of the ties (${formatPercent(ownership.crossing / ownership.ties)}) cross a border. A parent without an LEI, or withheld, is not seen.`,
        `The ${String(SHOWN)} countries are those with most ties across a border, owned and hosted together, and hold both ends of ${formatCount(ownership.inside)}. Those whose groups own most abroad come first. The totals and the first owner here are over all countries, not only these.`,
      ]}
      detail={checks(ownership)}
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
            <td>{formatCount(c.hosts.length)}</td>
            <td>{formatCount(c.hosted)}</td>
            <td>{formatCount(c.owners.length)}</td>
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
