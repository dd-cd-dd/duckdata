<script lang="ts">
  // What the data holds, as a graph: how often each predicate is stated. Under it, in the knowledge
  // base's own words, whom the data covers. The counts are committed (counts.csv), so nothing is read
  // from the lake.
  import { formatCount, formatPercentWhole, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { COVERAGE, SOURCE } from "./coverage";
  import { CLASSES, LARGE, PREDICATES, type Predicate, type Term } from "./load";

  let { position }: { position: number } = $props();

  const sum = (terms: readonly Term[], of: "entity" | "owner" | "total"): number =>
    terms.reduce((n, t) => n + t[of], 0);
  /** "140 million". */
  const formatMillions = (n: number): string => `${formatCount(Math.round(n / 1e6))} million`;
  const all = sum(PREDICATES, "total");
  const owner = sum(PREDICATES, "owner");
  const reasons = sum(
    PREDICATES.filter((p) => p.term.startsWith("gleif-repex:")),
    "owner",
  );
  const both = PREDICATES.filter((p) => p.entity > 0 && p.owner > 0).length;
  const types = sum(CLASSES, "total");

  const title = `${formatPercentWhole(1 - owner / all)} of GLEIF's ${formatMillions(all)} statements say who an entity is, ${formatPercentWhole(owner / all)} who owns whom`;
  const note = `A statement is one fact, such as an entity's legal name; the data as a graph is our mapping to GLEIF's ontology. Left out are ${formatMillions(types)} statements of rdf:type, which say only what kind of thing each is: the table counts them.`;
  const caption = [
    "SPARQL counts of the publish of 30 December 2026, with the mapping gleif.ttl of the knowledge base; a statement made twice counts once. The prefixes are those of the knowledge base's page on querying GLEIF as RDF; dd: is our own.",
    `${formatPercentWhole(reasons / owner)} of the statements on who owns whom are of an entity that names no parent, and why, mostly twice for each: for a direct parent and for an ultimate one. ${plural(both, "predicate is", "predicates are")} of both: a relationship has a record with a status, issuer and dates, as an LEI has, and is checked against documents, as an event is.`,
  ];
  const parts: readonly { readonly of: string; readonly rows: readonly Predicate[] }[] = [
    { of: "Stated a million times or more", rows: PREDICATES.filter((p) => p.total >= LARGE) },
    { of: "Stated fewer than a million times", rows: PREDICATES.filter((p) => p.total < LARGE) },
  ];
</script>

{#snippet counts({ entity, owner: tie, total }: Term)}
  <td>{formatCount(entity)}</td>
  <td>{formatCount(tie)}</td>
  <td>{formatCount(total)}</td>
{/snippet}

<Frame
  kind="gleif"
  {position}
  {title}
  deck="Each bar is one RDF predicate, a kind of statement the data makes, and as long as the number of times it is made; the two halves have different scales."
  load={Promise.resolve(PREDICATES)}
  what="counts of predicates"
  height="796px"
  {note}
>
  {#snippet children(predicates: readonly Predicate[])}
    <Chart {predicates} />
  {/snippet}
  {#snippet table()}
    <aside class="max-w-4xl border-l-2 border-axis py-0.5 pl-3 text-sm">
      <p class="font-semibold">
        Who is covered, from <a class="underline" href={SOURCE}>the knowledge base</a>
      </p>
      <blockquote class="mt-1 space-y-2" cite={SOURCE}>
        {#each COVERAGE as paragraph, i (i)}
          <p>
            {#each paragraph as span, j (j)}{#if span.kind === "link"}<a
                  class="underline"
                  href={span.href}>{span.text}</a
                >{:else if span.kind === "bold"}<strong class="font-semibold">{span.text}</strong
                >{:else if span.kind === "code"}<code>{span.text}</code
                >{:else}{span.text}{/if}{/each}
          </p>
        {/each}
      </blockquote>
    </aside>
    <TableView
      summary="{formatCount(PREDICATES.length)} predicates, {formatCount(CLASSES.length)} classes"
      {caption}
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
      {#each parts as { of, rows } (of)}
        <tbody>
          <tr><th colspan="5" scope="rowgroup" class="pt-3!">{of}</th></tr>
          {#each rows as p (p.term)}
            <tr>
              <td class="min-w-40">{p.name}</td>
              <td class="text-left!">{p.term}</td>
              {@render counts(p)}
            </tr>
          {/each}
        </tbody>
      {/each}
      <tbody>
        <tr><th colspan="5" scope="rowgroup" class="pt-3!">Not drawn: rdf:type, by class</th></tr>
        {#each CLASSES as c (c.term)}
          <tr>
            <td>Is of the class</td>
            <td class="text-left!">{c.term}</td>
            {@render counts(c)}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
