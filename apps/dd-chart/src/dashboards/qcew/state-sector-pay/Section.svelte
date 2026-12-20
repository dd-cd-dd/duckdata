<script lang="ts">
  import { formatChange, formatCount, formatRatio } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MIN_JOBS, loadSpread, type Row, type Spread } from "./load";

  const load = loadSpread();

  const fold = (r: Row): number => (r.cells.at(-1)?.ratio ?? 1) / (r.cells[0]?.ratio ?? 1);
  const ends = (r: Row): string =>
    `${r.cells[0]?.state.name ?? ""} to ${r.cells.at(-1)?.state.name ?? ""}`;
  /** The lowest and highest state on a row, as gaps on the national figure: "−33% to +54%". */
  const range = (r: Row): string =>
    `${formatChange((r.cells[0]?.ratio ?? 1) - 1, 0)} to ${formatChange((r.cells.at(-1)?.ratio ?? 1) - 1, 0)}`;

  function takeaway(s: Spread): string {
    const [wide, narrowest] = [s.sectors[0], s.sectors.at(-1)];
    const [total, within, mix] = s.summary;
    if (wide === undefined || narrowest === undefined) return "";
    return `Pay in ${wide.label.toLowerCase()} runs ${formatRatio(fold(wide), 1)} from ${ends(wide)}; in ${narrowest.label.toLowerCase()} only ${formatRatio(fold(narrowest), 1)}. A state's overall gap, ${range(total)}, is mostly what it pays within sectors (${range(within)}); its mix of sectors moves it only ${range(mix)}.`;
  }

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
  title="Same sector, different state: where place sets pay"
  deck="Each tick is a state: its average pay per job in a sector over the national average for that sector, on a log scale. Shaded bands hold the middle 80% of states. The last rows split each state's overall gap into pay within sectors and its mix of sectors."
  {load}
  what="private pay by state and sector"
  height="740px"
>
  {#snippet children(spread: Spread)}
    <p class="text-sm">{takeaway(spread)}</p>
    <label class="flex items-center gap-2 text-[13px]">
      Mark a state
      <select bind:value={marked.state} class="rounded border border-axis px-1.5 py-0.5">
        <option value="">None</option>
        {#each spread.states as s (s.fips)}
          <option value={s.fips}>{s.name}</option>
        {/each}
      </select>
    </label>
    <Chart {spread} bind:pinned={marked.state} />
  {/snippet}
  {#snippet notes(spread: Spread)}
    <p class="text-sm text-secondary">
      The bands narrow down the chart: information, finance and the arts pay several times more in
      one state than another, while retail, construction and health care pay much the same
      everywhere. At the bottom, the mix row is the tight one: a state's gap is what it pays within
      sectors. Most states sit left of 1× in the top rows because a few large states pay far above
      the rest. Mark a state, here or by clicking its tick, and it stays marked in the county and
      state charts below.
    </p>
    <p class="text-xs text-secondary">
      {spread.year}{spread.preliminary ? " (preliminary)" : ""} annual averages, private employers, nominal
      dollars; pay per job is total wages over average jobs. Industry mix is measured across the 19 NAICS
      sectors: what the state would pay if each of its sectors paid the national rate. Finer industries
      would show more of the gap as mix. Left out: {spread.thin} state cells with under {formatCount(
        MIN_JOBS,
      )} jobs{spread.withheld.length > 0
        ? `, and ${String(spread.withheld.length)} withheld (${spread.withheld.map((w) => `${w.sector} in ${w.state.abbr}`).join(", ")})`
        : ""}.{spread.skipped.length > 0
        ? ` Later years withhold more cells (${spread.skipped.map((k) => `${String(k.withheld)} of ${String(k.cells)} in ${String(k.year)}`).join(", ")}).`
        : ""}
    </p>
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
