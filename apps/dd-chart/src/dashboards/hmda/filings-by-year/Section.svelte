<script lang="ts">
  import { formatCompact, formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadActions, loadFilings } from "./load";
  import { columns, SPLITS, type ActionYear, type Filing, type Measure, type Split } from "./model";

  let filings = $state.raw<readonly Filing[]>();
  let failed = $state("");
  let split = $state<Split>("kind");
  let measure = $state<Measure>("records");
  let actions = $state.raw<readonly ActionYear[]>();
  let actionsFailed = $state("");
  const SPLIT_KEYS: readonly Split[] = ["kind", "size", "action"];
  /** The action split's read is asked for once; a failed one is asked for again on the next choice of it. */
  let asked = false;

  // Lenders are not counted in the action split (one lender files every kind of record), where
  // area is records whatever the reader last chose.
  const shown = $derived<Measure>(split === "action" ? "records" : measure);
  const cols = $derived(filings === undefined ? [] : columns(filings, actions, split, shown));

  $effect(() => {
    if (split !== "action" || asked) return;
    asked = true;
    actionsFailed = "";
    loadActions().then(
      (a) => (actions = a),
      (error: unknown) => {
        asked = false;
        actionsFailed = `Could not read the actions taken: ${String(error)}`;
      },
    );
  });

  function start() {
    loadFilings().then(
      (f) => (filings = f),
      (error: unknown) => (failed = `Could not read the filers: ${String(error)}`),
    );
  }
</script>

<Section
  title="Who files mortgage records, and how many become loans?"
  deck="Each column is a year, as wide as its {shown === 'records'
    ? 'records'
    : 'number of lenders'}, split by {SPLITS[split].label.toLowerCase()}."
  {start}
>
  <div class="flex flex-wrap items-center gap-x-6 gap-y-1.5">
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-secondary">Split by</legend>
      {#each SPLIT_KEYS as key (key)}
        <label class="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="radio"
            class="accent-ink"
            name="filings-by-year-split"
            value={key}
            bind:group={split}
          />
          {SPLITS[key].label}
        </label>
      {/each}
    </fieldset>
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-secondary">Area is</legend>
      {#each [{ value: "records", label: "Records" }, { value: "lenders", label: "Lenders" }] as const as option (option.value)}
        {@const off = option.value === "lenders" && split === "action"}
        <label
          class="inline-flex items-center gap-1.5 {off
            ? 'cursor-not-allowed text-secondary'
            : 'cursor-pointer'}"
          title={off
            ? "A lender files every kind of record, so there is no count of lenders by what the records are"
            : undefined}
        >
          <input
            type="radio"
            class="accent-ink"
            name="filings-by-year-measure"
            value={option.value}
            checked={shown === option.value}
            disabled={off}
            onchange={() => (measure = option.value)}
          />
          {option.label}
        </label>
      {/each}
    </fieldset>
  </div>
  <Key
    items={SPLITS[split].groups.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
    mark="square"
    label="Groups"
  />
  {#if cols.length === 0}
    <Pending
      height="h-[380px] sm:h-[440px]"
      label={filings === undefined
        ? "Reading the filers (about 0.3 MB)…"
        : "Reading the year and action taken of every record (about 8 MB, a few seconds)…"}
      error={filings === undefined ? failed : actionsFailed}
    />
  {:else}
    <Chart columns={cols} {split} measure={shown} />
  {/if}
  {#snippet table()}
    {#if filings !== undefined}
      <TableView summary="{filings.length} years by {SPLITS[split].label.toLowerCase()}">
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
          {#each cols as col (col.year)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{col.year}</td>
              {#each col.blocks as block (block.key)}
                <td class={TABLE.num}>
                  {formatCount(block.value)}
                  <span class={TABLE.aside}>
                    {block.lenders
                      ? `${formatPercent(block.share)} · ${formatCompact(block.records / block.lenders)} records each`
                      : formatPercent(block.share)}
                  </span>
                </td>
              {/each}
              <td class={TABLE.num}>
                {formatCount(col.total)}
                {#if col.lenders}
                  <span class={TABLE.aside}
                    >· {formatCompact(col.records / col.lenders)} records each</span
                  >
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
