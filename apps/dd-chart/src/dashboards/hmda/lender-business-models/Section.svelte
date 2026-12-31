<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, MIN_ORIGINATIONS, loadLenders, median, type Lenders } from "./load";
</script>

<Section
  title="Most lenders sell almost all of their loans or almost none"
  deck={(data?: Lenders) =>
    `Each dot is a lender that made ${String(MIN_ORIGINATIONS)} loans or more${data ? ` in ${String(data.year)}` : ""}: the share it sold within the year (across) and the share of applications it denied (up), sized by loans made. Bars count lenders; the stepped line is their median denial rate.`}
  what="every lender's loans, sales and denials in the latest year"
  load={loadLenders}
  height="h-[530px] sm:h-[610px]"
  summary={() => `${String(GROUPS.length)} groups`}
>
  {#snippet controls()}
    <Key
      items={GROUPS.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
      mark="dot"
      label="Lender groups, by federal supervisor"
    />
  {/snippet}
  {#snippet children(data: Lenders)}<Chart lenders={data.lenders} />{/snippet}
  {#snippet table(data: Lenders)}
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
      {#each GROUPS as g (g.key)}{@const lenders = data.lenders.filter((l) => l.group === g)}
        <tr class={TABLE.row}>
          <td class={TABLE.td} title={g.gloss}>{g.label}</td>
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
