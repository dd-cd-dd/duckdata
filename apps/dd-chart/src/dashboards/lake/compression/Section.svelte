<script lang="ts">
  import { focus } from "../focus.svelte";
  import { formatBytes, formatCount, formatRatio, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import { relative, resolve, scopeOf, within, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Swatch from "../Swatch.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, TABLE, inlineNote } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadFooterSample } from "./load";
  import { lakeTotals, toPoints, type Mode } from "./model";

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
  const MODES: readonly { readonly value: Mode; readonly label: string }[] = [
    { value: "dataset", label: "Datasets" },
    { value: "table", label: "Tables" },
  ];
</script>

<Frame
  title="How much does compression save?"
  deck="Each bubble is a {mode}: its size on disk, and the share Snappy compression took off on top of parquet's own encoding."
>
  {#await load}
    <!-- The same rows as the loaded section, so nothing jumps. -->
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
  {#snippet table()}
    {#await load}
      <!-- The table view's summary line. -->
      <div class="h-5"></div>
    {:then sample}
      {@const listed = toPoints(sample, mode)
        .filter((p) => within(p.key, scope.id))
        .toSorted((a, b) => b.bytes - a.bytes)}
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
