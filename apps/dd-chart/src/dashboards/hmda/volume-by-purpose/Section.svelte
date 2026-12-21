<script lang="ts">
  import { loadYears } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { PURPOSES, loadOriginations, readingOrder, type Column } from "./load";

  // The filers' yearly totals draw the frame; then each year's loans fill in, in reading order.
  let columns = $state.raw<readonly Column[]>([]);
  let reading = $state<number>();
  let failed = $state("");

  async function start() {
    let what = "which years HMDA holds";
    try {
      const years = await loadYears();
      columns = years.map((y) => ({ ...y, originations: undefined }));
      // Every year's read starts now (its bytes are fetched in parallel); they are drawn in order.
      const loads = readingOrder(years).map((year) => {
        const load = loadOriginations(year);
        load.catch(() => undefined);
        return { year, load };
      });
      for (const { year, load } of loads) {
        reading = year;
        what = `${String(year)}'s loans`;
        const originations = await load;
        columns = columns.map((c) => (c.year === year ? { ...c, originations } : c));
      }
    } catch (error: unknown) {
      failed = `Could not read ${what}: ${String(error)}`;
    } finally {
      reading = undefined;
    }
  }

  const loaded = $derived(columns.filter((c) => c.originations !== undefined));
  const done = $derived(columns.length > 0 && loaded.length === columns.length);
</script>

<Section
  title="Refinancing surged in 2020 and 2021, then collapsed"
  deck="Home loans made each year, by what they were for."
  start={() => void start()}
>
  <Key
    items={PURPOSES.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
    mark="square"
    label="Loan purposes, top of the stack first"
  />
  {#if loaded.length === 0}
    <Pending
      height="h-[340px] sm:h-[400px]"
      label={reading === undefined
        ? "Reading which years HMDA holds…"
        : `Reading ${String(reading)}'s originations (about 10 MB a year; the other years follow)…`}
      error={failed}
    />
  {:else}
    {#if failed !== ""}
      <p class="on-white rounded px-2 py-1 text-sm break-words text-red-700">{failed}</p>
    {/if}
    <Chart {columns} waiting={failed === ""} />
  {/if}
  {#snippet table()}
    {#if reading !== undefined && loaded.length > 0}
      <p class="text-sm text-secondary">
        Reading {reading}'s loans ({loaded.length + 1} of {columns.length} years)…
      </p>
    {/if}
    {#if done}
      <TableView summary="{columns.length} years">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Year</th>
            {#each PURPOSES as purpose (purpose.key)}
              <th class={TABLE.thNum} title={purpose.gloss}>{purpose.label}</th>
            {/each}
            <th class={TABLE.thNum}>Originated</th>
            <th class={TABLE.thNum}>All records</th>
          </tr>
        </thead>
        <tbody>
          {#each columns as c (c.year)}
            {@const o = c.originations ?? { bands: [], total: 0 }}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{c.year}</td>
              {#each PURPOSES as purpose, b (purpose.key)}
                {@const n = o.bands[b] ?? 0}
                <td class={TABLE.num}>
                  {formatCompact(n)} <span class={TABLE.aside}>{formatPercent(n / o.total)}</span>
                </td>
              {/each}
              <td class={TABLE.num}>{formatCompact(o.total)}</td>
              <td class={TABLE.num}>{formatCompact(c.records)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
