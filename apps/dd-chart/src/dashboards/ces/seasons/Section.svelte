<script lang="ts">
  import { MONTHS, formatChange, formatJobs, formatPoints } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { ERAS, formatWindow, label, loadSeasons, type Era, type Seasons } from "./model";

  let era = $state<Era>("recent");
  const load = $derived(loadSeasons(era));
</script>

<Frame
  title="The seasonal swing in jobs dwarfs a typical month's change"
  deck="How far unadjusted jobs sit above or below the seasonally adjusted count in each calendar month, averaged over the years chosen."
  {load}
  what="monthly employment, both adjustments"
  height="800px"
>
  {#snippet controls()}
    <RadioGroup label="Years" options={ERAS} bind:value={era} />
  {/snippet}
  {#snippet children(seasons: Seasons)}
    <Chart {seasons} />
  {/snippet}
  {#snippet table(seasons: Seasons)}
    {@const all = [seasons.total, ...seasons.bigger, ...seasons.smaller]}
    <TableView
      summary="{all.length} rows"
      columns={[
        `${formatWindow(seasons)}, unadjusted against adjusted`,
        ...MONTHS.map((m) => m.slice(0, 3)),
        "Swing",
        "Swing, jobs",
      ]}
      rows={all.map((s) => ({
        key: s.code,
        cells: [
          label(s),
          ...s.months.map((m) => formatChange(m.gap)),
          formatPoints(s.swing),
          formatJobs(s.swingJobs),
        ],
      }))}
    />
  {/snippet}
</Frame>
