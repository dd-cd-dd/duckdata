<script lang="ts">
  import { formatCount, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadCells } from "./load";
  import { buildGrid, formatQuarter, oldest, sum, type Grid, type Show } from "./model";

  const load = loadCells().then(buildGrid);
  let show = $state<Show>("all");
  const OPTIONS: readonly { readonly value: Show; readonly label: string }[] = [
    { value: "all", label: "All releases" },
    { value: "H.8", label: "H.8 bank balance sheets" },
    { value: "Z.1", label: "Z.1 Financial Accounts" },
    { value: "Other", label: "Every other release" },
  ];
</script>

<Frame
  title="How far back does each release rewrite its history?"
  deck="Every stored version of every value, by the month it was published (across) and the quarter it describes (up). Everything below the top edge is the past, published again."
  {load}
  what="when every row of the table was published"
  height="707px"
>
  {#snippet controls()}
    <RadioGroup label="Show" options={OPTIONS} bind:value={show} />
  {/snippet}
  {#snippet children(grid: Grid)}
    <Chart {grid} {show} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <TableView summary="{grid.years.length} publication years">
      <thead>
        <tr>
          {#each ["Published", "Dated rows", "Over 5 years late", "Oldest quarter restated", "First-vintage rows"] as h (h)}
            <th>{h}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each grid.years as y (y.year)}
          {@const dated = sum(y.dated, show)}
          {@const first = oldest(y, show)}
          <tr>
            <td>{y.year}</td>
            <td>{formatCount(dated)}</td>
            <td>{formatShare(sum(y.late, show), dated)}</td>
            <td>{first === undefined ? "–" : formatQuarter(first)}</td>
            <td>{formatCount(sum(y.walls, show))}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
