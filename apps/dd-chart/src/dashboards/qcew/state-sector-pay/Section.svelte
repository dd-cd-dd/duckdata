<script lang="ts">
  import { formatRatio } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadSpread, type Row, type Spread } from "./load";

  const load = loadSpread();
  let year = $state("the latest full year");
  load.then(
    (s) => (year = String(s.year)),
    () => undefined,
  );

  const fold = (r: Row): number => (r.cells.at(-1)?.ratio ?? 1) / (r.cells[0]?.ratio ?? 1);
  function rows(s: Spread) {
    const mark = s.states.find((st) => st.fips === marked.state);
    return [...s.sectors, ...s.summary].map((r) => {
      const [lo, hi] = [r.cells[0], r.cells.at(-1)];
      const mine = r.cells.find((c) => c.state.fips === marked.state);
      return {
        key: r.code,
        cells: [
          r.label,
          lo ? `${formatRatio(lo.ratio)} ${lo.state.abbr}` : "",
          formatRatio(r.p10),
          formatRatio(r.p90),
          hi ? `${formatRatio(hi.ratio)} ${hi.state.abbr}` : "",
          formatRatio(fold(r), 1),
          ...(mark === undefined ? [] : [mine ? formatRatio(mine.ratio) : "–"]),
        ],
      };
    });
  }
</script>

<Section
  title="Where you work matters far more in some sectors than in others"
  deck="Each tick is a state's private pay per job in {year} against the sector's national average; bands hold the middle 80% of states. The last rows split a state's gap into what its sectors pay and which sectors it has."
  {load}
  what="private pay by state and sector"
  height="678px"
>
  {#snippet children(spread: Spread)}
    <label class="flex items-center gap-2 text-[13px]">
      Mark a state here and in the charts below
      <select bind:value={marked.state} class="rounded border border-axis px-1.5 py-0.5">
        <option value="">None</option>
        {#each spread.states as s (s.fips)}
          <option value={s.fips}>{s.name}</option>
        {/each}
      </select>
    </label>
    <Chart {spread} bind:pinned={marked.state} />
  {/snippet}
  {#snippet table(spread: Spread)}
    <TableView
      summary="{spread.sectors.length + 3} rows"
      columns={[
        "Row",
        "Lowest",
        "10th pct",
        "90th pct",
        "Highest",
        "Highest / lowest",
        ...(marked.state === ""
          ? []
          : [spread.states.find((s) => s.fips === marked.state)?.name ?? ""]),
      ]}
      rows={rows(spread)}
    />
  {/snippet}
</Section>
