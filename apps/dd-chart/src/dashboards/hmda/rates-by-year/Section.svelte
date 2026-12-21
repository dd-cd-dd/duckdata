<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { loadYears } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatRate, loadSpread, type Spread } from "./load";

  // One query per year, all read at once, each year drawn newest first.
  let years = $state.raw<readonly number[]>([]);
  let spreads = $state.raw<ReadonlyMap<number, Spread>>(new Map());
  let reading = $state<number>();
  let failed = $state("");

  async function start() {
    try {
      years = (await loadYears()).map((y) => y.year);
      // Every year's read starts now (its bytes are fetched in parallel); they are drawn in order.
      const loads = years.toReversed().map((year) => {
        const load = loadSpread(year);
        load.catch(() => undefined);
        return { year, load };
      });
      for (const { year, load } of loads) {
        reading = year;
        spreads = new Map([...spreads, [year, await load]]);
      }
    } catch (error: unknown) {
      failed = `Could not read the ${reading === undefined ? "years" : `${String(reading)} rates`}: ${String(error)}`;
    } finally {
      reading = undefined;
    }
  }

  const all = $derived(years.flatMap((y) => spreads.get(y) ?? []));
</script>

<Section
  title="Mortgage rates fell to 3% in 2021, then more than doubled"
  deck="Interest rates on 30-year mortgages. Each spike is one exact rate, as tall as its share of the year's loans; the bar beneath spans the middle half, the dot is the median."
  start={() => void start()}
>
  {#if failed !== ""}
    <p class="on-white rounded px-2 py-1 text-sm break-words text-red-700">{failed}</p>
  {/if}
  <Key
    items={[
      { label: "On an eighth of a point (6.625%)", colour: palette.categorical[0] },
      { label: "Just under a half or whole point (6.49%, 5.99%)", colour: palette.categorical[1] },
      { label: "Anything else", colour: ink.axis },
    ]}
    mark="square"
    label="Spike colours"
  />
  <Chart {years} {spreads} {reading} />
  {#snippet table()}
    {#if reading !== undefined}
      <p class="text-sm text-secondary">
        Reading the 30-year rates, newest year first: {reading} ({all.length + 1} of {years.length}),
        each about 20 MB of one table.
      </p>
    {:else if all.length > 0}
      <TableView summary="{all.length} years">
        <thead>
          <tr class={TABLE.head}>
            {#each ["Year", "30-year loans", "25th", "Median", "75th", "Most common", "On an eighth", "Just under", "Off the axis"] as label, i (label)}
              <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each all as s (s.year)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{s.year}</td>
              {#each [formatCount(s.loans), formatRate(s.q1), formatRate(s.median), formatRate(s.q3), `${formatRate(s.mode.milli)} (${formatPercent(s.mode.loans / s.loans, 1)})`, formatPercent(s.shares.eighth, 1), formatPercent(s.shares.under, 1), formatPercent(s.outside, 1)] as value, i (i)}
                <td class={TABLE.num}>{value}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
