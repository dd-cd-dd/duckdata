<script lang="ts">
  // When LEIs were issued and what is left of each wave. The dates of the rules are typed in (RULES
  // and NOTES of load.ts); every count and share in the words comes from what the chart draws.
  import { formatCount, formatDay, formatPercent, formatPercentWhole } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { LARGE, MIFID, formatQuarter, loadGrowth, type Growth } from "./load";

  let { position }: { position: number } = $props();

  /** The rule is named while the busiest quarter is still the last before MiFID II. */
  const title = (model?: Growth): string => {
    if (model === undefined) return "When LEIs were issued, and how many are current today";
    const { peak } = model.world;
    const before = Math.floor(MIFID.at) === peak.quarter + 1;
    return `${formatCount(peak.issued)} LEIs were issued in ${before ? "the quarter before the EU's MiFID II rules" : formatQuarter(peak.quarter)}; ${formatPercentWhole(peak.current / peak.issued)} are current today`;
  };
  const deck = `LEIs issued each quarter, by status today: the world, then jurisdictions with over ${formatCount(LARGE)} in order of busiest quarter, each on its own scale`;
  const note = (model?: Growth): string =>
    `Status is as of ${model === undefined ? "the latest files" : formatDay(model.asOf)}, not a history. Few LEIs issued in the last year are due for renewal yet, so nearly all are current.`;
</script>

<Frame {position} {title} {deck} load={loadGrowth()} what="LEIs by quarter" height="845px" {note}>
  {#snippet children(model: Growth)}
    <Chart {model} />
  {/snippet}
  {#snippet table(model: Growth)}
    {@const shown = model.countries.reduce((sum, { total }) => sum + total.issued, 0)}
    <TableView
      summary="the world and {formatCount(model.countries.length)} jurisdictions"
      caption="Current includes the few LEIs pending transfer or archival; Ended is retired, duplicate or annulled. Jurisdictions with no row of their own have {formatPercentWhole(
        1 - shown / model.world.total.issued,
      )} of the world's LEIs. Quarters are in UTC. The dates of the rules are typed in; the data does not say why an LEI was issued. Older LEIs have had more renewals to miss, so shares compare best within one quarter."
    >
      <thead>
        <tr>
          <th>Jurisdiction</th>
          <th>LEIs</th>
          <th>Current</th>
          <th>Lapsed</th>
          <th>Ended</th>
          <th>Current, of those before {model.undue}</th>
          <th>Busiest quarter</th>
          <th>Issued in it</th>
          <th>Of those, current</th>
          <th>Of those, lapsed</th>
        </tr>
      </thead>
      <tbody>
        {#each [model.world, ...model.countries] as row (row.country)}
          <tr>
            <td class="whitespace-nowrap">{row.name}</td>
            <td>{formatCount(row.total.issued)}</td>
            <td>{formatCount(row.total.current)}</td>
            <td>{formatCount(row.total.lapsed)}</td>
            <td>{formatCount(row.total.ended)}</td>
            <td>{formatPercent(row.due.current / row.due.issued)}</td>
            <td>{formatQuarter(row.peak.quarter)}</td>
            <td>{formatCount(row.peak.issued)}</td>
            <td>{formatPercent(row.peak.current / row.peak.issued)}</td>
            <td>{formatPercent(row.peak.lapsed / row.peak.issued)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
