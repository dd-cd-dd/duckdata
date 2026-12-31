<script lang="ts">
  // When LEIs were issued and what is left of each wave. The dates of the rules are typed in (RULES
  // and NOTES of load.ts); every count and share in the words comes from what the chart draws, and
  // the title as measured on 30 December 2026 stands in until that is read.
  import { formatCount, formatPercent, formatPercentWhole } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    LARGE,
    MIFID,
    formatQuarter,
    loadGrowth,
    quarterAt,
    quarterYear,
    type Growth,
    type Row,
  } from "./load";

  let { position }: { position: number } = $props();

  const load = loadGrowth();
  /** The model once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Growth>();
  void load.then(
    (model) => (read = model),
    () => undefined,
  );

  /** The rule is named while the busiest quarter is still the last before MiFID II. */
  const title = $derived.by(() => {
    if (read === undefined)
      return "392,365 LEIs were issued in the quarter before the EU's MiFID II rules; 48% are current today";
    const { peak } = read.world;
    const before = Math.floor(quarterAt(MIFID.day)) === peak.quarter + 1;
    return `${formatCount(peak.issued)} LEIs were issued in ${before ? "the quarter before the EU's MiFID II rules" : formatQuarter(peak.quarter)}; ${formatPercentWhole(peak.current / peak.issued)} are current today`;
  });
  const deck = `A column is the LEIs issued in one quarter, coloured by status today; below the world, jurisdictions with over ${formatCount(LARGE)}, each on its own scale, in order of busiest quarter`;
  const note = $derived(
    `Status is that of ${read?.asOf ?? "30 December 2026"}, not a history: a lapsed LEI was not renewed, but its holder may be in business. Few LEIs issued in ${String(read?.year ?? 2026)} have come due for renewal yet, so nearly all are current.`,
  );

  /** What the title, deck and note have no room for: what the states hold, the typed-in rules, and what else was found. */
  function words(model: Growth): { caption: string[]; detail: string[] } {
    const of = (country: string): Row | undefined =>
      model.countries.find((c) => c.country === country);
    const [uk, china, india] = [of("GB"), of("CN"), of("IN")];
    const { peak } = model.world;
    const wave = uk?.quarters.find((q) => q.quarter === peak.quarter);
    return {
      caption: [
        `Current is ISSUED, with the few LEIs on their way to another issuer or to the archive. Lapsed is LAPSED. Ended is RETIRED, DUPLICATE and ANNULLED. A jurisdiction is a country or territory, its states and provinces included; quarters are in UTC. The world has every LEI, also those of the jurisdictions with no row of their own: ${formatPercentWhole(1 - model.countries.reduce((sum, c) => sum + c.total.issued, 0) / model.world.total.issued)} of all.`,
        "The dates of the rules are typed in, from ESMA, the CSSF and the FSMA (EU), the CFTC (United States), the Reserve Bank of India and, for China's goal, GLEIF. They stand beside the waves; the data does not say why an LEI was asked for.",
      ],
      detail: [
        ...(uk === undefined || wave === undefined || model.trusts.issued === 0
          ? []
          : [
              `Of the ${formatCount(wave.issued)} UK LEIs of ${formatQuarter(peak.quarter)}, ${formatCount(model.trusts.issued)} give a trust as their legal form, and ${formatPercentWhole(model.trusts.lapsed / model.trusts.issued)} of those have lapsed; of the others, ${formatPercentWhole((wave.lapsed - model.trusts.lapsed) / (wave.issued - model.trusts.issued))}.`,
            ]),
        ...(china === undefined || model.china.day === ""
          ? []
          : [
              `China's 100,000th LEI by issue date came on ${model.china.day}, a day with ${formatCount(model.china.that_day)}. Only ${formatCount(model.china.later)} were issued in the years after, and ${formatPercent(china.total.lapsed / china.total.issued)} of all ${formatCount(china.total.issued)} have lapsed.`,
            ]),
        ...(india === undefined
          ? []
          : [
              `India's share of current LEIs is high in part because they are young: ${formatPercentWhole(1 - india.quarters.filter((q) => quarterYear(q.quarter) < model.year - 2).reduce((sum, q) => sum + q.issued, 0) / india.total.issued)} were issued since the start of ${String(model.year - 2)}. An older wave has had more renewals to miss, so shares compare best within one quarter.`,
            ]),
      ],
    };
  }
</script>

<Frame kind="gleif" {position} {title} {deck} {load} what="LEIs by quarter" height="845px" {note}>
  {#snippet children(model: Growth)}
    <Chart {model} />
  {/snippet}
  {#snippet table(model: Growth)}
    <TableView
      summary="the world and {formatCount(model.countries.length)} jurisdictions"
      {...words(model)}
    >
      <thead>
        <tr>
          <th>Jurisdiction</th>
          <th>LEIs</th>
          <th>Current</th>
          <th>Lapsed</th>
          <th>Ended</th>
          <th>Current, of those before {model.year}</th>
          <th>Busiest quarter</th>
          <th>Issued in it</th>
          <th>Of those, current</th>
          <th>Of those, lapsed</th>
        </tr>
      </thead>
      <tbody>
        {#each [model.world, ...model.countries] as row (row.country)}
          <tr>
            <td class="whitespace-nowrap">{row.name}</td>
            <td>{formatCount(row.total.issued)}</td>
            <td>{formatCount(row.total.current)}</td>
            <td>{formatCount(row.total.lapsed)}</td>
            <td>{formatCount(row.total.ended)}</td>
            <td>{formatPercent(row.due.current / row.due.issued)}</td>
            <td>{formatQuarter(row.peak.quarter)}</td>
            <td>{formatCount(row.peak.issued)}</td>
            <td>{formatPercent(row.peak.current / row.peak.issued)}</td>
            <td>{formatPercent(row.peak.lapsed / row.peak.issued)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
