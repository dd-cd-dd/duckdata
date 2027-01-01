<script lang="ts">
  // What the data holds, as a graph: how often each predicate is stated. The counts are committed
  // (counts.csv), so nothing is read from the lake.
  import { formatCount, formatDay, formatPercentWhole } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { CLASSES, COUNTED, PARTS, PREDICATES, type Statement } from "./load";

  let { position }: { position: number } = $props();

  const sum = (rows: readonly Statement[], of: "owner" | "total"): number =>
    rows.reduce((n, s) => n + s[of], 0);
  /** "140 million". */
  const formatMillions = (n: number): string => `${formatCount(Math.round(n / 1e6))} million`;
  const all = sum(PREDICATES, "total");
  const owner = sum(PREDICATES, "owner") / all;
  const title = `${formatPercentWhole(1 - owner)} of GLEIF's ${formatMillions(all)} statements say who an entity is, ${formatPercentWhole(owner)} who owns whom`;
  const note = `Counted in GLEIF's files of ${formatDay(COUNTED)}. A statement is one fact, such as an entity's legal name. ${formatMillions(sum(CLASSES, "total"))} statements of rdf:type, which say what kind of thing each is, are in the table only.`;
</script>

<Frame
  {position}
  {title}
  deck="Each bar is one kind of statement (an RDF predicate), as long as the number of times it is made."
  load={Promise.resolve()}
  what="counts of predicates"
  height="780px"
  {note}
>
  <Chart />
  {#snippet table()}
    <p class="text-sm">
      This is a register of those who applied for an LEI, not a census of companies:
      <a
        class="underline"
        href="https://docs.mallard.fish/knowledge-base/gleif/golden_copy/#coverage"
        >who is covered</a
      >.
    </p>
    <TableView
      summary="{formatCount(PREDICATES.length)} predicates, {formatCount(CLASSES.length)} classes"
      caption={[
        "SPARQL counts, with our mapping of the data to GLEIF's ontology (gleif.ttl in the knowledge base); a statement made twice counts once. The prefixes are those of the knowledge base's page on querying GLEIF as RDF; dd: is our own.",
        "Most statements on who owns whom are of an entity that names no parent, and why. Some predicates are of both: a relationship has a record with a status, issuer and dates, as an LEI has, and is checked against documents, as an event is.",
      ]}
    >
      <thead>
        <tr>
          <th>Statement</th>
          <th class="text-left!">Predicate</th>
          <th>Who is who</th>
          <th>Who owns whom</th>
          <th>Together</th>
        </tr>
      </thead>
      {#each [...PARTS, { title: "Not drawn: rdf:type, by class", rows: CLASSES }] as { title, rows } (title)}
        <tbody>
          <tr><th colspan="5" scope="rowgroup" class="pt-3!">{title}</th></tr>
          {#each rows as s (s.term)}
            <tr>
              <td class="min-w-40">{s.name}</td>
              <td class="text-left!">{s.term}</td>
              <td>{formatCount(s.entity)}</td>
              <td>{formatCount(s.owner)}</td>
              <td>{formatCount(s.total)}</td>
            </tr>
          {/each}
        </tbody>
      {/each}
    </TableView>
  {/snippet}
</Frame>
