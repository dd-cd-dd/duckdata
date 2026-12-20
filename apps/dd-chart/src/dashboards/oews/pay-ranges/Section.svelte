<script lang="ts">
  import Choice from "../Choice.svelte";
  import { YEAR, loadOccupations, type Occupations } from "../data";
  import FamilyKey from "../FamilyKey.svelte";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { TOP, select, type Selection } from "./model";

  const load = loadOccupations();
  let selection = $state<Selection>("fields");
  const SELECTIONS: readonly { readonly value: Selection; readonly label: string }[] = [
    { value: "fields", label: "The largest in each major group" },
    { value: "common", label: `The ${String(TOP)} with the most jobs` },
    { value: "paid", label: `The ${String(TOP)} best paid` },
  ];
</script>

<Frame
  title="How much does pay vary inside an occupation?"
  deck="Annual pay of each occupation's jobs in May {YEAR}, highest median first, on a log scale."
  {load}
  reading="May {YEAR} wages by occupation"
  height="h-[690px] md:h-[592px]"
>
  {#snippet children(ranges: Occupations)}
    <Choice label="Show" options={SELECTIONS} bind:value={selection} />
    <FamilyKey />
    <Chart rows={select(ranges, selection)} all={ranges.all} groups={ranges.majors} />
  {/snippet}
</Frame>
