<script lang="ts">
  import Choice from "../Choice.svelte";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatChange, formatDollars, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import Panel from "./Panel.svelte";
  import { loadPeriods, type Occupation, type Periods, type Pointed } from "./model";

  const load = loadPeriods();
  let pointed = $state<Pointed>();
  let chosen = $state(0);
  const chosenOf = (periods: Periods) => periods[chosen] ?? periods[0];
  const point = (o: Occupation | undefined) => (pointed = o && { code: o.code, measure: "pay" });
</script>

<Frame
  title="Pay rose fastest where it was lowest"
  deck="Each dot is an occupation with annual pay published in both years, as large as its jobs in the later one. The steps are tenths of occupations by starting pay: their median change in pay, and the change in all their jobs. Pay is not adjusted for inflation."
  {load}
  reading="occupations' pay and jobs"
  height="h-[911px] md:h-[520px]"
  summary={(periods: Periods) => `${String(chosenOf(periods).occupations.length)} occupations`}
>
  {#snippet children(periods: Periods)}
    {@const period = chosenOf(periods)}
    {@const at = period.occupations.findIndex((o) => o.code === pointed?.code)}
    {@const o = period.occupations[at]}
    <Choice
      label="Period"
      options={periods.map((p, i) => ({ value: i, label: `${String(p.from)}–${String(p.to)}` }))}
      bind:value={chosen}
    />
    <FamilyKey />
    <div
      class="relative grid gap-x-6 gap-y-4 rounded outline-offset-4 outline-ink has-[input:focus-visible]:outline-2 md:grid-cols-2"
    >
      <input
        class="sr-only"
        type="range"
        min="0"
        max={period.occupations.length - 1}
        value={Math.max(0, at)}
        aria-label="Occupations by starting pay: arrow keys step through them"
        aria-valuetext={o
          ? `${o.name}: pay ${formatChange(o.change.pay)}, jobs ${formatChange(o.change.jobs)}`
          : "no occupation"}
        onfocus={() => point(period.occupations[Math.max(0, at)])}
        oninput={(e) => point(period.occupations[e.currentTarget.valueAsNumber])}
        onkeydown={(e) => {
          if (e.key === "Escape") point(undefined);
          else if (!o && e.key.startsWith("Arrow")) {
            // Nothing is picked after Escape: the first arrow picks the lowest paid, not the second.
            e.preventDefault();
            point(period.occupations[0]);
          }
        }}
        onblur={() => point(undefined)}
      />
      <Panel {periods} {period} measure="pay" title="Change in median pay" bind:pointed />
      <Panel {periods} {period} measure="jobs" title="Change in jobs" bind:pointed />
    </div>
  {/snippet}
  {#snippet table(periods: Periods)}
    {@const { from, to, occupations } = chosenOf(periods)}
    <thead>
      <tr>
        <th>Occupation</th>
        <th>Pay {from}</th>
        <th>Pay {to}</th>
        <th>Change</th>
        <th>Jobs {from}</th>
        <th>Jobs {to}</th>
        <th>Change</th>
      </tr>
    </thead>
    <tbody>
      {#each occupations as o (o.code)}
        <tr onpointerenter={() => point(o)} onpointerleave={() => point(undefined)}>
          <td>{o.name}</td>
          <td>{formatDollars(o.pay0)}</td>
          <td>{formatDollars(o.pay1)}</td>
          <td>{formatChange(o.change.pay)}</td>
          <td>{formatJobs(o.jobs0)}</td>
          <td>{formatJobs(o.jobs1)}</td>
          <td>{formatChange(o.change.jobs)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
