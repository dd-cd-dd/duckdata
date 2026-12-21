<script lang="ts">
  import { formatDollars, formatPercent } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadInsurance, rate, share, taxablePerJob, type Insurance } from "./load";

  const load = loadInsurance();

  function rows(data: Insurance) {
    const [first, last] = [data.nation[0], data.nation.at(-1)];
    const us = first && last ? [{ code: "US", name: "United States", first, last }] : [];
    return [...data.states, ...us].map((s) => ({
      key: s.code,
      strong: s.code === "US",
      cells: [
        s.name,
        formatPercent(share(s.first), 1),
        formatPercent(share(s.last), 1),
        formatDollars(taxablePerJob(s.first)),
        formatDollars(taxablePerJob(s.last)),
        formatDollars(rate(s.first), 2),
        formatDollars(rate(s.last), 2),
      ],
    }));
  }
</script>

<Section
  title="In many states the unemployment-insurance tax now covers far less of pay"
  deck="Share of private wages under each state's taxable limit, and what US employers paid into the insurance funds per $100 of private wages."
  {load}
  what="private wages and UI tax by state"
  height="381px"
>
  {#snippet children(data: Insurance)}
    <Chart {data} mark={marked.state} />
  {/snippet}
  {#snippet table(data: Insurance)}
    {@const [first, last] = [data.nation[0]?.year ?? 0, data.nation.at(-1)?.year ?? 0]}
    <TableView
      summary="{data.states.length} states"
      columns={[
        "State",
        `Taxable share ${String(first)}`,
        String(last),
        `Taxable wages per job ${String(first)}`,
        String(last),
        `Paid per $100 of wages ${String(first)}`,
        String(last),
      ]}
      rows={rows(data)}
    />
  {/snippet}
</Section>
