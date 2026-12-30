<script lang="ts">
  // Which firms leave the register, in the one stretch where it records leaving: the filers of one
  // quarter, each followed to its ceasing day or to the crawl. The only section about departures.
  // The title, deck and note are written from what the chart draws (words.ts).
  import { formatCount, formatDay, formatPercent, formatQuarterMonths, plural } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    COHORTS,
    COHORT_KEYS,
    QUARTER,
    firmsOf,
    leaversOf,
    leftOf,
    loadLeaving,
    type Cohort,
    type Leaving,
  } from "./load";
  import { deck, note, title } from "./words";

  const load = loadLeaving();
  const MONTHS = formatQuarterMonths(QUARTER);
  let cohort = $state<Cohort>("all");
  /** What was read, for the words and the counts in the choices; the Frame says so if the read fails. */
  let loaded = $state.raw<Leaving>();
  void load.then(
    (leaving) => (loaded = leaving),
    () => undefined,
  );

  const options = $derived(
    COHORT_KEYS.map((value) => ({
      value,
      label:
        loaded === undefined
          ? COHORTS[value].label
          : `${COHORTS[value].label} (${formatCount(firmsOf(loaded.cohorts[value]))})`,
    })),
  );
  const share = (part: number, total: number): string =>
    total === 0 ? "–" : formatPercent(part / total);
  const backOf = (leaving: Leaving, key: Cohort): number =>
    leaversOf(leaving.cohorts[key]).filter((firm) => firm.back !== undefined).length;
</script>

<Frame
  title={title(loaded, cohort)}
  deck={deck(loaded)}
  {load}
  what="returns for {MONTHS}"
  height="372px"
  note={note(loaded, cohort)}
>
  {#snippet controls()}
    <RadioGroup label="Firms" {options} bind:value={cohort} />
  {/snippet}
  {#snippet children(leaving: Leaving)}
    <Chart {leaving} {cohort} />
  {/snippet}
  {#snippet table(leaving: Leaving)}
    <TableView summary="4 kinds of return, for all firms and each side of 2024">
      <thead>
        <tr>
          <th>Which firms</th>
          <th class="text-left">Return for {MONTHS}</th>
          <th>Firms</th>
          <th>Left by {formatDay(leaving.crawled)}</th>
          <th>Share</th>
          <th>Left on {formatDay(leaving.commonest)}</th>
          <th>Left, and back as a new entry</th>
        </tr>
      </thead>
      <tbody>
        {#each COHORT_KEYS as key (key)}
          {@const bands = leaving.cohorts[key]}
          {#each bands as band (band.key)}
            <tr>
              <td class="first-letter:uppercase">{band === bands[0] ? COHORTS[key].label : ""}</td>
              <td class="text-left">{band.long}</td>
              <td>{formatCount(band.firms.length)}</td>
              <td>{formatCount(band.left)}</td>
              <td>{share(band.left, band.firms.length)}</td>
              <td>{formatCount(band.onCommonest)}</td>
              <td>
                {formatCount(
                  band.firms.slice(0, band.left).filter((firm) => firm.back !== undefined).length,
                )}
              </td>
            </tr>
          {/each}
          <tr class="font-semibold">
            <td></td>
            <td class="text-left">any</td>
            <td>{formatCount(firmsOf(bands))}</td>
            <td>{formatCount(leftOf(bands))}</td>
            <td>{share(leftOf(bands), firmsOf(bands))}</td>
            <td>{formatCount(bands.reduce((sum, band) => sum + band.onCommonest, 0))}</td>
            <td>{formatCount(backOf(leaving, key))}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
    <TableView summary="{plural(firmsOf(leaving.cohorts.all), 'firm')}, leavers first">
      <thead>
        <tr>
          <th>Firm</th>
          <th>Clients named</th>
          <th>Registered since</th>
          <th>Left the register</th>
          <th class="text-left">Back as a new entry</th>
          <th class="text-left">Registrar’s note on a leaver</th>
        </tr>
      </thead>
      <tbody>
        {#each leaving.cohorts.all
          .flatMap((band) => band.firms)
          .toSorted((a, b) => (a.ceased ?? Infinity) - (b.ceased ?? Infinity)) as firm (firm.id)}
          <tr>
            <td>{firm.name}</td>
            <td>{firm.clients === 0 ? "nil" : formatCount(firm.clients)}</td>
            <td class="whitespace-nowrap">{formatDay(firm.registered)}</td>
            <td class="whitespace-nowrap">
              {firm.ceased === undefined ? "still registered" : formatDay(firm.ceased)}
            </td>
            <td class="text-left">
              {firm.back === undefined ? "" : `${formatDay(firm.back.on)}, ${firm.back.name}`}
            </td>
            <td class="text-left">{firm.ceased === undefined ? "" : firm.note}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
