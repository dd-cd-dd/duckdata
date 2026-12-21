<script lang="ts">
  import { formatDenialRate } from "../data";
  import { formatCompact } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, OTHER_GROUPS, loadDenials, type Denials } from "./load";

  let denials = $state.raw<Denials>();
  let failed = $state("");
</script>

<Section
  title="Black and Hispanic applicants are denied more often than White applicants for every kind of loan"
  deck="Share of decided applications denied{denials
    ? ` in ${String(denials.year)}`
    : ''}, by product and race or ethnicity, with no allowance for income, debt or credit score."
  start={() => {
    loadDenials().then(
      (d) => (denials = d),
      (error: unknown) => (failed = `Could not read the loans: ${String(error)}`),
    );
  }}
>
  {#if denials === undefined}
    <Pending
      height="h-[474px] sm:h-[378px]"
      label="Reading the latest year's loans: purpose, type, race and ethnicity of every application (about 25 MB)…"
      error={failed}
    />
  {:else}
    <Chart {denials} />
  {/if}
  {#snippet table()}
    {#if denials !== undefined}
      {@const d = denials}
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
