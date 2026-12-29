<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { GROUPS, MIN_ORIGINATIONS, loadLenders, median, type Lenders } from "./load";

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
</script>

<Section
  title="Most lenders sell almost all of their loans or almost none"
  deck="Each dot is a lender that made {MIN_ORIGINATIONS} loans or more{data
    ? ` in ${String(data.year)}`
    : ''}: the share it sold within the year (across) and the share of applications it denied (up), sized by loans made. Bars count lenders; the stepped line is their median denial rate."
  start={() => {
    loadLenders().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the lenders: ${String(error)}`),
    );
  }}
>
  <Key
    items={GROUPS.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
    mark="dot"
    label="Lender groups, by federal supervisor"
  />
  {#if data === undefined}
    <Pending
      height="h-[530px] sm:h-[610px]"
      label="Counting the latest year's originations, sales and denials for every lender (about 15 MB)…"
      error={failed}
    />
  {:else}
    <Chart lenders={data.lenders} />
  {/if}
  {#snippet table()}
    {#if data !== undefined}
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
