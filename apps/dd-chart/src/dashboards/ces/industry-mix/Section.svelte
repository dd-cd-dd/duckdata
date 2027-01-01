<script lang="ts">
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { formatValue, loadMix, type Measure, type Mix } from "./model";

  const load = loadMix();
  let measure = $state<Measure>("share");
</script>

<Frame
  title="Manufacturing, once the largest employer, has been passed by sector after sector"
  deck="Jobs by supersector, annual averages. Dots: another sector passes manufacturing."
  {load}
  what="annual jobs by supersector"
  height="420px"
>
  {#snippet controls()}
    <RadioGroup
      label="Show"
      options={[
        { value: "share", label: "Share of jobs" },
        { value: "jobs", label: "Number of jobs" },
      ]}
      bind:value={measure}
    />
  {/snippet}
  {#snippet children(mix: Mix)}
    <Chart {mix} {measure} />
  {/snippet}
  {#snippet table(mix: Mix)}
    <TableView
      summary="{mix.years.length} years"
      columns={["Year", ...mix.sectors.map((s) => s.short), "All nonfarm jobs"]}
      rows={mix.years
        .map((year, i) => ({
          key: String(year),
          cells: [
            String(year),
            ...mix.sectors.map((s) => formatValue(s[measure][i] ?? 0, measure)),
            formatValue(mix.totals[i] ?? 0, "jobs"),
          ],
        }))
        .toReversed()}
    />
  {/snippet}
</Frame>
