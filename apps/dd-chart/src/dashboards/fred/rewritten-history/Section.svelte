<script lang="ts">
  import { formatCount } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { EXEMPLARS, loadHistory, type History, type SeriesId } from "./load";
  import { formatChange, formatDay, shifts, type Shift } from "./model";

  let id = $state<SeriesId>("CRLLCBW027SBOG");
  const OPTIONS = EXEMPLARS.map((e) => ({ value: e.id, label: e.label }));
  const load = $derived(loadHistory(id).then((history) => ({ history, moves: shifts(history) })));
</script>

<Frame
  title="How much does the past change after it is published?"
  deck="Each line is the whole series as published at the end of one year; below, how far it sat from today's values."
  {load}
  what="every published version of the series"
  height="536px"
>
  {#snippet controls()}
    <RadioGroup label="Series" options={OPTIONS} bind:value={id} />
  {/snippet}
  {#snippet children({ history, moves }: { history: History; moves: readonly Shift[] })}
    <Chart {history} {moves} />
  {/snippet}
  {#snippet table({ moves }: { history: History; moves: readonly Shift[] })}
    <TableView summary="{moves.length} vintages">
      <thead>
        <tr>
          {#each ["As published", "Dates held", "Median vs today", "Widest gap", "On"] as h (h)}
            <th>{h}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each moves as m (m.rung.day)}
          <tr>
            <td class="whitespace-nowrap">{formatDay(m.rung.day)}</td>
            <td>{formatCount(m.shared)}</td>
            <td>{formatChange(m.median)}</td>
            <td>{formatChange(m.widest.change)}</td>
            <td class="whitespace-nowrap">{formatDay(m.widest.day)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
