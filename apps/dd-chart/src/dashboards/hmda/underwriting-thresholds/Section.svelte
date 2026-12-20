<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import {
    CLTV_LIMITS,
    DTI_LIMITS,
    loadUnderwriting,
    type Bin,
    type Distribution,
    type Limit,
    type Underwriting,
  } from "./load";
  import Panel from "./Panel.svelte";

  let data = $state.raw<Underwriting>();
  let failed = $state("");

  const denial = (b: { applications: number; denied: number } | undefined): string =>
    b === undefined ? "" : formatPercent(b.denied / b.applications, 1);

  function takeaway(u: Underwriting): string {
    const d = u.dti;
    const at = (lo: number) => d.bins.find((b) => b.lo === lo);
    const [top, over] = [at(49), at(50)];
    const c = u.cltv;
    const on = CLTV_LIMITS.reduce(
      (sum, l) => sum + (c.bins.find((b) => b.hi === l.at)?.exact ?? 0),
      0,
    );
    const bin = (hi: number) => c.bins.find((b) => b.hi === hi);
    return [
      top && over
        ? `${formatPercent(top.applications / d.total, 1)} of decided applications have a debt-to-income ratio of 49%, just under the line at 50, more than any other point; ${denial(top)} of them are denied. Over the line, from 50% to 60%, ${denial(over)} are, and ${denial(d.open)} over 60%.`
        : "",
      `${formatPercent(on / c.total)} of applications land exactly on one of the ${String(CLTV_LIMITS.length)} loan-to-value lines marked. ${denial(bin(80))} of those at 79.5 to 80 are denied; just over 80, ${denial(bin(80.5))}.`,
    ].join(" ");
  }

  /** Around each line: the bin that ends on it and the one that starts at it. */
  const around = (data: Distribution, limits: readonly Limit[]) =>
    limits.flatMap((l) => {
      const under = data.bins.find((b) => b.hi === l.at);
      const over = data.bins.find((b) => b.lo === l.at);
      return under && over ? [{ limit: l, under, over }] : [];
    });
  const perPoint = (b: Bin): string => formatCompact(b.applications / (b.hi - b.lo));

  const PANELS = [
    {
      key: "dti",
      ratio: "DTI",
      title: "Debt-to-income ratio, %",
      noun: "decided applications",
      domain: [0, 61],
      limits: DTI_LIMITS,
    },
    {
      key: "cltv",
      ratio: "CLTV",
      title: "Combined loan-to-value ratio, %",
      noun: "applications",
      domain: [60, 105],
      limits: CLTV_LIMITS,
    },
  ] as const;
</script>

<Section
  title="The lines lenders underwrite to: a pile-up just under, denials just over"
  deck="Applications in {data
    ? String(data.year)
    : 'the latest year'} by debt-to-income and by combined loan-to-value ratio. The columns count applications per percentage point, since the public bands are unequal; the black line beneath is the share denied; the rules mark loan programs' limits."
  start={() => {
    loadUnderwriting().then(
      (u) => (data = u),
      (error: unknown) => (failed = `Could not read the underwriting ratios: ${String(error)}`),
    );
  }}
>
  <p class="min-h-15 text-sm xl:min-h-10">{data ? takeaway(data) : ""}</p>
  {#if data === undefined}
    <Pending
      height="h-[876px] lg:h-[426px]"
      label="Reading the latest year's debt-to-income bands and loan-to-value ratios (about 40 MB)…"
      error={failed}
    />
  {:else}
    {@const u = data}
    <div class="grid gap-x-8 gap-y-6 lg:grid-cols-2">
      {#each PANELS as p (p.key)}
        <div class="space-y-1">
          <h3 class="text-sm font-medium">{p.title}</h3>
          <Panel
            data={u[p.key]}
            domain={p.domain}
            limits={p.limits}
            noun={p.noun}
            label={p.title}
          />
        </div>
      {/each}
    </div>
  {/if}
  {#snippet notes()}
    {#if data !== undefined}
      {@const u = data}
      <p class="text-sm text-secondary">
        Look just left of each rule for the pile-up: applications are built to fit under a program's
        limit. Then look just right of it on the black line: past a debt-to-income of 50, and past
        each mortgage-insurance step on loan-to-value from 80 to 95, the share denied jumps two- to
        threefold.
      </p>
      <p class="text-xs text-secondary">
        A decided application has a debt-to-income band: withdrawn, incomplete and purchased records
        have none, and neither do exempt small filers'. Denied means the lender gave denial reasons,
        which leaves out exempt filers' denials. DTI 36 to 49 are whole points, truncated (49 is
        49.0 to 49.9); 50% to 60% includes 60, and over 60% has no upper edge, so its count is
        printed rather than drawn. Loan-to-value bins are half a point, each up to and including its
        top, kept between 1.5 and 150 as the filing rules advise; under 60 they are mostly
        home-equity loans, denied more for reasons of their own.
      </p>
      <TableView summary="either side of each line">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Ratio</th>
            <th class={TABLE.th}>Line</th>
            <th class={TABLE.th}>Up to the line</th>
            <th class={TABLE.thNum}>Per point</th>
            <th class={TABLE.thNum}>Denied</th>
            <th class={TABLE.th}>Just over</th>
            <th class={TABLE.thNum}>Per point</th>
            <th class={TABLE.thNum}>Denied</th>
            <th class={TABLE.th}>What draws it</th>
          </tr>
        </thead>
        <tbody>
          {#each PANELS as p (p.key)}
            {#each around(u[p.key], p.limits) as row (row.limit.at)}
              <tr class={TABLE.row}>
                <td class={TABLE.td}>{p.ratio}</td>
                <td class={TABLE.num}>{row.limit.label}</td>
                <td class={TABLE.td}>{row.under.name}</td>
                <td class={TABLE.num}>{perPoint(row.under)}</td>
                <td class={TABLE.num}>{denial(row.under)}</td>
                <td class={TABLE.td}>{row.over.name}</td>
                <td class={TABLE.num}>{perPoint(row.over)}</td>
                <td class={TABLE.num}>{denial(row.over)}</td>
                <td class="{TABLE.td} {TABLE.aside}">{row.limit.gloss}</td>
              </tr>
            {/each}
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
