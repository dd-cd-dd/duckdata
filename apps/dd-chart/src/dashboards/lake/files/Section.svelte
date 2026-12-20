<script lang="ts">
  import { SvelteMap } from "svelte/reactivity";
  import { loadDataFiles, type DataFile } from "../catalog";
  import { focus } from "../focus.svelte";
  import { formatBytes, formatBytesShort, formatCount, formatShare, plural } from "../format";
  import Frame from "../Frame.svelte";
  import { resolve, scopeOf, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, inlineNote } from "../ui";
  import Chart from "./Chart.svelte";
  import Table from "./Table.svelte";
  import {
    BANDWIDTH,
    DEPTH,
    LEVEL_HINTS,
    LEVELS,
    MAX_TABLE_ROWS,
    MIN_VIOLIN,
    POSITIONS,
    VARIABLES,
    below,
    buildView,
    type Level,
    type Position,
    type Variable,
    type View,
  } from "./model";

  let { lake }: { lake: Lake } = $props();

  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  // Every plottable file of a table the lake lists: the log axis needs bytes and rows above zero.
  let load = $state.raw<
    | { readonly state: "loading" }
    | { readonly state: "ready"; readonly files: readonly DataFile[] }
    | { readonly state: "failed"; readonly error: string }
  >({ state: "loading" });
  loadDataFiles().then(
    (files) =>
      (load = {
        state: "ready",
        files: files.filter(
          (f) => f.bytes > 0 && f.rows > 0 && lake.byId.has(`${f.schema}.${f.table}`),
        ),
      }),
    (error: unknown) => (load = { state: "failed", error: String(error) }),
  );

  let variable = $state<Variable>("bytes");
  let position = $state<Position>("actual");
  /**
   * Group by is only ever the reader's choice: the one made at this scope, else the last one made
   * anywhere, else Dataset. A scope too deep for it shows the next level down without changing it,
   * so leaving a dataset (always Table) returns each scope above to what it showed before.
   */
  let last = $state<Level>("dataset");
  const chosen = new SvelteMap<string, Level>();
  const level = $derived(chosen.get(scope.id) ?? last);
  const ruledOut = $derived(
    LEVELS.map(({ value }) => value).filter((l) => DEPTH[l] <= scope.path.length),
  );
  const shown = $derived(DEPTH[level] > scope.path.length ? level : below(scope.path.length));
  const view = $derived(
    load.state === "ready"
      ? buildView(lake, load.files, { variable, level: shown, position, scope })
      : undefined,
  );
  const deck = $derived.by(() => {
    const where = scope.id === "" ? "the lake" : scope.id;
    const what =
      view?.rows.some((row) => row.kind === "small") === true
        ? "table, or a dataset's small tables folded together,"
        : shown;
    const values = variable === "bytes" ? "sizes" : "row counts";
    const relative = position === "relative" ? ", each file divided by its row's median" : "";
    return `Each row is one ${what} in ${where}; its violin is the spread of its files' ${values} on a log scale${relative}. Every violin is scaled to the same height: compare shapes, not thickness.`;
  });

  /** The finding for the scope: how many files, and how many are far under the target size. */
  function takeaway(v: View): string {
    const s = v.summary;
    const inline =
      s.inline === 0
        ? ""
        : `; ${plural(s.inline, "more table")} ${s.inline === 1 ? "is" : "are"} stored inline in the catalog and ${s.inline === 1 ? "has" : "have"} no files`;
    return `${plural(s.files, "live data file")} in ${plural(s.tables, "table")}, ${formatBytes(s.bytes)} · ${formatCount(s.small)} (${formatShare(s.small, s.files)}) ${s.small === 1 ? "is" : "are"} under a tenth of the ${formatBytesShort(lake.targetFileSize)} target size${inline}.`;
  }
</script>

<Frame title="Parquet file sizes" {deck}>
  {#if load.state === "loading"}
    <Pending height="560px" label="Reading the catalog's data files…" />
  {:else if load.state === "failed"}
    <p class={COPY.failed}>Could not read the catalog's data files: {load.error}</p>
  {:else if view !== undefined}
    {#if view.rows.length === 0}
      <p class={COPY.caption}>{scope.id === "" ? "The lake" : scope.id} has no parquet files.</p>
    {:else}
      <p class={COPY.takeaway}>{takeaway(view)}</p>
      <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
        <RadioGroup label="Value" options={VARIABLES} bind:value={variable} />
        <RadioGroup
          label="Group by"
          options={LEVELS}
          bind:value={
            () => shown,
            (l) => {
              last = l;
              chosen.set(scope.id, l);
            }
          }
          disabled={ruledOut}
          hints={LEVEL_HINTS}
        />
        <RadioGroup label="Position" options={POSITIONS} bind:value={position} />
      </div>
      {#if at.level === "table" && at.totals.files === 0}
        <p class={COPY.caption}>{inlineNote(at.id)}</p>
      {/if}
      <Chart {view} choice={{ variable, level: shown, position, scope }} selected={at.id} />
    {/if}
  {/if}
  {#snippet notes()}
    {#if view !== undefined && view.rows.length > 0}
      <p class={COPY.caption}>
        Dots are files; the open dot is the median and the bar spans the 10th to 90th percentile.
        Rows with fewer than {MIN_VIOLIN} files show only their dots.
        {#if view.pinned > 0}
          {formatCount(view.pinned)}
          {view.pinned === 1
            ? "file lies beyond the axis, drawn as an arrowhead"
            : "files lie beyond the axis, drawn as arrowheads"} at its edge.
        {/if}
        {#if position === "relative"}
          The darker line is each row's median.
        {:else if variable === "bytes"}
          The darker line is the lake's {formatBytesShort(lake.targetFileSize)} target file size.
        {/if}
      </p>
      <p class={COPY.note}>
        Sizes and row counts are each live file's entry in the DuckLake catalog; no parquet footer
        is read. A violin is a kernel density of the log values with one bandwidth ({BANDWIDTH} decades)
        for every row. At Table level, when a view would list more than {MAX_TABLE_ROWS} tables, each
        dataset's tables of fewer than {MIN_VIOLIN} files fold into one row; in relative mode each of
        their files is divided by its own table's median.
      </p>
      <TableView count={view.rows.length} noun="row">
        <Table {view} {variable} selected={at.id} />
      </TableView>
    {/if}
  {/snippet}
</Frame>
