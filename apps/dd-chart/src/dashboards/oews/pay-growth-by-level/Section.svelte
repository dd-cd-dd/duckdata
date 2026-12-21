<script lang="ts">
  import Choice from "../Choice.svelte";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatChange, formatDollars, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Panel from "./Panel.svelte";
  import { loadPeriods, type Period, type Pointed } from "./model";

  const load = loadPeriods();
  let pointed = $state<Pointed>();
  /** Index into the loaded periods: the whole span first, then its two halves. */
  let chosen = $state(0);
</script>

<Frame
  title="Pay rose fastest where it was lowest"
  deck="Each dot is an occupation, by its median pay at the start, as large as its jobs at the end. The black steps are tenths of occupations, lowest paid to highest. Dollars are not adjusted for inflation."
  {load}
  reading="occupations' pay and jobs"
  height="h-[911px] md:h-[520px]"
>
  {#snippet children(periods: readonly Period[])}
    {@const period = periods[chosen] ?? periods[0]}
    {#if period === undefined}
      <p class="on-white rounded px-2 py-1 text-sm text-red-700">
        national_occupation has no occupations to compare.
      </p>
    {:else}
      <Choice
        label="Period"
        options={periods.map((p, i) => ({ value: i, label: `${String(p.from)}–${String(p.to)}` }))}
        bind:value={chosen}
      />
      <FamilyKey />
      <input
        class="sr-only"
        type="range"
        min="0"
        max={Math.max(0, period.occupations.length - 1)}
        step="1"
        value={Math.max(
          0,
          period.occupations.findIndex((o) => o.code === pointed?.code),
        )}
        aria-label="Occupations by starting pay: arrow keys step through them"
        aria-valuetext={(() => {
          const o = period.occupations.find((o) => o.code === pointed?.code);
          return o
            ? `${o.name}: pay ${formatChange(o.payRatio)}, jobs ${formatChange(o.jobsRatio)}`
            : "no occupation";
        })()}
        oninput={(e) => {
          const o = period.occupations[e.currentTarget.valueAsNumber];
          pointed = o && { code: o.code, measure: "pay" };
        }}
        onblur={() => (pointed = undefined)}
      />
      <div class="grid gap-x-6 gap-y-4 md:grid-cols-2">
        <Panel
          {periods}
          {period}
          measure="pay"
          title="Change in median pay, {period.from}–{period.to}"
          bind:pointed
        />
        <Panel
          {periods}
          {period}
          measure="jobs"
          title="Change in jobs, {period.from}–{period.to}"
          bind:pointed
        />
      </div>
    {/if}
  {/snippet}
  {#snippet table(periods: readonly Period[])}
    {@const period = periods[chosen] ?? periods[0]}
    {#if period !== undefined}
      <TableView count={period.occupations.length} noun="occupations">
        <thead>
          <tr>
            {#each ["Occupation", `Pay ${String(period.from)}`, `Pay ${String(period.to)}`, "Change", `Jobs ${String(period.from)}`, `Jobs ${String(period.to)}`, "Change"] as h, i (i)}
              <th>{h}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each period.occupations as o (o.code)}
            <tr
              onpointerenter={() => (pointed = { code: o.code, measure: "pay" })}
              onpointerleave={() => (pointed = undefined)}
            >
              <td>{o.name}</td>
              <td>{formatDollars(o.pay0)}</td>
              <td>{formatDollars(o.pay1)}</td>
              <td>{formatChange(o.payRatio)}</td>
              <td>{formatJobs(o.jobs0)}</td>
              <td>{formatJobs(o.jobs1)}</td>
              <td>{formatChange(o.jobsRatio)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Frame>
