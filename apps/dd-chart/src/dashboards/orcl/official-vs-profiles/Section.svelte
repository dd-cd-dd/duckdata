<script lang="ts">
  // The correction for every other time axis on the page: the Registrar's own head count of the
  // register at each 31 March against what the profiles can still show of that day. The title and
  // the note are written from the counts read, since the next crawl can lose profiles.
  import { toDate } from "../data";
  import {
    formatCount,
    formatDay,
    formatFinancialYear,
    formatQuarter,
    formatShare,
    formatSigned,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRegister, type Register, type Year } from "./load";

  const load = loadRegister();

  const headline = (keptFrom: number, at: Pick<Year, "year" | "official" | "profiles">): string =>
    `The register's profiles omit the firms that left before ${String(keptFrom)}: they show ${formatCount(at.profiles)} on the register in March ${String(at.year)}, when the Registrar counted ${formatCount(at.official)}`;
  /** The year the profiles begin to keep the firms that leave. */
  const keptFrom = (register: Register): number => toDate(register.earliestCeased).getUTCFullYear();
  // Until the lake is read, the counts of the crawl of 2026-12-21; then its own, at the widest gap.
  let title = $state(headline(2025, { year: 2016, official: 116, profiles: 69 }));
  load.then(
    (register) => {
      title = headline(keptFrom(register), register.widest);
    },
    () => undefined,
  );

  /** What a reader needs to read the two lines right, in the lake's own numbers. */
  function caveat(register: Register): string {
    const { years } = register;
    const over = years.filter((y) => y.missing < 0);
    const overBy = over.map((y) => -y.missing);
    const checked = years.findLast((y) => y.file !== undefined && y.file.withoutProfile > 0);
    const borrowed = years.find((y) => !y.ownStatement);
    return [
      `There are only ${String(years.length)} official counts, one per 31 March, and the statements give neither joiners nor leavers.`,
      "The profiles line is not a second estimate of the register: it places today's profiles by their own dates, so a gap is the difference of two counts, not a list of firms.",
      ...(checked?.file === undefined
        ? []
        : [
            `At March ${String(checked.year)} the gap is ${formatCount(checked.missing)}, but the register file made after ${formatDay(checked.file.newest)} names ${plural(checked.file.names, "firm")}, ${formatCount(checked.file.withoutProfile)} of them with no profile now: ${plural(checked.file.countedNotNamed, "profile")} counted here ${checked.file.countedNotNamed === 1 ? "is" : "are"} not in it, as a firm that left and rejoined can keep its first date.`,
          ]),
      ...(over[0] === undefined
        ? []
        : [
            `From ${String(over[0].year)} the profiles run ${[...new Set([Math.min(...overBy), Math.max(...overBy)])].map(formatCount).join(" to ")} over the count.`,
          ]),
      `The bulk files, which start with ${formatQuarter(register.filesFrom)}, name ${plural(register.lost, "firm")} that have no profile.`,
      ...(borrowed === undefined
        ? []
        : [
            `The hollow point, ${formatCount(borrowed.official)} for ${formatFinancialYear(borrowed.year)}, rests on an ambiguous sentence in the ${borrowed.statedIn} statement.`,
          ]),
      `Any count over time made from returns is too low before ${String(keptFrom(register))}, and rises too steeply, for the same reason.`,
    ].join(" ");
  }
</script>

<Frame
  {title}
  deck="Firms on the register at each 31 March: the Registrar's own count, from the statements of accounts, against the firms that still have a published profile and were, by its dates, on the register that day."
  {load}
  what="the statements of accounts and the profiles"
  height="360px"
>
  {#snippet children(register: Register)}
    <Chart {register} />
    <p class="max-w-4xl text-xs text-secondary">{caveat(register)}</p>
  {/snippet}
  {#snippet table(register: Register)}
    <TableView summary="{register.years.length} years">
      <thead>
        <tr>
          <th>31 March</th>
          <th class="text-left">Financial year</th>
          <th>Official</th>
          <th>Profiles</th>
          <th>Gap</th>
          <th>Gap share</th>
          <th>Official change</th>
          <th class="text-left">Stated in</th>
          <th>Named in file</th>
          <th>No profile now</th>
          <th>Counted, not in file</th>
          <th>Dated later</th>
        </tr>
      </thead>
      <tbody>
        {#each register.years as y (y.year)}
          <tr>
            <td>{formatDay(y.day)}</td>
            <td class="text-left">{formatFinancialYear(y.year)}</td>
            <td>{formatCount(y.official)}</td>
            <td>{formatCount(y.profiles)}</td>
            <td>{y.missing < 0 ? formatSigned(y.missing) : formatCount(y.missing)}</td>
            <td>{y.missing > 0 ? formatShare(y.missing, y.official) : "–"}</td>
            <td>{y.change === undefined ? "–" : formatSigned(y.change)}</td>
            <td class="text-left">{y.statedIn}</td>
            <td>{y.file ? formatCount(y.file.names) : "–"}</td>
            <td>{y.file ? formatCount(y.file.withoutProfile) : "–"}</td>
            <td>{y.file ? formatCount(y.file.countedNotNamed) : "–"}</td>
            <td>{formatCount(y.datedLater)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
