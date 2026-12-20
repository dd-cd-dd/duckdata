<script lang="ts">
  import { focus } from "../focus.svelte";
  import {
    formatBytes,
    formatBytesShort,
    formatCount,
    formatRatio,
    formatShare,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import { relative, resolve, scopeOf, within, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Swatch from "../Swatch.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, TABLE, inlineNote } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    LARGE_TABLE_BYTES,
    SAMPLE_FILES_LARGE,
    SAMPLE_FILES_PER_TABLE,
    loadFooterSample,
    type FooterSample,
  } from "./load";
  import { formatLakeRatio, lakeTotals, toPoints, type Mode } from "./model";

  let { lake }: { lake: Lake } = $props();

  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  // Datasets first: each one fits with its values labelled. A dataset's own view is its tables.
  let chosen = $state<Mode>("dataset");
  const mode = $derived<Mode>(scope.level === "dataset" ? "table" : chosen);
  const selected = $derived(at.level === "table" ? at.id : "");
  let progress = $state<{ done: number; total: number }>();
  // The table-view row under the pointer or keyboard: the chart shows its tooltip.
  let pointed = $state("");

  const load = $derived(
    loadFooterSample(lake, (done, total) => {
      progress = { done, total };
    }),
  );
  /**
   * The finding for the scope: what Snappy saves over its measured tables, and how many more of its
   * tables are inline in the catalog, so the bar's table count adds up. Only the whole lake's ratio
   * takes two decimals (formatLakeRatio); a scope's is to one, as on its bubble.
   */
  function takeaway(sample: FooterSample): string {
    const tables = toPoints(sample, "table");
    const total = lakeTotals(tables);
    const inScope = tables.filter((p) => within(p.key, scope.id));
    const here = lakeTotals(inScope);
    const inline = lake.tables.filter((t) => t.table.files === 0 && within(t.id, scope.id)).length;
    const more =
      inline === 0
        ? ""
        : `; ${plural(inline, "more table")} ${inline === 1 ? "is" : "are"} stored inline in the catalog and ${inline === 1 ? "has" : "have"} no files`;
    const measured = plural(inScope.length, "table");
    if (scope.id === "")
      return `Snappy shrinks ${measured} from ≈ ${formatBytes(total.before)} of encoded pages to ${formatBytes(total.bytes)}: ${formatLakeRatio(total.ratio)}, ${formatShare(total.saved, 1)} saved${more}.`;
    if (inScope.length === 0)
      return `${scope.id} has no parquet files to measure${inline === 0 ? "" : `: ${plural(inline, "table")} in it ${inline === 1 ? "is" : "are"} stored inline in the catalog`}.`;
    return `In ${scope.id}, Snappy shrinks ${measured} from ≈ ${formatBytes(here.before)} to ${formatBytes(here.bytes)}: ${formatRatio(here.ratio)}, ${formatShare(here.saved, 1)} saved (the lake: ${formatLakeRatio(total.ratio)})${more}.`;
  }
  const MODES: readonly { readonly value: Mode; readonly label: string }[] = [
    { value: "dataset", label: "Datasets" },
    { value: "table", label: "Tables" },
  ];
</script>

{#snippet note(sample: FooterSample | undefined)}
  {@const n = (value: (sample: FooterSample) => number) =>
    sample ? formatCount(value(sample)) : "…"}
  <p class={COPY.note}>
    'Before Snappy' is parquet's encoded page size (dictionary and run-length encoding already
    applied), so this is the codec's saving, not the shrink from the original CSV or JSON. Ratios
    come from the footers of {SAMPLE_FILES_PER_TABLE} evenly spaced files per table, {SAMPLE_FILES_LARGE}
    for tables over {formatBytesShort(LARGE_TABLE_BYTES)}, all of them for smaller tables ({n(
      (s) => s.filesRead,
    )} of {n((s) => s.totalFiles)} files, {sample ? formatBytes(sample.footerBytes) : "…"} of footers).
    Against every footer they are within about 1% for a table and 0.3% for a dataset.{sample &&
    sample.skipped > 0
      ? ` ${plural(sample.skipped, "table")} with files but no column data ${sample.skipped === 1 ? "is" : "are"} not shown.`
      : ""}
  </p>
{/snippet}

<Frame
  title="Size and compression"
  deck="Each bubble is a {mode}. Further right is bigger on disk (log scale); higher is better compressed by Snappy. Bubble area is on-disk size."
>
  {#await load}
    <!-- The same rows as the loaded section, so nothing jumps. -->
    <p class="{COPY.takeaway} min-h-10 xl:min-h-5"></p>
    <RadioGroup
      label="Bubbles"
      options={MODES}
      bind:value={() => mode, (v) => (chosen = v)}
      disabled={scope.level === "dataset" ? ["dataset"] : []}
    />
    <div class="h-[466px] sm:h-[546px]">
      <Pending
        height="100%"
        label={progress
          ? `Reading parquet footers (${formatCount(progress.done)} of ${formatCount(progress.total)})…`
          : "Reading the parquet file list…"}
      />
    </div>
  {:then sample}
    {@const total = lakeTotals(toPoints(sample, "table"))}
    {@const points = toPoints(sample, mode)}
    <p class="{COPY.takeaway} min-h-10 xl:min-h-5">{takeaway(sample)}</p>
    <RadioGroup
      label="Bubbles"
      options={MODES}
      bind:value={() => mode, (v) => (chosen = v)}
      disabled={scope.level === "dataset" ? ["dataset"] : []}
    />
    {#if at.level === "table" && at.totals.files === 0}
      <p class={COPY.caption}>{inlineNote(at.id)}</p>
    {/if}
    {#if points.length === 0}
      <p class={COPY.caption}>The lake has no parquet files to measure.</p>
    {:else}
      <div class="space-y-2">
        <Chart {points} {mode} {scope} {selected} lake={total} {pointed} />
      </div>
    {/if}
  {:catch error}
    <p class={COPY.failed}>Could not read parquet footers: {String(error)}</p>
  {/await}
  {#snippet notes()}
    {#await load}
      <p class={COPY.caption}>&nbsp;</p>
      {@render note(undefined)}
      <!-- The table view's summary line. -->
      <div class="h-5"></div>
    {:then sample}
      {@const listed = toPoints(sample, mode)
        .filter((p) => within(p.key, scope.id))
        .toSorted((a, b) => b.bytes - a.bytes)}
      <p class={COPY.caption}>The darker line is the whole lake.</p>
      {@render note(sample)}
      <TableView count={listed.length} noun={mode}>
        <table class={TABLE.table}>
          <thead>
            <tr class={TABLE.head}>
              <th class={TABLE.th}>{mode === "dataset" ? "Dataset" : "Table"}</th>
              <th class={TABLE.thNum}>On disk</th>
              <th class={TABLE.thNum}>Ratio</th>
              <th class={TABLE.thNum}>Saved</th>
              <th class={TABLE.thNum}>≈ Before Snappy</th>
              <th class={TABLE.thNum}>Rows</th>
              <th class={TABLE.thNum}>Footers read / files</th>
            </tr>
          </thead>
          <tbody>
            {#each listed as p (p.key)}
              <tr
                class={[TABLE.row, p.key === selected ? "bg-track font-medium" : "hover:bg-wash"]}
                onpointerenter={() => (pointed = p.key)}
                onpointerleave={() => (pointed = "")}
              >
                <td class={TABLE.td}>
                  <span class="inline-flex items-center gap-1.5">
                    <Swatch paint={p.node.paint} />
                    <button
                      type="button"
                      class="cursor-pointer font-mono text-[13px] hover:underline"
                      onclick={() => {
                        focus.set(p.key);
                      }}
                      onfocus={() => (pointed = p.key)}
                      onblur={() => (pointed = "")}>{relative(p.key, scope.id)}</button
                    >
                  </span>
                </td>
                <td class={TABLE.num}>{formatBytes(p.bytes)}</td>
                <td class={TABLE.num}>{formatRatio(p.ratio)}</td>
                <td class={TABLE.num}>{formatShare(p.saved, 1)}</td>
                <td class={TABLE.num}>{formatBytes(p.before)}</td>
                <td class={TABLE.num}>{formatCount(p.node.totals.rows)}</td>
                <td class={TABLE.num}>{formatCount(p.sampledFiles)} / {formatCount(p.files)}</td>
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
