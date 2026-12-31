<script lang="ts">
  import { formatPercent } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { kept, loadInsurance, MEASURES, share, type Insurance, type Tax } from "./load";

  const load = loadInsurance();
  const covered = (t: Tax) => `${formatPercent(share(t), 1)} in ${String(t.year)}`;
  const deck = (data?: Insurance) =>
    `The tax applies only to each worker's pay up to a state's yearly limit${data ? `: ${covered(data.us.first)} and ${covered(data.us.last)} of all US private pay` : ""}.`;
</script>

<Section
  title="In many states the unemployment-insurance tax now covers far less of pay"
  {deck}
  {load}
  what="private wages and UI tax by state"
  height="381px"
>
  {#snippet children(data: Insurance)}
    <Chart {data} mark={marked.state} />
  {/snippet}
  {#snippet table({ us, states }: Insurance)}
    <TableView
      summary="{states.length} states"
      columns={[
        "State",
        ...MEASURES.flatMap((m) => [`${m.label} ${String(us.first.year)}`, String(us.last.year)]),
        "Taxable share kept",
      ]}
      rows={[us, ...states].map((a) => ({
        key: a.code,
        strong: a === us,
        cells: [
          a.name,
          ...MEASURES.flatMap((m) => [m.show(a.first), m.show(a.last)]),
          formatPercent(kept(a), 1),
        ],
      }))}
    />
  {/snippet}
</Section>
