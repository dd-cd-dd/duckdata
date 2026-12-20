<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, MIN_ORIGINATIONS, loadLenders, median, type Lender, type Lenders } from "./load";

  let data = $state.raw<Lenders>();
  let failed = $state("");

  const rows = $derived(
    GROUPS.map((g) => {
      const ls = data?.lenders.filter((l) => l.group === g) ?? [];
      return {
        g,
        lenders: ls.length,
        originated: ls.reduce((s, l) => s + l.originated, 0),
        sold: median(ls.map((l) => l.soldShare)),
        denied: median(ls.map((l) => l.denialRate)),
      };
    }),
  );

  /**
   * Keepers (sold under a tenth) against sellers (nine-tenths or more): the median share of their
   * originations that are second liens, the median denial rate, and the median denial rate on
   * first-lien home-purchase applications alone, among lenders that decided at least 20 of those.
   */
  const side = (ls: readonly Lender[]) => ({
    secondLiens: median(ls.map((l) => l.secondLiens / l.originated)),
    denial: median(ls.map((l) => l.denialRate)),
    purchaseDenial: median(
      ls.filter((l) => l.purchase.decided >= 20).map((l) => l.purchase.denied / l.purchase.decided),
    ),
  });

  function takeaway(d: Lenders): string {
    const keep = d.lenders.filter((l) => l.soldShare < 0.1).length;
    const sell = d.lenders.filter((l) => l.soldShare >= 0.9).length;
    const [hud, cu] = [rows.find((r) => r.g.key === "hud"), rows.find((r) => r.g.key === "ncua")];
    if (hud === undefined || cu === undefined) return "";
    const none = d.lenders.filter((l) => l.sold === 0).length;
    return `${formatCount(keep)} of ${formatCount(d.lenders.length)} lenders sold less than a tenth of the loans they made in ${String(d.year)} (${formatCount(none)} sold none) and ${formatCount(sell)} sold nine-tenths or more. The typical mortgage company sold ${formatPercent(hud.sold)} and turned down ${formatPercent(hud.denied, 1)} of applications; the typical credit union sold ${formatPercent(cu.sold)} and turned down ${formatPercent(cu.denied, 1)}.`;
  }

  function caption(d: Lenders): string {
    const keep = side(d.lenders.filter((l) => l.soldShare < 0.1));
    const sell = side(d.lenders.filter((l) => l.soldShare >= 0.9));
    return `Mortgage companies pile up on the right, credit unions on the left, banks in between. The keepers deny more mostly because they lend differently: a median ${formatPercent(keep.secondLiens)} of what they originate is second liens (home-equity loans, turned down far more often), against ${formatPercent(sell.secondLiens)} for the sellers. On first-lien home-purchase applications alone, the gap in median denial rate narrows from ${formatPercent(keep.denial, 1)} against ${formatPercent(sell.denial, 1)} to ${formatPercent(keep.purchaseDenial, 1)} against ${formatPercent(sell.purchaseDenial, 1)}: this is a map of business models, not of strictness.`;
  }
</script>

<Section
  title="Two ways to be a lender: sell everything or keep everything"
  deck="Each dot is a lender. Further right, it sold more of the loans it made within the year; higher, it turned down more of the applications it decided. Dot area is loans originated; the bars above count lenders, and the black line is the median denial rate across each bar's lenders."
  start={() => {
    loadLenders().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the lenders: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{data ? takeaway(data) : ""}</p>
  <Key
    items={GROUPS.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
    mark="dot"
    label="Lender groups, by federal supervisor"
  />
  {#if data === undefined}
    <Pending
      height="h-[490px] sm:h-[570px]"
      label="Counting the latest year's originations, sales and denials for every lender (about 15 MB)…"
      error={failed}
    />
  {:else}
    <Chart lenders={data.lenders} />
  {/if}
  {#snippet notes()}
    {#if data !== undefined}
      <p class="text-sm text-secondary">{caption(data)}</p>
      <p class="text-xs text-secondary">
        Colour is the lender's federal supervisor, the nearest the filing comes to its type; the
        largest lenders of every type file through the CFPB.
        {formatCount(data.lenders.length)} of the {formatCount(data.filed)} lenders that filed for {data.year},
        those that originated at least {MIN_ORIGINATIONS}: smaller lenders' shares are too noisy to
        place. 'Sold within the year' is not the same as kept: a loan closed in December and sold in
        January counts as not sold. Denial rate is denials over originations, approvals not taken up
        and denials. Within the None and All columns a dot's place across means nothing: it only
        spreads the pile. Hover a dot, or focus the chart and use the arrow keys, for its lender.
      </p>
      <TableView summary="{GROUPS.length} groups">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Supervisor</th>
            <th class={TABLE.thNum}>Lenders</th>
            <th class={TABLE.thNum}>Originated</th>
            <th class={TABLE.thNum}>Median share sold</th>
            <th class={TABLE.thNum}>Median denial rate</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as r (r.g.key)}
            <tr class={TABLE.row}>
              <td class={TABLE.td} title={r.g.gloss}>{r.g.label}</td>
              <td class={TABLE.num}>{formatCount(r.lenders)}</td>
              <td class={TABLE.num}>{formatCount(r.originated)}</td>
              <td class={TABLE.num}>{formatPercent(r.sold)}</td>
              <td class={TABLE.num}>{formatPercent(r.denied, 1)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
