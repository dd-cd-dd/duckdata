<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { DIMENSIONS, loadHouseholds, type Households } from "./load";

  const load = loadHouseholds();
  /** The year drawn solid; undefined until the reader moves the slider, meaning the latest. */
  let picked = $state<number>();
</script>

<Frame
  title="Mortgages rise with income and peak in middle age"
  deck="Share of US households that own with a mortgage (across) and own outright (up); the rest rent. Each dot is a group in the Consumer Expenditure Survey."
  {load}
  what="mortgage and ownership shares for every household group"
  height="608px"
>
  {#snippet children(households: Households)}
    {@const year = picked ?? households.last}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
      <label class="inline-flex items-center gap-2 text-sm">
        <span class="text-secondary">Year</span>
        <input
          type="range"
          class="w-48 accent-ink"
          min={households.first}
          max={households.last}
          step="1"
          value={year}
          oninput={(e) => (picked = Number(e.currentTarget.value))}
        />
        <span class="w-10 font-semibold tabular-nums">{year}</span>
      </label>
      <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Key">
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full"
            style:background-color={palette.categorical[0]}
          ></span>
          By age of the reference person
        </li>
        <li class="inline-flex items-center gap-1.5 text-secondary">
          <span
            class="inline-block size-2 shrink-0 rounded-full border-[1.5px]"
            style:border-color={palette.categorical[0]}
            style:background-color={ink.hollow}
          ></span>
          age bands in {households.first}, arrows to {year}
        </li>
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full"
            style:background-color={palette.categorical[1]}
          ></span>
          By income fifth
        </li>
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full"
            style:background-color={ink.axis}
          ></span>
          Every other group: household type, earners, size, race, region, occupation, education, generation
        </li>
      </ul>
    </div>
    <Chart {households} {year} />
  {/snippet}
  {#snippet table(households: Households)}
    <TableView summary="{households.groups.length} groups">
      <thead>
        <tr>
          <th>Group</th>
          <th class="text-left">Split by</th>
          <th>Years</th>
          <th>With a mortgage</th>
          <th>Own outright</th>
          <th>Rent</th>
        </tr>
      </thead>
      <tbody>
        {#each households.groups as g (g.code)}
          {@const ys = [...g.years.keys()]}
          {@const from = Math.min(...ys)}
          {@const to = Math.max(...ys)}
          {@const a = g.years.get(from)}
          {@const b = g.years.get(to)}
          {#if a && b}
            <tr>
              <td>{g.label}</td>
              <td class="text-left text-secondary">{DIMENSIONS[g.dimension]}</td>
              <td>{from}–{to}</td>
              <td>{formatPercent(a.mortgage, 0)} → {formatPercent(b.mortgage, 0)}</td>
              <td>{formatPercent(a.outright, 0)} → {formatPercent(b.outright, 0)}</td>
              <td>{formatPercent(a.renting, 0)} → {formatPercent(b.renting, 0)}</td>
            </tr>
          {/if}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
