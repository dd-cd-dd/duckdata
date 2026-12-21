<script lang="ts">
  import { SvelteMap } from "svelte/reactivity";
  import { loadDataFiles, type DataFile } from "../catalog";
  import { focus } from "../focus.svelte";
  import Frame from "../Frame.svelte";
  import { resolve, scopeOf, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, inlineNote } from "../ui";
  import Chart from "./Chart.svelte";
  import Table from "./Table.svelte";
  import {
    DEPTH,
    LEVEL_HINTS,
    LEVELS,
    POSITIONS,
    VARIABLES,
    below,
    buildView,
    type Level,
    type Position,
    type Variable,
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
    const what =
      view?.rows.some((row) => row.kind === "small") === true
        ? "table, or a dataset's small tables together"
        : shown;
    return `Each dot is a parquet file, by its ${variable === "bytes" ? "size" : "number of rows"}${position === "relative" ? " over its row's median" : ""}; each row is a ${what}. The open dot is the median, the bar the middle 80% of files.`;
  });
</script>

<Frame title="Are the lake's files a sensible size?" {deck}>
  {#if load.state === "loading"}
    <Pending height="560px" label="Reading the catalog's data files…" />
  {:else if load.state === "failed"}
    <p class={COPY.failed}>Could not read the catalog's data files: {load.error}</p>
  {:else if view !== undefined}
    {#if view.rows.length === 0}
      <p class={COPY.caption}>{scope.id === "" ? "The lake" : scope.id} has no parquet files.</p>
    {:else}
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
  {#snippet table()}
    {#if view !== undefined && view.rows.length > 0}
      <TableView count={view.rows.length} noun="row">
        <Table {view} {variable} selected={at.id} />
      </TableView>
    {/if}
  {/snippet}
</Frame>
