<script lang="ts">
  // Enforcement, as far as the data holds it: the penalties the Registrar's statements of accounts
  // name, against the most the law allows, over the pounds collected each year, which go on after
  // the statements stop naming firms.
  import { MAX_PENALTY_GBP } from "../data";
  import {
    capital,
    formatCount,
    formatDay,
    formatFinancialYear,
    formatGbp,
    inWords,
    plural,
    typedIn,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadEnforcement, type Enforcement } from "./load";

  const load = loadEnforcement();

  const collected = "Pounds collected are cash received in the year, not sums imposed.";
  function note({ years }: Enforcement): string {
    const silent = years.filter((y) => y.silent);
    const website = silent.filter((y) => y.website).length;
    if (silent[0] === undefined || website === 0) return collected;
    return `${capital(inWords(website))} of the ${inWords(silent.length)} statements from ${formatFinancialYear(silent[0].year)} on say that details of all civil penalties are on the Registrar's website, which this data does not hold. ${collected}`;
  }
  function caption({ penalties, years }: Enforcement): string[] {
    const pounds = penalties.reduce((sum, p) => sum + (p.amount ?? 0), 0);
    const unpriced = penalties.filter((p) => p.amount === undefined).length;
    const firms = new Set(penalties.map((p) => p.firm)).size;
    return [
      `The ${plural(penalties.length, "penalty", "penalties")} that a statement of accounts names, on ${plural(firms, "firm")}, come to ${formatGbp(pounds)}${unpriced === 0 ? "" : `, with ${inWords(unpriced)} sum not given`}. The page is that of the statement's PDF.`,
      `Pounds collected in each financial year, and in brackets the notices of intention to issue a penalty, the step before one: ${years.map((y) => `${formatFinancialYear(y.year)} ${formatGbp(y.collected)} (${y.notices === undefined ? "not stated" : formatCount(y.notices)})`).join(", ")}.`,
      `The maximum of ${formatGbp(MAX_PENALTY_GBP.pounds)} is ${typedIn(MAX_PENALTY_GBP)}, from ${MAX_PENALTY_GBP.from}.`,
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
      caption={caption(e)}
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
