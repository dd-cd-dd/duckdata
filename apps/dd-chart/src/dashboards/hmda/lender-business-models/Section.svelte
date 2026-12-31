<script lang="ts">
  import { LENDER_KEY, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { MIN_ORIGINATIONS, loadLenders, median, type Lenders } from "./load";
</script>

<Section
  title="Most lenders sell almost all of their loans or almost none"
  deck={(data?: Lenders) =>
    `Lenders with ${String(MIN_ORIGINATIONS)} or more loans${data ? ` in ${String(data.year)}` : ""}, sized by loans made. Bars count them in 5-point steps of share sold; the line is each step's median denial rate.`}
  what="every lender's loans, sales and denials in the latest year"
  load={loadLenders}
  height="h-[530px] sm:h-[610px]"
  summary={() => `${String(LENDER_KIND_ORDER.length)} lender types`}
>
  {#snippet controls()}
    <Key items={LENDER_KEY} mark="dot" label="Lender types" />
  {/snippet}
  {#snippet children(data: Lenders)}<Chart lenders={data.lenders} />{/snippet}
  {#snippet table(data: Lenders)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Lender type</th>
        <th class={TABLE.thNum}>Lenders</th>
        <th class={TABLE.thNum}>Loans made</th>
        <th class={TABLE.thNum}>Median share sold</th>
        <th class={TABLE.thNum}>Median denial rate</th>
      </tr>
    </thead>
    <tbody>
      {#each LENDER_KIND_ORDER as kind (kind)}
        {@const lenders = data.lenders.filter((l) => l.kind === kind)}
        <tr class={TABLE.row}>
          <td class={TABLE.td} title={LENDER_KINDS[kind].gloss}>{LENDER_KINDS[kind].plural}</td>
          <td class={TABLE.num}>{formatCount(lenders.length)}</td>
          <td class={TABLE.num}>{formatCount(lenders.reduce((sum, l) => sum + l.originated, 0))}</td
          >
          <td class={TABLE.num}>{formatPercent(median(lenders.map((l) => l.soldShare)))}</td>
          <td class={TABLE.num}>{formatPercent(median(lenders.map((l) => l.denialRate)), 1)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
