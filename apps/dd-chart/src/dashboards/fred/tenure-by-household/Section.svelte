<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { DIMENSIONS, loadHouseholds, type Households } from "./load";

  const load = loadHouseholds();
  /** The year drawn solid; undefined until the reader moves the slider, meaning the latest. */
  let picked = $state<number>();
  const [AGE, INCOME] = palette.categorical;
  const key = (first: number) =>
    [
      ["By age of the reference person", AGE, AGE],
      [`By age in ${String(first)}; arrows show the move since`, ink.hollow, AGE],
      ["By income fifth", INCOME, INCOME],
      ["Other groups (hover or tap to name)", ink.axis, ink.axis],
    ] as const;
</script>

<Frame
  title="Mortgages rise with income and peak in middle age"
  deck="Share of US households that own with a mortgage (across) or outright (up); the rest rent. Each dot is a group in the Consumer Expenditure Survey."
  {load}
  what="mortgage and ownership shares for every household group"
  height="584px"
  summary={({ groups, last }: Households) =>
    `${String(groups.filter((g) => g.years.has(picked ?? last)).length)} groups`}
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
        {#each key(households.first) as [label, fill, edge] (label)}
          <li class="inline-flex items-center gap-1.5">
            <span
              class="inline-block size-2.5 shrink-0 rounded-full border-[1.5px]"
              style:background-color={fill}
              style:border-color={edge}
            ></span>
            {label}
          </li>
        {/each}
      </ul>
    </div>
    <Chart {households} {year} />
  {/snippet}
  {#snippet table(households: Households)}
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
        {@const [then] = g.years.values()}
        {@const now = g.years.get(picked ?? households.last)}
        {#if then && now}
          <tr>
            <td>{g.label}</td>
            <td class="text-left text-secondary">{DIMENSIONS[g.dimension]}</td>
            <td>{then === now ? "" : `${String(then.year)} → `}{now.year}</td>
            {#each ["mortgage", "outright", "renting"] as const as k (k)}
              <td>
                {then === now ? "" : `${formatPercent(then[k], 0)} → `}{formatPercent(now[k], 0)}
              </td>
            {/each}
          </tr>
        {/if}
      {/each}
    </tbody>
  {/snippet}
</Frame>
