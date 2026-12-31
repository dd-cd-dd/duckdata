<script lang="ts">
  import { formatCount, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Chart from "./Chart.svelte";
  import {
    FIRST_DESCRIBED,
    FIRST_PUBLISHED,
    formatQuarter,
    loadCells,
    tally,
    type Cell,
    type Show,
  } from "./load";

  const load = loadCells();
  let show = $state<Show>("all");
  const OPTIONS: readonly { readonly value: Show; readonly label: string }[] = [
    { value: "all", label: "All releases" },
    { value: "H.8", label: "H.8 bank balance sheets" },
    { value: "Z.1", label: "Z.1 Financial Accounts" },
    { value: "Other", label: "Every other release" },
  ];
  const years = (cells: readonly Cell[]) => tally(cells, show, (c) => Math.floor(c.month / 12));
</script>

<Frame
  title="How far back does each release rewrite its history?"
  deck="Values published since {FIRST_PUBLISHED} that describe {FIRST_DESCRIBED} onwards, revisions included. Colour far below the top edge is old history published again."
  {load}
  what="when every row of the table was published"
  height="707px"
  summary={(cells: Cell[]) => `${String(years(cells).size)} publication years`}
>
  {#snippet controls()}
    <RadioGroup label="Show" options={OPTIONS} bind:value={show} />
  {/snippet}
  {#snippet children(cells: Cell[])}
    <Chart {cells} {show} />
  {/snippet}
  {#snippet table(cells: Cell[])}
    <thead>
      <tr>
        {#each ["Published", "Dated rows", "Over 5 years old", "Oldest quarter described", "First-vintage rows"] as h (h)}
          <th>{h}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each [...years(cells)].toSorted(([a], [b]) => b - a) as [year, t] (year)}
        <tr>
          <td>{year}</td>
          <td>{formatCount(t.dated)}</td>
          <td>{formatShare(t.late, t.dated)}</td>
          <td>{t.dated === 0 ? "–" : formatQuarter(t.oldest)}</td>
          <td>{formatCount(t.walls)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
