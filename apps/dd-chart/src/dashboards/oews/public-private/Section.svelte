<script lang="ts">
  import Choice from "../Choice.svelte";
  import { YEAR } from "../data";
  import {
    formatChange,
    formatCount,
    formatDollars,
    formatJobs,
    formatK,
    formatPercent,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FRAME, MIN_JOBS, SIDES, loadSectors, type Sector, type Side } from "./load";

  const load = loadSectors();
  let side = $state<Side>("government");

  const WHO: Readonly<Record<Side, string>> = {
    government: "government",
    federal: "federal government",
    state: "state government",
    local: "local government",
  };

  function beyond(s: Sector): string {
    const out = s.occupations.filter((o) => o.ratio < FRAME[0] || o.ratio > FRAME[1]);
    if (out.length === 0) return "";
    return ` On the frame's edge, beyond ${formatChange(FRAME[0])} or ${formatChange(FRAME[1])}: ${out
      .map((o) => `${o.name} ${formatChange(o.ratio)}`)
      .join("; ")}.`;
  }

  function takeaway(s: Sector): string {
    const n = s.occupations.length;
    const more = s.occupations.filter((o) => o.ratio > 1);
    const jobs = s.occupations.reduce((sum, o) => sum + o.publicJobs, 0);
    const moreJobs = more.reduce((sum, o) => sum + o.publicJobs, 0);
    const [first, last] = [s.trend[0], s.trend.at(-1)];
    const who = WHO[s.side];
    const lead = `${who.charAt(0).toUpperCase()}${who.slice(1)} pays more than private employers for ${String(more.length)} of ${String(n)} occupations (${formatPercent(more.length / n)}), which hold ${formatPercent(moreJobs / jobs)} of its jobs here.`;
    if (first === undefined || last === undefined) return lead;
    return `${lead} The typical gap is ${formatChange(first.ratio)} where private employers pay ${formatK(first.pay)} and ${formatChange(last.ratio)} where they pay ${formatK(last.pay)}${s.crossover === undefined ? "; it never reaches equal pay." : `, crossing equal pay at about ${formatK(s.crossover)}.`}`;
  }
</script>

<Frame
  title="Same job, public or private employer"
  deck="One dot per detailed occupation, May {YEAR}. Across is what private employers pay its median worker; up (green) or down (blue) is how much more or less government pays its own (both log scales). Dot area is public jobs; the black line is the typical occupation at each level of private pay."
  {load}
  reading="public and private pay for every occupation"
  height="h-[720px] md:h-[690px]"
>
  {#snippet children(sectors: Readonly<Record<Side, Sector>>)}
    {@const sector = sectors[side]}
    <p class="text-sm">{takeaway(sector)}</p>
    <Choice label="Public side" options={SIDES} bind:value={side} />
    <Chart {sectors} {side} who={WHO[side]} />
  {/snippet}
  {#snippet notes(sectors: Readonly<Record<Side, Sector>>)}
    {@const sector = sectors[side]}
    <p class="text-sm text-secondary">
      Left of about $75K nearly every dot is green: government pays more than private employers for
      the same work, firefighters by more than half. The premium fades as private pay rises and
      reverses at the top, where private employers pay lawyers, executives and physicians far more.
      The grey lines are the levels of government: federal pays more almost everywhere, state falls
      steepest, and local, with two thirds of public jobs, is close to the whole.
    </p>
    <p class="text-xs text-secondary">
      Medians of straight-time wages in all industries, nominal, without overtime or benefits; the
      same title is not always the same job. Across all its jobs {WHO[side]} pays a median
      {formatDollars(sector.total.median)} against private employers' {formatDollars(
        sector.total.privateMedian,
      )}: most of that gap is which occupations each employs, not what each pays for them. Left out: {sector.dropped}
      occupations with fewer than {formatCount(MIN_JOBS)} jobs on a side.{beyond(sector)}
    </p>
    <TableView count={sector.occupations.length} noun="occupations">
      <thead>
        <tr>
          <th>Occupation</th>
          <th>Private median</th>
          <th>Public median</th>
          <th>Gap</th>
          <th>Public jobs</th>
          <th>Private jobs</th>
        </tr>
      </thead>
      <tbody>
        {#each sector.occupations.toSorted((a, b) => b.ratio - a.ratio) as o (o.code)}
          <tr>
            <td>{o.name}</td>
            <td>{formatDollars(o.privateMedian)}</td>
            <td>{formatDollars(o.publicMedian)}</td>
            <td>{formatChange(o.ratio)}</td>
            <td>{formatJobs(o.publicJobs)}</td>
            <td>{formatJobs(o.privateJobs)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
