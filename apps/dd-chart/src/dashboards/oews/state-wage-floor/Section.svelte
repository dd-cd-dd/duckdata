<script lang="ts">
  import { palette } from "../../../palette";
  import { formatChange } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Panel from "./Panel.svelte";
  import {
    at,
    formatHourly,
    loadFloor,
    type Floor,
    type Measure,
    type Place,
    type Pointed,
  } from "./load";

  const load = loadFloor();
  let pointed = $state<Pointed>();

  /** How many states at each end of the last May's floor are drawn in colour and named. */
  const EDGE = 3;
  // The page's blue for more and orange for less, as in the industry, public and state charts.
  const HIGH = palette.categorical[0];
  const LOW = palette.categorical[2];

  const edgesOf = (f: Floor): ReadonlyMap<string, string> =>
    new Map([
      ...f.ranked.slice(0, EDGE).map((s) => [s.fips, LOW] as const),
      ...f.ranked.slice(-EDGE).map((s) => [s.fips, HIGH] as const),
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

  function spread(f: Floor, year: number, m: Measure): { lo: Place; hi: Place; ratio: number } {
    const value = (s: Place) => at(s, year)?.[m] ?? NaN;
    const sorted = f.states
      .filter((s) => !Number.isNaN(value(s)))
      .toSorted((a, b) => value(a) - value(b));
    const [lo, hi] = [sorted[0] ?? f.nation, sorted.at(-1) ?? f.nation];
    return { lo, hi, ratio: value(hi) / value(lo) };
  }

  const dcWage = (f: Floor, m: Measure, year: number = f.to): string => {
    const p = at(f.dc, year);
    return p ? `${formatHourly(p[m])} in ${String(year)}` : "unpublished";
  };

  function takeaway(f: Floor): string {
    const [a, b] = [spread(f, f.from, "p10"), spread(f, f.to, "p10")];
    const v = (s: Place, y: number) => formatHourly(at(s, y)?.p10 ?? NaN);
    return `In May ${String(f.from)} the lowest-paid tenth of jobs earned from ${v(a.lo, f.from)} an hour (${a.lo.name}) to ${v(a.hi, f.from)} (${a.hi.name}); by ${String(f.to)} it was ${v(b.lo, f.to)} (${b.lo.name}) to ${v(b.hi, f.to)} (${b.hi.name}).`;
  }

  function caption(f: Floor): string {
    const growth = (m: Measure) =>
      f.states
        .flatMap((s) => {
          const [p, q] = [at(s, f.from), at(s, f.to)];
          return p && q ? [q[m] / p[m]] : [];
        })
        .toSorted((x, y) => x - y);
    const [g10, gm] = [growth("p10"), growth("median")];
    const range = (g: readonly number[]) =>
      `${formatChange(g[0] ?? NaN)} to ${formatChange(g.at(-1) ?? NaN)}`;
    return `The floor's lines start in a tight bundle and fan out from about 2016, while the medians keep the same spread all the way: every state's median grew ${range(gm)}, its floor ${range(g10)}. The federal minimum wage stayed $7.25 throughout, so the fan follows the states that set their own; the data shows the fan, not its cause.`;
  }
</script>

<Frame
  title="The wage floor came apart across states"
  deck="Each line is one of the 50 states' hourly pay across all its jobs, every May; black is the nation, the shading the range the states span. Left: the 10th percentile, what the lowest-paid tenth of jobs earn. Right: the median. Both are on the same log scale, so an equal gap is an equal percentage in either panel."
  {load}
  reading="every state's wages for every May"
  height="h-[1100px] md:h-[580px]"
>
  {#snippet children(f: Floor)}
    {@const edges = edgesOf(f)}
    {@const d = domains(f)}
    <p class="text-sm">{takeaway(f)}</p>
    <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      <li class="inline-flex items-center gap-1.5">
        <span class="inline-block h-0.5 w-4" style:background-color={HIGH}></span>
        Highest {EDGE} floors in {f.to}
      </li>
      <li class="inline-flex items-center gap-1.5">
        <span class="inline-block h-0.5 w-4" style:background-color={LOW}></span>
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
    <p class="text-sm text-secondary">{caption(f)}</p>
    <p class="text-xs text-secondary">
      Nominal dollars, wage-and-salary jobs in all occupations; territories left out. The District
      of Columbia is left off the chart (its median, {dcWage(f, "median")}, would stretch both
      scales for one city) but not out of the story: its floor went from {dcWage(f, "p10", f.from)} to
      {dcWage(f, "p10")}, above every state. Each May is a three-year pooled estimate; May 2021
      brought a new estimator, which jolts many lines that year.
    </p>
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
