<script lang="ts">
  import { formatCount } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Chart from "./Chart.svelte";
  import {
    EXEMPLARS,
    formatChange,
    formatDay,
    loadHistory,
    type History,
    type SeriesId,
  } from "./load";

  let id = $state<SeriesId>(EXEMPLARS[0].value);
  const load = $derived(loadHistory(id));
</script>

<Frame
  title="How much does the past change after it is published?"
  deck="Each line is the whole series, seasonally adjusted, as published at the end of one year; below, how far it sat from the latest values."
  {load}
  what="every published version of the series"
  height="536px"
  summary={({ between }: History) => `${String(between.length + 1)} vintages`}
>
  {#snippet controls()}
    <RadioGroup label="Series" options={EXEMPLARS} bind:value={id} />
  {/snippet}
  {#snippet children(history: History)}
    <Chart {history} />
  {/snippet}
  {#snippet table({ oldest, between }: History)}
    <thead>
      <tr>
        {#each ["As published", "Dates held", "Median vs latest", "Widest gap", "On"] as h (h)}
          <th>{h}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each [oldest, ...between].toReversed() as { t, points, changes } (t)}
        {@const sorted = changes.map((c) => c.value).sort((a, b) => a - b)}
        {@const [low = 0, high = 0] = [sorted.length - 1, sorted.length].map(
          (n) => sorted[Math.floor(n / 2)],
        )}
        {@const widest = changes.reduce((w, c) => (Math.abs(c.value) > Math.abs(w.value) ? c : w))}
        <tr>
          <td class="whitespace-nowrap">{formatDay(t)}</td>
          <td>{formatCount(points.length)}</td>
          <td>{formatChange((low + high) / 2)}</td>
          <td>{formatChange(widest.value)}</td>
          <td class="whitespace-nowrap">{formatDay(widest.t)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
