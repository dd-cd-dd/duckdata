<script lang="ts">
  // What sorts of thing hold an LEI, and how old they are: the page's one chart of legal kind.
  import { formatCount, formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { AS_OF, loadKinds, type Kinds } from "./load";
  import { formatDay, formatShare } from "./words";

  let { position }: { position: number } = $props();

  const load = loadKinds();
  let loaded = $state.raw<Kinds>();
  load.then(
    (kinds) => (loaded = kinds),
    // Frame says so in the chart's place.
    () => undefined,
  );
  /** Measured on the publish of 2026-12-30, and said only until the read is in and says it. */
  const MEASURED = { coop: "1987", fund: "2019", undated: 0.144 } as const;
  /** The year of a kind's median founding date. */
  const year = $derived(
    (id: "coop" | "fund"): string =>
      loaded?.kinds.find((k) => k.id === id)?.median.slice(0, 4) ?? MEASURED[id],
  );
  const undated = $derived(
    loaded === undefined ? MEASURED.undated : loaded.undated / loaded.entities,
  );
</script>

<Frame
  kind="gleif"
  {position}
  title="The typical co-operative with an LEI was founded in {year(
    'coop',
  )}, the typical fund in {year('fund')}"
  deck="Each row is one kind of entity, its bars the share of it founded in each period; time is stretched towards today, and the upright rule marks the median founding year"
  {load}
  what="founding dates by kind of entity"
  height="1040px"
  note="These are the ages of those that hold an LEI, as reported: a town’s date can be its first mention. Days that stand for “unknown” are left out, and {formatPercent(
    undated,
    0,
  )} of entities give no date."
>
  {#snippet children(data: Kinds)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: Kinds)}
    <TableView
      summary="{formatCount(data.kinds.length)} kinds, {formatCount(data.entities)} entities"
      caption={[
        `Entities whose status is ACTIVE on ${formatDay(AS_OF)}. Funds, sole proprietors, branches, international bodies and over half of the public bodies are GLEIF’s own categories; the rest are sorted here by the name of their legal form, and a form that is none of the others is a company. ${formatCount(data.unlisted)} entities with no form, or one not on GLEIF’s list, are not drawn.`,
        "Shares are of the entities with a usable date. A dash before 1800 is a kind with fewer than ten such dates, or companies, whose few are mostly typing errors, a year such as 1018 for 2018.",
      ]}
      detail={[
        `Dates left out: ${formatCount(data.early)} before the year 300, most of them the year 1; ${formatCount(data.late)} after the snapshot; and ${formatCount(data.filler)} on a day that many records give and that stands for “unknown”, among them 1 January 1900, 1 January 1901 and 31 December 2016, and for funds also 10 November and 30 December 2016. A few true dates go with them.`,
        "Some days that many entities share are kept, as they look like the day a register or a law began: 1 July 2017 in India, 15 March 1978 in Finland, 1 January 1971 in Sweden, 27 May 1990 for Polish communes. The entity itself may be older.",
        "German and Austrian parishes share a legal form with towns and are counted under public bodies. A branch’s date may be its head office’s.",
      ]}
    >
      <thead>
        <tr>
          <th>Kind</th>
          <th>Entities</th>
          <th>With a usable date</th>
          <th>Median founding date</th>
          <th>Before 1800</th>
          <th>Over 100 years old</th>
          <th>Under 10 years old</th>
          <th class="text-left">The example, and its date</th>
        </tr>
      </thead>
      <tbody>
        {#each data.kinds as k (k.id)}
          <tr>
            <td>{k.label}</td>
            <td>{formatCount(k.entities)}</td>
            <td>{formatCount(k.used)}</td>
            <td>{formatDay(k.median)}</td>
            <td>{k.old === undefined ? "–" : formatCount(k.old.entities)}</td>
            <td>{formatShare(k.over100, k.used)}</td>
            <td>{formatShare(k.under10, k.used)}</td>
            <td class="text-left"
              >{k.example === undefined
                ? "–"
                : `${k.example.name}, ${formatDay(k.example.day)}`}</td
            >
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
