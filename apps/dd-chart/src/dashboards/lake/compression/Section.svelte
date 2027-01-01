<script lang="ts">
  import { focus } from "../focus.svelte";
  import { formatBytes, formatCount, formatRatio, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import { relative, resolve, scopeOf, within, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Swatch from "../Swatch.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { bubbleOf, loadSamples, type TableSample } from "./load";

  let { lake }: { lake: Lake } = $props();

  type Mode = "dataset" | "table";
  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  // Datasets first: each one fits with its name. A dataset's own view is its tables.
  let chosen = $state<Mode>("dataset");
  const mode = $derived<Mode>(scope.level === "dataset" ? "table" : chosen);
  const selected = $derived(at.level === "table" ? at.id : "");
  let progress = $state("Reading the parquet file list…");
  // The table-view row under the pointer or keyboard: the chart shows its tooltip.
  let pointed = $state("");

  const load = loadSamples((done, total) => {
    progress = `Reading parquet footers (${formatCount(done)} of ${formatCount(total)})…`;
  });
  /** Every measured dataset or table, largest first. */
  const bubblesOf = (samples: readonly TableSample[]) =>
    [...lake.byId.values()]
      .filter((node) => node.level === mode)
      .map((node) => bubbleOf(node, samples))
      .filter((b) => b.sampled > 0)
      .sort((a, b) => b.bytes - a.bytes);
</script>

<Frame
  title="How much does compression save?"
  deck="Each bubble is a {mode}: its size on disk, and the share compression took off on top of parquet's own encoding."
>
  <RadioGroup
    label="Bubbles"
    options={[
      { value: "dataset", label: "Datasets" },
      { value: "table", label: "Tables" },
    ]}
    bind:value={() => mode, (v) => (chosen = v)}
    disabled={scope.level === "dataset" ? ["dataset"] : []}
  />
  {#await load}
    <!-- As tall as the loaded chart, so nothing jumps. -->
    <div class="h-[466px] sm:h-[546px]"><Pending height="100%" label={progress} /></div>
  {:then samples}
    <div class="space-y-2">
      <Chart
        bubbles={bubblesOf(samples)}
        {scope}
        {selected}
        lakeSaved={bubbleOf(lake.root, samples).saved}
        {pointed}
      />
    </div>
  {:catch error}
    <p class={COPY.failed}>Could not read parquet footers: {String(error)}</p>
  {/await}
  {#snippet table()}
    {#await load}
      <!-- The table view's summary line. -->
      <div class="h-5"></div>
    {:then samples}
      {@const listed = bubblesOf(samples).filter((b) => within(b.node.id, scope.id))}
      <TableView count={listed.length} noun={mode}>
        <table class={TABLE.table}>
          <thead>
            <tr class={TABLE.head}>
              <th class={TABLE.th}>{mode === "dataset" ? "Dataset" : "Table"}</th>
              <th class={TABLE.thNum}>On disk</th>
              <th class={TABLE.thNum}>Ratio</th>
              <th class={TABLE.thNum}>Saved</th>
              <th class={TABLE.thNum}>≈ Before compression</th>
              <th class={TABLE.th}>Codec</th>
              <th class={TABLE.thNum}>Rows</th>
              <th class={TABLE.thNum}>Files sampled</th>
            </tr>
          </thead>
          <tbody>
            {#each listed as { node, bytes, before, saved, codecs, sampled } (node.id)}
              <tr
                class={[TABLE.row, node.id === selected ? "bg-track font-medium" : "hover:bg-wash"]}
                onpointerenter={() => (pointed = node.id)}
                onpointerleave={() => (pointed = "")}
              >
                <td class={TABLE.td}>
                  <span class="inline-flex items-center gap-1.5">
                    <Swatch paint={node.paint} />
                    <button
                      type="button"
                      class="cursor-pointer font-mono text-[13px] hover:underline"
                      onclick={() => {
                        focus.set(node.id);
                      }}
                      onfocus={() => (pointed = node.id)}
                      onblur={() => (pointed = "")}>{relative(node.id, scope.id)}</button
                    >
                  </span>
                </td>
                <td class={TABLE.num}>{formatBytes(bytes)}</td>
                <td class={TABLE.num}>{formatRatio(before / bytes)}</td>
                <td class={TABLE.num}>{formatShare(saved, 1)}</td>
                <td class={TABLE.num}>{formatBytes(before)}</td>
                <td class={TABLE.td}>{codecs}</td>
                <td class={TABLE.num}>{formatCount(node.totals.rows)}</td>
                <td class={TABLE.num}>{formatCount(sampled)} of {formatCount(node.totals.files)}</td
                >
              </tr>
            {/each}
          </tbody>
        </table>
      </TableView>
    {:catch}
      <!-- The card says what failed. -->
    {/await}
  {/snippet}
</Frame>
