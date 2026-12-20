<script lang="ts">
  import { formatCount } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { CADENCE_WORDS, loadTiming, type Timing } from "./load";

  const load = loadTiming();
</script>

<Frame
  title="How late is each release, and how often does it come out?"
  deck="Each bubble is a release's series of one frequency: the median days from a period's end to its first figure (across) and publications per period (up)."
  {load}
  what="the timing of every publication of every series"
  height="530px"
>
  {#snippet children(timing: Timing)}
    <Chart {timing} />
  {/snippet}
  {#snippet table(timing: Timing)}
    <TableView summary="{timing.groups.length} groups">
      <thead>
        <tr>
          <th>Release</th>
          <th class="text-left">Frequency</th>
          <th class="text-left">Published</th>
          <th>Series</th>
          <th>Days after period end</th>
          <th>Days between</th>
        </tr>
      </thead>
      <tbody>
        {#each timing.groups as g (g.key)}
          <tr>
            <td>{g.release}</td>
            <td class="text-left whitespace-nowrap">
              <span
                class="mr-1.5 inline-block size-2.5 rounded-full align-[-1px]"
                style:background-color={g.frequency.color}
              ></span>{g.frequency.label}
            </td>
            <td class="text-left">{CADENCE_WORDS[g.cadence]}</td>
            <td>{formatCount(g.series)}</td>
            <td>{formatCount(g.lag)}</td>
            <td>{formatCount(g.gap)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
