<script lang="ts">
  import { STATES } from "../data";
  import { formatDollars, formatRatio } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadSpread, type Cell, type Spread } from "./load";

  const load = loadSpread();
  const mark = $derived(STATES.get(marked.state));
  const cellText = (c?: Cell) => (c ? `${formatRatio(c.ratio)} ${c.state.abbr}` : "–");
</script>

<Section
  title="Where you work matters far more in some sectors than in others"
  deck={(spread?: Spread) =>
    `Each tick is a state's private pay per job against the sector's national average${spread ? ` in ${String(spread.year)}` : ""}; bands hold the middle 80% of states. States with under 1,000 jobs in a sector, or withheld figures, are left out. The last two rows split a state's gap into what its sectors pay and which sectors it has${spread ? `, for the ${String(spread.summary.at(-1)?.cells.length ?? 0)} states with little withheld` : ""}.`}
  {load}
  what="private pay by state and sector"
  height="678px"
>
  {#snippet children(spread: Spread)}
    <label class="flex items-center gap-2 text-[13px]">
      Mark a state here and in the charts below
      <select bind:value={marked.state} class="rounded border border-axis px-1.5 py-0.5">
        <option value="">None</option>
        {#each STATES.values() as s (s.fips)}
          <option value={s.fips}>{s.name}</option>
        {/each}
      </select>
    </label>
    <Chart {spread} bind:pinned={marked.state} />
  {/snippet}
  {#snippet table({ sectors, summary }: Spread)}
    <TableView
      summary="{sectors.length + summary.length} rows"
      columns={[
        "Row",
        "National pay",
        "Lowest",
        "10th pct",
        "90th pct",
        "Highest",
        "90th / 10th",
        ...(mark ? [mark.name] : []),
      ]}
      rows={[...sectors, ...summary].map((r) => {
        const mine = r.cells.find((c) => c.state === mark);
        return {
          key: r.label,
          cells: [
            r.label,
            // The within row has no one national figure: each state's is its own sector mix's.
            r.kind === "within" ? "–" : formatDollars(r.cells[0]?.base ?? 0),
            cellText(r.cells[0]),
            formatRatio(r.p10),
            formatRatio(r.p90),
            cellText(r.cells.at(-1)),
            formatRatio(r.p90 / r.p10),
            ...(mark ? [mine ? formatRatio(mine.ratio) : "–"] : []),
          ],
        };
      })}
    />
  {/snippet}
</Section>
