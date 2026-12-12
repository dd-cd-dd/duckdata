<script lang="ts">
  import { formatCount, formatMonth } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { EXEMPLARS, loadHistory, type History, type SeriesId } from "./load";
  import { formatChange, formatDay, month, shifts, year, type Shift } from "./model";

  let id = $state<SeriesId>("CRLLCBW027SBOG");
  const OPTIONS = EXEMPLARS.map((e) => ({ value: e.id, label: e.label }));
  const load = $derived(loadHistory(id).then((history) => ({ history, moves: shifts(history) })));

  /** "46% above", "19% below": how a vintage's value sat against today's. */
  const against = (change: number): string =>
    `${formatChange(Math.abs(change)).replace("+", "")} ${change < 0 ? "below" : "above"}`;

  function takeaway(h: History, s: readonly Shift[]): string {
    const [first] = s;
    if (first === undefined) return `${h.title} has only one vintage: nothing has been revised.`;
    const span = `${formatMonth(month(first.changes[0]?.day ?? first.rung.day))} to ${formatMonth(month(first.changes.at(-1)?.day ?? first.rung.day))}`;
    const median =
      Math.abs(first.median) < 0.001
        ? "were within 0.1% of today's values for the same dates at the median"
        : `sat a median ${against(first.median)} today's values for the same dates`;
    return `As published at the end of ${String(year(first.rung.day))}, its values for ${span} ${median}, and as much as ${against(first.widest.change)} (${formatDay(first.widest.day)}). ALFRED records ${formatCount(h.vintages)} publications of it, holding ${formatCount(h.versions)} versions of its values.`;
  }
</script>

<Frame
  title="History is not fixed: one series as each vintage saw it"
  deck="Each line is the whole series as it was published at the end of one year. Above, the values; below, how far each line sat from today's value for the same date. Where the lines part, a later publication rewrote the past."
>
  <RadioGroup label="Series" options={OPTIONS} bind:value={id} />
  <Loaded {load} what="every published version of the series" height="600px">
    {#snippet children({ history, moves }: { history: History; moves: readonly Shift[] })}
      <p class="text-sm">
        <span class="font-medium">{history.title}.</span>
        {takeaway(history, moves)}
      </p>
      <Chart {history} {moves} />
      <p class="text-sm text-[#666]">
        {EXEMPLARS.find((e) => e.id === history.id)?.note ?? ""} Hover, or focus the chart and use the
        arrow keys, to read one date as each year-end publication stated it.
      </p>
      <p class="text-xs text-[#666]">
        Each line is the latest publication of its calendar year, and holds every date as that
        publication last stated it; a date withdrawn then is left out, never drawn as zero. ALFRED's
        record of the series starts {formatDay(history.firstArchived)}, and values it already held
        that day are dated to it, so the oldest line is the series as first archived, not as first
        printed.{history.relabelled > 0
          ? ` ${formatCount(history.relabelled)} of the values drawn were stated in other units (billions, say, before millions) and are rescaled to ${history.units}.`
          : ""}
      </p>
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
  </Loaded>
</Frame>
