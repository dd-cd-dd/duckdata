<script lang="ts">
  import { LESS, MORE } from "../data";
  import { formatChange } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Panel from "./Panel.svelte";
  import { at, formatHourly, loadFloor, type Floor, type Measure, type Pointed } from "./load";

  const load = loadFloor();
  let pointed = $state<Pointed>();

  /** How many states at each end of the last May's floor are drawn in colour and named. */
  const EDGE = 3;

  const edgesOf = (f: Floor): ReadonlyMap<string, string> =>
    new Map([
      ...f.ranked.slice(0, EDGE).map((s) => [s.fips, LESS] as const),
      ...f.ranked.slice(-EDGE).map((s) => [s.fips, MORE] as const),
    ]);

  /** Both panels' log domains, padded, spanning the same ratio from bottom to top. */
  function domains(f: Floor): Record<Measure, readonly [number, number]> {
    const PAD = 1.04;
    const range = (m: Measure) => {
      const values = [...f.states, f.nation].flatMap((s) => s.points.map((p) => p[m]));
      return [Math.min(...values), Math.max(...values)] as const;
    };
    const [p10, median] = [range("p10"), range("median")];
    const span = Math.max(p10[1] / p10[0], median[1] / median[0]) * PAD * PAD;
    return {
      p10: [p10[0] / PAD, (p10[0] / PAD) * span],
      median: [median[0] / PAD, (median[0] / PAD) * span],
    };
  }
</script>

<Frame
  title="The lowest wages have drifted apart across states"
  deck="Hourly pay in each of the 50 states every May: the 10th percentile, below which the lowest-paid tenth of jobs fall, and the median. The heavy line is the nation; dollars are not adjusted for inflation."
  {load}
  reading="every state's wages for every May"
  height="h-[736px] md:h-[448px]"
>
  {#snippet children(f: Floor)}
    {@const edges = edgesOf(f)}
    {@const d = domains(f)}
    <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      <li class="inline-flex items-center gap-1.5">
        <span class="inline-block h-0.5 w-4" style:background-color={MORE}></span>
        Highest {EDGE} floors in {f.to}
      </li>
      <li class="inline-flex items-center gap-1.5">
        <span class="inline-block h-0.5 w-4" style:background-color={LESS}></span>
        Lowest {EDGE} floors in {f.to}
      </li>
    </ul>
    <div class="grid gap-6 md:grid-cols-2">
      <Panel
        floor={f}
        measure="p10"
        title="10th percentile, $ an hour"
        domain={d.p10}
        {edges}
        bind:pointed
      />
      <Panel
        floor={f}
        measure="median"
        title="Median, $ an hour"
        domain={d.median}
        {edges}
        bind:pointed
      />
    </div>
  {/snippet}
  {#snippet table(f: Floor)}
    <TableView count={f.states.length} noun="states">
      <thead>
        <tr>
          <th>State</th>
          <th>10th pct {f.from}</th>
          <th>10th pct {f.to}</th>
          <th>Change</th>
          <th>Median {f.from}</th>
          <th>Median {f.to}</th>
          <th>Change</th>
        </tr>
      </thead>
      <tbody>
        {#each [f.nation, ...f.ranked.toReversed()] as s (s.fips)}
          {@const [p, q] = [at(s, f.from), at(s, f.to)]}
          <tr class={s === f.nation ? "font-semibold" : ""}>
            <td>{s.name}</td>
            <td>{p ? formatHourly(p.p10) : "–"}</td>
            <td>{q ? formatHourly(q.p10) : "–"}</td>
            <td>{p && q ? formatChange(q.p10 / p.p10) : "–"}</td>
            <td>{p ? formatHourly(p.median) : "–"}</td>
            <td>{q ? formatHourly(q.median) : "–"}</td>
            <td>{p && q ? formatChange(q.median / p.median) : "–"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
