<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, OTHER_GROUPS, loadDenials, type Denials } from "./load";
</script>

<Section
  title="Black and Hispanic applicants are denied more often than White applicants for every kind of loan"
  deck={(denials?: Denials) =>
    `Share of decided applications denied${denials ? ` in ${String(denials.year)}` : ""}, by product and race or ethnicity, with no allowance for income, debt or credit score.`}
  what="the latest year's applications"
  load={loadDenials}
  height="h-[474px] sm:h-[378px]"
  summary={(denials: Denials) => `${String(denials.rows.length)} products`}
>
  {#snippet children(denials: Denials)}<Chart {denials} />{/snippet}
  {#snippet table(data: Denials)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Group</th>
        {#each data.rows as r (r.product.key)}
          <th class={TABLE.thNum} title={r.product.gloss}>{r.product.label}</th>
        {/each}
        <th class={TABLE.thNum}>All products</th>
        <th class={TABLE.thNum}>Decided</th>
      </tr>
    </thead>
    <tbody>
      {#each [...GROUPS, ...OTHER_GROUPS] as g (g.key)}
        {@const total = data.totals.get(g.key)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{g.long}</td>
          {#each data.rows as r (r.product.key)}
            {@const c = r.groups.get(g.key)}
            <td
              class={TABLE.num}
              title={c ? `${formatCompact(c.denied)} of ${formatCompact(c.decided)}` : ""}
              >{c ? formatDenialRate(c) : "–"}</td
            >
          {/each}
          <td class={TABLE.num}>{total ? formatDenialRate(total) : "–"}</td>
          <td class="{TABLE.num} {TABLE.aside}">{total ? formatCompact(total.decided) : "–"}</td>
        </tr>
      {/each}
      <tr class="{TABLE.row} font-medium">
        <td class={TABLE.td}>All applicants</td>
        {#each data.rows as r (r.product.key)}
          <td class={TABLE.num}>{formatDenialRate(r.all)}</td>
        {/each}
        <td class={TABLE.num}>{formatDenialRate(data.all)}</td>
        <td class="{TABLE.num} {TABLE.aside}">{formatCompact(data.all.decided)}</td>
      </tr>
    </tbody>
  {/snippet}
</Section>
