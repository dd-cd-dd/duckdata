<script lang="ts">
  // Enforcement, as far as the data holds it: the penalties the Registrar's statements of accounts
  // name, against the most the law allows, over the pounds collected each year, which go on after
  // the statements stop naming firms.
  import { MAX_PENALTY_GBP } from "../data";
  import {
    capital,
    formatCount,
    formatDay,
    formatGbp,
    inWords,
    listed,
    plural,
    typedIn,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadEnforcement, type Enforcement } from "./load";

  const load = loadEnforcement();

  const CASH = "Pounds collected are cash received in the year, not sums imposed.";
  const note = (e: Enforcement): string =>
    e.silent === undefined
      ? CASH
      : `From ${e.silent.years[0].label} no statement names a firm${e.silent.website === undefined ? "" : `: ${inWords(e.silent.website.years.length)} say the details are on the Registrar's website, which this data does not hold`}. ${CASH}`;
  /**
   * What the picture leaves out or cannot hold. Above the table: what the rows are, the statement
   * that is not held and the fact typed in. Under it: the pounds and the notices year by year.
   */
  function words(e: Enforcement): string[] {
    const top = e.years.reduce((a, y) => (y.collected > a.collected ? y : a));
    const unheld = e.years.filter((y) => !y.ownStatement);
    const unpriced = e.penalties.filter((p) => p.amount === undefined).length;
    return [
      `The ${plural(e.penalties.length, "penalty", "penalties")} that a statement of accounts names, on ${plural(e.firms, "firm")}, each with the page of the statement's PDF. ${capital(inWords(e.usualReason.times))} were for: ${e.usualReason.reason}. Together they come to ${formatGbp(e.namedPounds)}${unpriced === 0 ? "" : `, with ${inWords(unpriced)} sum not given`}; ${top.label} alone collected ${formatGbp(top.collected)}.`,
      `${unheld.map((y) => `The ${y.label} statement is not held: its pounds are from the ${y.statedIn} statement, and nothing could name its penalties. `).join("")}The maximum of ${formatGbp(MAX_PENALTY_GBP.pounds)} is ${typedIn(MAX_PENALTY_GBP)}, from ${MAX_PENALTY_GBP.from}.`,
      `Pounds collected in penalties by financial year: ${e.years.map((y) => `${y.label} ${formatGbp(y.collected)}`).join(", ")}.`,
      `Notices of intention to issue a penalty by financial year, which are not drawn (a notice is a step before a penalty, not one): ${e.years.map((y) => `${y.label} ${y.notices === undefined ? "not stated" : formatCount(y.notices)}`).join(", ")}${e.silent === undefined ? "" : `; ${formatCount(e.silent.notices)} in the ${inWords(e.silent.years.length)} years from ${e.silent.years[0].label}`}.`,
      ...(e.silent?.website === undefined
        ? []
        : [
            `The statements of ${listed(e.silent.website.years.map((y) => y.label))} say: “${e.silent.website.sentence}”`,
          ]),
    ];
  }
</script>

<Frame
  position={10}
  title="The penalties the Registrar's accounts name, against the maximum in law"
  finding={(e: Enforcement) =>
    `${capital(inWords(e.usual.times))} of the ${formatCount(e.penalties.length)} penalties the Registrar's accounts name were ${formatGbp(e.usual.amount)}; the maximum is ${formatGbp(MAX_PENALTY_GBP.pounds)}`}
  deck="Each dot is a civil penalty that a statement of accounts names, by the day it was issued and its sum, above the pounds collected in penalties each financial year."
  {load}
  what="the penalties and pounds in the statements of accounts"
  height="360px"
  {note}
>
  {#snippet children(e: Enforcement)}
    <Chart enforcement={e} />
  {/snippet}
  {#snippet table(e: Enforcement)}
    <TableView
      summary={plural(e.penalties.length, "named penalty", "named penalties")}
      caption={words(e)}
    >
      <thead>
        <tr>
          <th>Firm, as the statement names it</th>
          <th>Day issued</th>
          <th>Sum, £</th>
          <th class="text-left">What for</th>
          <th class="text-left">Statement</th>
          <th>Page</th>
        </tr>
      </thead>
      <tbody>
        {#each e.penalties as p (`${p.firm} ${String(p.day)}`)}
          <tr class="align-top">
            <td class="min-w-44">{p.firm}</td>
            <td class="whitespace-nowrap">{formatDay(p.day)}</td>
            <td>{p.amount === undefined ? "not given" : formatCount(p.amount)}</td>
            <td class="min-w-44 text-left">{p.reason}</td>
            <td class="text-left whitespace-nowrap">{p.statement}</td>
            <td>{p.page}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
