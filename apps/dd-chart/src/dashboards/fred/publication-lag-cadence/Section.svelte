<script lang="ts">
  import { formatCompact, formatCount, formatMonth } from "../format";
  import Frame from "../Frame.svelte";
  import { SWATCH } from "../neutral";
  import Chart from "./Chart.svelte";
  import { loadGroups, type Group } from "./load";

  const load = loadGroups();
</script>

<Frame
  title="How late is each release, and how often does it come out?"
  deck="Each bubble is one release's series that share a frequency and a publishing rhythm, placed at its median timing. Series with too few publications to measure are left out."
  {load}
  what="the timing of every publication of every series"
  height="530px"
  summary={(groups: readonly Group[]) => `${String(groups.length)} groups`}
>
  {#snippet children(groups: readonly Group[])}
    <Chart {groups} />
  {/snippet}
  {#snippet table(groups: readonly Group[])}
    <thead>
      <tr>
        <th>Release</th>
        <th class="text-left">Frequency</th>
        <th class="text-left">Published</th>
        <th>Series</th>
        <th>Days after period end</th>
        <th>Days between publications</th>
        <th>Publications per period</th>
        <th>Last published</th>
      </tr>
    </thead>
    <tbody>
      {#each groups as g (g)}
        <tr>
          <td>{g.release}</td>
          <td class="text-left whitespace-nowrap">
            <span
              class="{SWATCH} mr-1 inline-block size-2.5 rounded-full align-[-4px]"
              style:background-color={g.frequency.color}
            ></span>{g.frequency.label}
          </td>
          <td class="text-left">{g.cadence}</td>
          <td>{formatCount(g.series)}</td>
          <td>{formatCount(g.lag).replace("-", "−")}</td>
          <td>{formatCount(g.gap)}</td>
          <td>{formatCompact(g.perPeriod)}</td>
          <td class="whitespace-nowrap">{formatMonth(g.last)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
