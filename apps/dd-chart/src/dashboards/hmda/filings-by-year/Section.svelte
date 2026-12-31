<script lang="ts">
  import { formatCompact, formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadActions, loadFilings } from "./load";
  import { columns, SPLITS, type ActionYear, type Filing, type Measure, type Split } from "./model";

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
</script>

<Section
  title="Who files mortgage records, and how many become loans?"
  deck="Each column is a year, as wide as its {shown === 'records'
    ? 'records'
    : 'number of lenders'}, split by {SPLITS[split].label.toLowerCase()}."
  what="the lenders that filed"
  load={loadFilings}
  height="h-[380px] sm:h-[440px]"
  summary={(filings: readonly Filing[]) =>
    `${String(filings.length)} years by ${SPLITS[split].label.toLowerCase()}`}
>
  {#snippet controls()}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-1.5">
      <RadioGroup
        label="Split by"
        options={SPLIT_KEYS.map((value) => ({ value, label: SPLITS[value].label }))}
        bind:value={split}
      />
      <RadioGroup
        label="Area is"
        options={[
          { value: "records", label: "Records" },
          {
            value: "lenders",
            label: "Lenders",
            off:
              split === "action"
                ? "A lender files every kind of record, so there is no count of lenders by what the records are"
                : "",
          },
        ]}
        bind:value={() => shown, (m) => (measure = m)}
      />
    </div>
    <Key
      items={SPLITS[split].groups.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
      mark="square"
      label="Groups"
    />
  {/snippet}
  {#snippet children(filings: readonly Filing[])}
    {@const cols = columns(filings, actions, split, shown)}
    {#if cols.length === 0}
      <Pending
        height="h-[380px] sm:h-[440px]"
        label="Reading the action taken on every record…"
        error={actionsFailed}
      />
    {:else}
      <Chart columns={cols} {split} measure={shown} />
    {/if}
  {/snippet}
  {#snippet table(data: readonly Filing[])}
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
      {#each columns(data, actions, split, shown) as col (col.year)}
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
  {/snippet}
</Section>
