<script lang="ts">
  import { denialRate, formatDenialRate } from "../data";
  import { formatCompact, formatTimes } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, OTHER_GROUPS, loadDenials, type Denials } from "./load";

  let denials = $state.raw<Denials>();
  let failed = $state("");

  /** Each product's rate for `group` over its rate for White applicants, lowest first. */
  function ratios(d: Denials, group: string): { noun: string; times: number }[] {
    return d.rows
      .flatMap((r) => {
        const [g, white] = [r.groups.get(group), r.groups.get("White")];
        const [rg, rw] = [g && denialRate(g), white && denialRate(white)];
        return rg === undefined || rw === undefined || rw === 0
          ? []
          : [{ noun: r.product.noun, times: rg / rw }];
      })
      .toSorted((a, b) => a.times - b.times);
  }

  /** The two facts: how far apart the products are, and the gaps that stay within every one. */
  function takeaway(d: Denials): string {
    const byRate = d.rows.toSorted((a, b) => (denialRate(a.all) ?? 0) - (denialRate(b.all) ?? 0));
    const [low, high] = [byRate[0], byRate.at(-1)];
    const [black, hispanic] = [
      ratios(d, "Black or African American"),
      ratios(d, "Hispanic or Latino"),
    ];
    const range = (rs: { times: number }[]): string =>
      `${formatTimes(rs[0]?.times ?? 0)} to ${formatTimes(rs.at(-1)?.times ?? 0)}`;
    if (low === undefined || high === undefined) return "";
    const within =
      black.length === d.rows.length && (black[0]?.times ?? 0) > 1 && (hispanic[0]?.times ?? 0) > 1
        ? ` Yet within every product, Black applicants are turned down ${range(black)} as often as White applicants, and Hispanic applicants ${range(hispanic)}.`
        : "";
    return `What is applied for moves the denial rate from ${formatDenialRate(low.all)} for ${low.product.noun} to ${formatDenialRate(high.all)} for ${high.product.noun}.${within}`;
  }

  /** Asian applicants are the one group whose place moves: the products where it is lowest and highest. */
  function asian(d: Denials): string {
    const rs = ratios(d, "Asian");
    const [lo, hi] = [rs[0], rs.at(-1)];
    if (lo === undefined || hi === undefined || lo.times >= 1 || hi.times <= 1) return "";
    return `Asian applicants are refused ${lo.noun} less often than White applicants (${formatTimes(lo.times)}), but ${hi.noun} ${formatTimes(hi.times)} as often.`;
  }
</script>

<Section
  title="Who is turned down: gaps by race and ethnicity within every product"
  deck="The share of decided applications that were denied{denials
    ? ` in ${String(denials.year)}`
    : ''}: one dot per applicant group, one row per product, the products ordered from the least often refused to the most."
  start={() => {
    loadDenials().then(
      (d) => (denials = d),
      (error: unknown) => (failed = `Could not read the loans: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{denials ? takeaway(denials) : ""}</p>
  {#if denials === undefined}
    <Pending
      height="h-[452px] sm:h-[356px]"
      label="Reading the latest year's loans: purpose, type, race and ethnicity of every application (about 25 MB)…"
      error={failed}
    />
  {:else}
    <Chart {denials} />
  {/if}
  {#snippet notes()}
    {#if denials !== undefined}
      {@const d = denials}
      <p class="text-sm text-secondary">
        {asian(d)} These are raw rates. They take no account of income, debt or credit score (the public
        file has no score), so a gap here is a disparity, not by itself a finding of discrimination.
      </p>
      <p class="text-xs text-secondary">
        Denied over originated, approved but not taken, and denied (the CFPB's measure). Business
        loans, reverse mortgages, USDA purchase loans and the records of small filers exempt from
        reporting product details are left out. Groups are the CFPB's labels, led by the first
        applicant: Hispanic or Latino of any race, then race among the rest; Joint is a mixed
        couple; Not given is a record with no race or ethnicity. Those two, and the groups too small
        to plot, are in the table.
      </p>
      <TableView summary="{d.rows.length} products">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Group</th>
            {#each d.rows as r (r.product.key)}
              <th class={TABLE.thNum} title={r.product.gloss}>{r.product.label}</th>
            {/each}
            <th class={TABLE.thNum}>All products</th>
            <th class={TABLE.thNum}>Decided</th>
          </tr>
        </thead>
        <tbody>
          {#each [...GROUPS, ...OTHER_GROUPS] as g (g.key)}
            {@const total = d.totals.get(g.key)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{g.long}</td>
              {#each d.rows as r (r.product.key)}
                {@const c = r.groups.get(g.key)}
                <td
                  class={TABLE.num}
                  title={c ? `${formatCompact(c.denied)} of ${formatCompact(c.decided)}` : ""}
                  >{c ? formatDenialRate(c) : "–"}</td
                >
              {/each}
              <td class={TABLE.num}>{total ? formatDenialRate(total) : "–"}</td>
              <td class="{TABLE.num} {TABLE.aside}">{total ? formatCompact(total.decided) : "–"}</td
              >
            </tr>
          {/each}
          <tr class="{TABLE.row} font-medium">
            <td class={TABLE.td}>All applicants</td>
            {#each d.rows as r (r.product.key)}
              <td class={TABLE.num}>{formatDenialRate(r.all)}</td>
            {/each}
            <td class={TABLE.num}>{formatDenialRate(d.all)}</td>
            <td class="{TABLE.num} {TABLE.aside}">{formatCompact(d.all.decided)}</td>
          </tr>
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
