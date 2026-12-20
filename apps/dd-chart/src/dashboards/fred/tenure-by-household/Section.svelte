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

  /** What to see, from the age and income groups' first and latest years. */
  function caption(h: Households): string {
    const at = (code: string, year: number): number | undefined =>
      h.groups.find((g) => g.code === code)?.years.get(year)?.mortgage;
    const [low, high] = [at("LB0102", h.last), at("LB0106", h.last)];
    const [young0, young1] = [at("LB0403", h.first), at("LB0403", h.last)];
    const [old0, old1] = [at("LB0409", h.first), at("LB0409", h.last)];
    return [
      low !== undefined &&
        high !== undefined &&
        `Income slides households along the mortgage axis, from ${formatPercent(low, 0)} of the lowest fifth to ${formatPercent(high, 0)} of the highest; age bends into an arc, from renting through a mortgage to owning outright.`,
      young0 !== undefined &&
        young1 !== undefined &&
        old0 !== undefined &&
        old1 !== undefined &&
        `Since ${String(h.first)} the arc has turned: the share of 25–34 year-olds with a mortgage fell from ${formatPercent(young0, 0)} to ${formatPercent(young1, 0)}, while among those 75 and over it rose from ${formatPercent(old0, 0)} to ${formatPercent(old1, 0)}.`,
    ]
      .filter((s) => typeof s === "string")
      .join(" ");
  }
</script>

<Frame
  title="Who has a mortgage: every household group at once"
  deck="Each dot is a group of households in the Consumer Expenditure Survey: across, the share that own their home with a mortgage; up, the share that own it outright. The rest rent, so each dashed diagonal is one renter share. Hover or use the arrow keys for any group."
  {load}
  what="mortgage and ownership shares for every household group"
  height="640px"
>
  {#snippet children(households: Households)}
    {@const year = picked ?? households.last}
    <p class="text-sm">{caption(households)}</p>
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
            class="inline-block size-2.5 shrink-0 rounded-full border border-ink"
            style:background-color={palette.categorical[0]}
          ></span>
          By age of the reference person
        </li>
        <li class="inline-flex items-center gap-1.5 text-secondary">
          <span
            class="inline-block size-2 shrink-0 rounded-full border-[1.5px] outline-[0.75px] outline-ink"
            style:border-color={palette.categorical[0]}
            style:background-color={ink.light}
          ></span>
          age bands in {households.first}, arrows to {year}
        </li>
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full border border-ink"
            style:background-color={palette.categorical[1]}
          ></span>
          By income fifth
        </li>
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 shrink-0 rounded-full border-[0.5px] border-ink"
            style:background-color={ink.axis}
          ></span>
          Every other group: household type, earners, size, race, region, occupation, education, generation
        </li>
      </ul>
    </div>
    <Chart {households} {year} />
  {/snippet}
  {#snippet notes(households: Households)}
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
