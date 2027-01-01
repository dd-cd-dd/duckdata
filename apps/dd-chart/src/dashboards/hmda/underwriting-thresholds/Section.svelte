<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import { CLTV_LIMITS, density, DTI_LIMITS, loadUnderwriting, type Underwriting } from "./load";
  import Panel from "./Panel.svelte";

  const PANELS = [
    {
      key: "dti",
      ratio: "DTI",
      label: "Debt-to-income ratio, %",
      domain: [0, 61],
      limits: DTI_LIMITS,
    },
    {
      key: "cltv",
      ratio: "CLTV",
      label: "Combined loan-to-value, % (60 to 105 shown)",
      domain: [60, 105],
      limits: CLTV_LIMITS,
    },
  ] as const;
</script>

<Section
  title="Applications pile up at or just under lenders' limits"
  deck={(data?: Underwriting) =>
    `Applications${data ? ` in ${String(data.year)}` : ""} by debt-to-income and loan-to-value ratio, and the share of them denied. Vertical lines are loan programs' limits and pricing steps.`}
  what="the latest year's debt-to-income and loan-to-value ratios"
  load={loadUnderwriting}
  height="h-[868px] lg:h-[422px]"
  summary={() => "either side of each line"}
>
  {#snippet children(data: Underwriting)}
    <div class="grid grid-cols-1 gap-x-8 gap-y-6 lg:grid-cols-2">
      {#each PANELS as { key, label, domain, limits } (key)}
        <Panel data={data[key]} {label} {domain} {limits} />
      {/each}
    </div>
  {/snippet}
  {#snippet table(data: Underwriting)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Ratio</th>
        <th class={TABLE.thNum}>Line</th>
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
        {#each p.limits as { at, gloss } (at)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{p.ratio}</td>
            <td class={TABLE.num}>{at}</td>
            {#each [data[p.key].find((b) => b.hi === at), data[p.key].find((b) => b.lo === at)] as b, side (side)}
              <td class={TABLE.td}>{b?.name}</td>
              <td class={TABLE.num}>{b && formatCompact(density(b))}</td>
              <td class={TABLE.num}>{b && formatPercent(b.denied, 1)}</td>
            {/each}
            <td class="{TABLE.td} {TABLE.aside}">{gloss}</td>
          </tr>
        {/each}
      {/each}
    </tbody>
  {/snippet}
</Section>
