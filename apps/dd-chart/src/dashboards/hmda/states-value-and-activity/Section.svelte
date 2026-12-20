<script lang="ts">
  import { formatAmount, formatChange, formatCompact, formatCount, formatPercent } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { MIN_RECORDS, loadComparison, type Comparison } from "./load";

  let comparison = $state.raw<Comparison>();
  let failed = $state("");

  /** The dearest and cheapest thirds of areas by the first year's median value, each summed. */
  function takeaway(c: Comparison): string {
    const third = Math.floor(c.states.length / 3);
    const group = (list: Comparison["states"]) => ({
      change:
        list.reduce((t, s) => t + s.to.records, 0) / list.reduce((t, s) => t + s.from.records, 0) -
        1,
      lo: list[0]?.from.value ?? 0,
      hi: list.at(-1)?.from.value ?? 0,
      n: list.length,
    });
    const [cheap, dear] = [group(c.states.slice(0, third)), group(c.states.slice(-third))];
    /** "23% fewer", "14% more", "as many". */
    const than = (change: number): string => {
      const p = Math.round(Math.abs(change) * 100);
      return p === 0 ? "as many" : `${String(p)}% ${change < 0 ? "fewer" : "more"}`;
    };
    const [from, to] = [String(c.from.year), String(c.to.year)];
    return `Between them, the ${String(dear.n)} areas with the dearest homes in ${from} (medians of ${formatAmount(dear.lo)} to ${formatAmount(dear.hi)}) filed ${than(dear.change)} records in ${to} than in ${from}; the ${String(cheap.n)} cheapest (${formatAmount(cheap.lo)} to ${formatAmount(cheap.hi)}) filed ${than(cheap.change)}. The whole country filed ${than(c.to.records / c.from.records - 1)}: ${formatCompact(c.from.records)}, then ${formatCompact(c.to.records)}.`;
  }
</script>

<Section
  title="Where activity moved: the dearer the state, the bigger the fall"
  deck="Each dot is a state, placed by the median value of the homes in its first-year HMDA records (log scale) and by how its count of records changed from then to the latest year."
  start={() => {
    loadComparison().then(
      (c) => (comparison = c),
      (error: unknown) => (failed = `Could not read the properties table: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{comparison ? takeaway(comparison) : ""}</p>
  {#if comparison === undefined}
    <Pending
      height="h-[420px] sm:h-[500px]"
      label="Reading the state and home value of every record of the first and the latest year, two columns of about 20 MB a year…"
      error={failed}
    />
  {:else}
    <Chart {comparison} />
  {/if}
  {#snippet notes()}
    {#if comparison !== undefined}
      {@const c = comparison}
      {@const [from, to] = [c.from.year, c.to.year]}
      <p class="text-sm text-secondary">
        The dots run downhill: the dearer a state's homes were in {from}, the more its records fell
        by {to}. The West Coast, Colorado, Hawaii and DC lost a quarter to a third; much of the
        cheaper South gained. The dark grey line is the straight-line fit across areas (r = {c.fit.r
          .toFixed(2)
          .replace("-", "−")}). Hover a dot for its records and values in both years.
      </p>
      <p class="text-xs text-secondary">
        Records are every filing for a property in the state: originations, denials, withdrawals and
        purchased loans alike, so this is HMDA activity, not sales. The value is the one the lender
        relied on, filed as a $10K band, so medians move in $10K steps and some states share a spot.
        Counted on home-purchase loans originated alone, which needs a far costlier join with the
        loans table, the picture is the same (r = −0.80, 2018 to 2025). {formatCount(
          c.from.unlocated,
        )} records in {from} and {formatCount(c.to.unlocated)} in {to} ({formatPercent(
          c.to.unlocated / c.to.records,
          1,
        )}) give no state and are left out, as are territories with under {formatCount(MIN_RECORDS)}
        records ({c.left.join(", ")}).
      </p>
      <TableView summary="{c.states.length} areas">
        <thead>
          <tr class={TABLE.head}>
            {#each ["State", `Value ${String(from)}`, `Value ${String(to)}`, "Value change", `Records ${String(from)}`, `Records ${String(to)}`, "Records change"] as label, i (label)}
              <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each c.states.toSorted((a, b) => a.change - b.change) as s (s.code)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{s.name}</td>
              <td class={TABLE.num}>{formatAmount(s.from.value)}</td>
              <td class={TABLE.num}>{formatAmount(s.to.value)}</td>
              <td class={TABLE.num}>{formatChange(s.valueChange)}</td>
              <td class={TABLE.num}>{formatCount(s.from.records)}</td>
              <td class={TABLE.num}>{formatCount(s.to.records)}</td>
              <td class={TABLE.num}>{formatChange(s.change)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
