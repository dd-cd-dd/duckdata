<script lang="ts">
  import { formatCompact, formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadActions, loadFilings } from "./load";
  import { columns, SPLITS, type Measure, type Row, type Split } from "./model";

  let split = $state<Split>("kind");
  let chosen = $state<Measure>("records");
  /** The action split counts no lenders, so its area is records whatever the reader last chose. */
  const measure = $derived<Measure>(split === "action" ? "records" : chosen);
  const height = "h-[380px] sm:h-[440px]";

  // Read from the loans, and only when that split is chosen.
  let actions = $state.raw<readonly Row[]>();
  let failed = $state("");
  $effect(() => {
    if (split === "action" && actions === undefined)
      loadActions().then(
        (rows) => (actions = rows),
        (error: unknown) => (failed = `Could not read the actions taken: ${String(error)}`),
      );
  });
  const drawn = (filings: readonly Row[]) =>
    columns(split === "action" ? (actions ?? []) : filings, split);
</script>

<Section
  title="Who files mortgage records, and what are they?"
  deck="Each column is a year. Its width and top figure show its {measure}; each block’s height and % show its share of them."
  what="the lenders that filed"
  load={loadFilings}
  {height}
  summary={() => `${measure} by year and ${SPLITS[split].label.toLowerCase()}`}
>
  {#snippet controls()}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1.5">
      <RadioGroup label="Split by" options={Object.values(SPLITS)} bind:value={split} />
      <RadioGroup
        label="Area is"
        options={[
          { value: "records", label: "Records" },
          {
            value: "lenders",
            label: "Lenders",
            off: split === "action" ? "One lender files many kinds of record" : "",
          },
        ]}
        bind:value={() => measure, (m) => (chosen = m)}
      />
    </div>
    <Key items={SPLITS[split].groups} mark="square" label="Groups" />
  {/snippet}
  {#snippet children(filings: readonly Row[])}
    {#if split === "action" && actions === undefined}
      <Pending {height} label="Reading the action taken on every record…" error={failed} />
    {:else}
      <Chart columns={drawn(filings)} {measure} />
    {/if}
  {/snippet}
  {#snippet table(filings: readonly Row[])}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Year</th>
        {#each SPLITS[split].groups as group (group.key)}
          <th class={TABLE.thNum} title={group.gloss}>{group.label}</th>
        {/each}
        <th class={TABLE.thNum}>Total</th>
      </tr>
    </thead>
    <tbody>
      {#each drawn(filings) as column (column.year)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{column.year}</td>
          {#each [...column.blocks, column] as cell, i (i)}
            <td class={TABLE.num}>
              {formatCount(cell[measure])}
              <span class={TABLE.aside}>
                {formatPercent(cell[measure] / column[measure])}
                {#if cell.lenders > 0}
                  · {formatCompact(cell.records / cell.lenders)} records each
                {/if}
              </span>
            </td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
