<script lang="ts">
  // The enforcement side of the register, as far as the lake holds it: the penalties the
  // Registrar's statements of accounts name, and the yearly counts that go on after the names stop.
  // The title and the caveat are written from the rows read.
  import { EARLIEST_CEASED, toDate } from "../data";
  import { formatCount, formatDay, formatGbp, formatMonth, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FAULTS, loadEnforcement, soleYearOf, type Enforcement, type Year } from "./load";

  const load = loadEnforcement();

  /** A day's month in full: "March 2020". */
  const longMonth = new Intl.DateTimeFormat("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
  /** A small count in words, as a title wants it between two numerals. */
  const inWords = (n: number): string =>
    ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] ??
    formatCount(n);
  /** What the statements print: it does not say whose money the pounds collected were. */
  const headline = (e: Enforcement): string =>
    `The Registrar's accounts name ${plural(e.penalties.length, "penalty", "penalties")} on ${plural(e.firms, "firm")}, the last in ${longMonth.format(toDate(e.last.day))}${
      e.unnamed === undefined
        ? ""
        : `; the statements of the ${inWords(e.unnamed.years.length)} ${e.unnamed.years.length === 1 ? "year" : "years"} since count ${plural(e.unnamed.notices, "notice")} of intention and ${formatGbp(e.unnamed.collected)} collected, and name no firm`
    }`;
  // No numbers until the lake is read, and none if it cannot be.
  let title = $state(
    "The penalties the Registrar's accounts name, and the counts that go on after the names stop",
  );
  load.then(
    (e) => {
      title = headline(e);
    },
    () => undefined,
  );

  const orNotStated = (value: number | undefined, format: (v: number) => string): string =>
    value === undefined ? "not stated" : format(value);
  /** The years of `picked` as runs of `all`: "2015-16 to 2017-18", "2015-16 and 2017-18 to 2019-20". */
  function spans(all: readonly Year[], picked: (y: Year) => boolean): string {
    const runs = all
      .reduce<Year[][]>((done, y, i) => {
        if (!picked(y)) return done;
        const run = done.at(-1);
        return run !== undefined && run.at(-1) === all[i - 1]
          ? [...done.slice(0, -1), [...run, y]]
          : [...done, [y]];
      }, [])
      .map((run) =>
        run.length > 1
          ? `${run[0]?.label ?? ""} to ${run.at(-1)?.label ?? ""}`
          : (run[0]?.label ?? ""),
      );
    return runs.length > 1
      ? `${runs.slice(0, -1).join(", ")} and ${runs.at(-1) ?? ""}`
      : (runs[0] ?? "");
  }
  /** The year whose statement the knowledge base reads as giving no reason for its count of notices. */
  const UNEXPLAINED = "2020-21";

  /** What a reader needs to read the chart right, in the lake's own numbers. */
  function caveat(e: Enforcement): string {
    const referring = spans(e.years, (y) => y.refersToWebsite);
    const bulk = spans(e.years, (y) => y.saysTheBulk);
    const unstated = spans(e.years, (y) => y.year <= e.last.year && y.notices === undefined);
    const unheld = e.years.filter((y) => !y.ownStatement);
    // Money owed when the names stop and gone a year on was very probably paid in that year.
    const lastNamed = e.years.find((y) => y.year === e.last.year);
    const next = e.unnamed?.years[0];
    const carried =
      lastNamed?.owed !== undefined &&
      lastNamed.owed > 0 &&
      next?.owed !== undefined &&
      next.owed < lastNamed.owed
        ? `: ${formatGbp(lastNamed.owed)} was owed at ${formatDay(lastNamed.end)}, in the last year that names firms, and ${next.owed === 0 ? "nothing" : formatGbp(next.owed)} a year later, so the ${formatGbp(next.collected)} of ${next.label} very probably includes it`
        : "";
    const peak = e.years.reduce((a, y) => ((y.notices ?? 0) > (a.notices ?? 0) ? y : a));
    return [
      "The chart shows what the statements of accounts print, not all enforcement.",
      ...(referring === ""
        ? []
        : [
            `Those of ${referring} say that details of all civil penalties are published on the Registrar's website, and that site is not in the lake: a year with no name here is not a year with no fine.`,
          ]),
      `A notice of intention is the step before a penalty, not a penalty${bulk === "" ? "" : ` (“the bulk” led to one, the statements of ${bulk} say)`}, so notices and penalties are not to be added.`,
      `Pounds collected is cash received in the year, not the sum imposed, and can be for an older penalty${carried}.`,
      ...(unstated === "" && unheld.length === 0
        ? []
        : [
            `The earlier years have gaps too: ${[
              ...unheld.map(
                (y) =>
                  `the ${y.label} statement is not in the lake (${formatGbp(y.collected)} was collected that year, the ${y.statedIn} one says)`,
              ),
              ...(unstated === "" ? [] : [`no statement gives the notices of ${unstated}`]),
            ].join(", and ")}.`,
          ]),
      ...(peak.notices === undefined || peak.label !== UNEXPLAINED
        ? []
        : [
            `The ${peak.label} statement does not explain its ${formatCount(peak.notices)} notices, the most of any year.`,
          ]),
      "Nothing here says whether penalties deter.",
    ].join(" ");
  }
</script>

<Frame
  {title}
  deck="Each penalty that one of the Registrar's statements of accounts names, by its day and its sum, over the notices of intention to issue a penalty that the statements count for each financial year. They are the only record of enforcement in the lake, and cannot say who was fined once they stop naming firms."
  {load}
  what="the penalties and counts in the statements of accounts"
  height="590px"
>
  {#snippet children(e: Enforcement)}
    <Chart enforcement={e} />
    <p class="max-w-4xl text-xs text-secondary">{caveat(e)}</p>
  {/snippet}
  {#snippet table(e: Enforcement)}
    <TableView summary={plural(e.penalties.length, "named penalty", "named penalties")}>
      <thead>
        <tr>
          <th>Issued</th>
          <th class="text-left">Firm, as the statement names it</th>
          <th>£</th>
          <th class="text-left">Kind of fault</th>
          <th class="text-left">Fault</th>
          <th class="text-left">Return concerned</th>
          <th class="text-left">Statement</th>
          <th>Page</th>
          <th class="text-left"
            >Register entry today (it drops firms that left before {formatMonth(
              EARLIEST_CEASED,
            )})</th
          >
          <th class="text-left">The statement's sentence</th>
        </tr>
      </thead>
      <tbody>
        {#each e.penalties as p (`${p.firm} ${String(p.day)}`)}
          {@const sole = soleYearOf(e, p)}
          <tr class="align-top">
            <td class="whitespace-nowrap">{formatDay(p.day)}</td>
            <td class="min-w-44 text-left">{p.firm}</td>
            <td
              >{p.amount === undefined
                ? "not given"
                : formatCount(p.amount)}{#if sole !== undefined}<span
                  class="block w-40 text-secondary"
                  >the only penalty the statements count in {sole.label}, when {formatGbp(
                    sole.collected,
                  )} was collected</span
                >{/if}</td
            >
            <td class="min-w-36 text-left"
              >{FAULTS[p.fault].label}{p.both ? ", and a return incomplete" : ""}</td
            >
            <td class="min-w-44 text-left">{p.reason}</td>
            <td class="text-left whitespace-nowrap"
              >{p.returnQuarter === undefined ? "–" : formatQuarter(p.returnQuarter)}</td
            >
            <td class="text-left whitespace-nowrap">{p.statement}</td>
            <td>{p.page}</td>
            <td class="text-left"
              >{p.entry === undefined
                ? "none under this name"
                : `${p.entry.name}${p.entry.current ? "" : " (ceased)"}`}</td
            >
            <td class="min-w-96 text-left">{p.quote}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary={plural(e.years.length, "financial year")}>
      <thead>
        <tr>
          <th>Financial year</th>
          <th>Notices of intention</th>
          <th>Penalties counted</th>
          <th>Penalties named</th>
          <th>Collected, £</th>
          <th>Owed at year end, £</th>
          <th>Registrants at 31 March</th>
          <th class="text-left">Details of penalties</th>
        </tr>
      </thead>
      <tbody>
        {#each e.years as y (y.year)}
          <tr>
            <td>{y.label}</td>
            <td>{orNotStated(y.notices, formatCount)}</td>
            <td>{orNotStated(y.counted, formatCount)}</td>
            <td>{y.ownStatement ? formatCount(y.named) : "no statement in the lake"}</td>
            <td>{formatCount(y.collected)}</td>
            <td>{orNotStated(y.owed, formatCount)}</td>
            <td>{formatCount(y.registrants)}</td>
            <td class="text-left"
              >{!y.ownStatement
                ? `not known: figures from the ${y.statedIn} statement`
                : y.refersToWebsite
                  ? "on the Registrar's website, the statement says"
                  : y.named > 0
                    ? "in the statement"
                    : "–"}</td
            >
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
