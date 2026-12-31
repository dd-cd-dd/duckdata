<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Section from "../Section.svelte";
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

  const denial = (b: { applications: number; denied: number } | undefined): string =>
    b === undefined ? "" : formatPercent(b.denied / b.applications, 1);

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
  title="Applications pile up just under lenders' limits"
  deck={(data?: Underwriting) =>
    `Applications${data ? ` in ${String(data.year)}` : ""} per percentage point of each ratio, and the share of them denied (stepped line). Vertical lines are loan programs' limits.`}
  what="the latest year's debt-to-income and loan-to-value ratios"
  load={loadUnderwriting}
  height="h-[868px] lg:h-[422px]"
  summary={() => "either side of each line"}
>
  {#snippet children(data: Underwriting)}
    <div class="grid gap-x-8 gap-y-6 lg:grid-cols-2">
      {#each PANELS as p (p.key)}
        <div>
          <Panel
            data={data[p.key]}
            domain={p.domain}
            limits={p.limits}
            noun={p.noun}
            label={p.title}
          />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet table(data: Underwriting)}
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
        {#each around(data[p.key], p.limits) as row (row.limit.at)}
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
  {/snippet}
</Section>
