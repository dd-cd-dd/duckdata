<script lang="ts">
  import Choice from "../Choice.svelte";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatChange, formatCount, formatDollars, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Panel from "./Panel.svelte";
  import { loadPeriods, type Period, type Pointed } from "./model";

  const load = loadPeriods();
  let pointed = $state<Pointed>();
  /** Index into the loaded periods: the whole span first, then its two halves. */
  let chosen = $state(0);

  function takeaway(p: Period): string {
    const [lo, hi] = [p.tenths[0], p.tenths.at(-1)];
    if (lo === undefined || hi === undefined) return "";
    // Whole percentages, as the steps' own labels on the chart read.
    const rise = (ratio: number) => `${String(Math.round(Math.abs(ratio - 1) * 100))}%`;
    const up = (ratio: number) => `${ratio >= 1 ? "up" : "down"} ${rise(ratio)}`;
    return `From ${String(p.from)} to ${String(p.to)}, median pay rose ${rise(lo.payRatio)} in the lowest-paid tenth of occupations and ${rise(hi.payRatio)} in the highest-paid, against ${rise(p.all.payRatio)} for the median job. Jobs ${hi.jobsRatio > lo.jobsRatio ? "did the opposite" : "followed"}: ${up(lo.jobsRatio)} in the lowest tenth, ${up(hi.jobsRatio)} in the highest.`;
  }
  /**
   * Whether each half of the span has the slope too, and which is steeper: the gap between the
   * lowest and highest tenth's pay ratios, per year so halves of unequal length compare.
   */
  function halves(periods: readonly Period[]): string {
    const gaps = periods.slice(1).map((p) => {
      const [lo, hi] = [p.tenths[0], p.tenths.at(-1)];
      return lo && hi ? Math.log(lo.payRatio / hi.payRatio) / (p.to - p.from) : 0;
    });
    const [early, late] = [gaps[0] ?? 0, gaps[1] ?? 0];
    const split = periods[1]?.to;
    if (split === undefined || early <= 0 || late <= 0) return "";
    return ` Both halves show it, ${late > early ? "the years after" : "the years before"} ${String(split)} more steeply.`;
  }
  const list = (names: readonly string[]): string =>
    names.length < 3
      ? names.join(" and ")
      : `${names.slice(0, -1).join(", ")} and ${names.at(-1) ?? ""}`;
</script>

<Frame
  title="Pay rose fastest where it was lowest"
  deck="Each dot is an occupation, placed by its median pay at the start (log scale); its area is its jobs at the end. The black steps follow each tenth of occupations by starting pay: the median occupation's change in pay on the left, the tenth's jobs taken together on the right."
  {load}
  reading="occupations' pay and jobs"
  height="h-[1160px] md:h-[630px]"
>
  {#snippet children(periods: readonly Period[])}
    {@const period = periods[chosen] ?? periods[0]}
    {#if period === undefined}
      <p class="on-white rounded px-2 py-1 text-sm text-red-700">
        national_occupation has no occupations to compare.
      </p>
    {:else}
      <p class="text-sm">{takeaway(period)}</p>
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
  {#snippet notes(periods: readonly Period[])}
    {@const period = periods[chosen] ?? periods[0]}
    {#if period !== undefined}
      {@const topCoded = period.dropped.filter((d) => d.why === "top-coded").map((d) => d.name)}
      {@const hourly = period.dropped.filter((d) => d.why === "hourly only").map((d) => d.name)}
      <p class="text-sm text-secondary">
        Read the two together: the left steps fall as starting pay rises, the right ones climb. The
        worst-paid work got the biggest raises; the new jobs went mostly to the best-paid.{halves(
          periods,
        )}
      </p>
      <p class="text-xs text-secondary">
        Nominal dollars: there is no price index here, so read a change against the median job's
        {formatChange(period.all.payRatio)}, not against zero. {formatCount(
          period.occupations.length,
        )}
        detailed occupations keep the same code and name from {period.from} to {period.to} (May 2011 is
        left out: it was published in an older, hybrid classification); a code that kept its name through
        the 2018 reclassification may still have changed what it covers, so single dots are less sure
        than the cloud.{topCoded.length > 0
          ? ` Left out: ${list(topCoded)}, whose median was top-coded in ${String(period.from)} or ${String(period.to)}`
          : ""}{hourly.length > 0
          ? `${topCoded.length > 0 ? "; " : " Left out: "}${list(hourly)}, paid by the hour with no annual figure`
          : ""}{period.dropped.length > 0 ? "." : ""}
      </p>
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
