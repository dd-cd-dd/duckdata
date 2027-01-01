<script lang="ts">
  import { loadDataFiles, type DataFile, type Load } from "../catalog";
  import { focus } from "../focus.svelte";
  import Frame from "../Frame.svelte";
  import { resolve, scopeOf, type Lake } from "../hierarchy";
  import Pending from "../Pending.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Swatch from "../Swatch.svelte";
  import TableView from "../TableView.svelte";
  import { COPY, TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { LEVELS, MIN_VIOLIN, buildView, type Level, type Position, type Variable } from "./model";

  let { lake }: { lake: Lake } = $props();

  const at = $derived(resolve(lake, focus.id));
  const scope = $derived(scopeOf(at));
  let load = $state.raw<Load<readonly DataFile[]>>({ state: "loading" });
  loadDataFiles().then(
    // The log axis needs rows above zero.
    (files) => (load = { state: "ready", value: files.filter((f) => f.rows > 0) }),
    (error: unknown) => (load = { state: "failed", error: String(error) }),
  );

  let variable = $state<Variable>("bytes");
  let position = $state<Position>("actual");
  let chosen = $state<Level>("dataset");
  // A scope too deep for the chosen level shows the next one down, leaving the choice as it was.
  const depth = $derived(scope.path.length);
  const level = $derived(LEVELS.indexOf(chosen) >= depth ? chosen : (LEVELS[depth] ?? "table"));
  const view = $derived(
    load.state === "ready"
      ? buildView(lake, load.value, { variable, level, position, scope })
      : undefined,
  );
  const dotted = $derived(view?.rows.some((row) => row.violin === undefined) === true);
  const deck = $derived(
    `One dot per parquet file, one row per ${level}. The open dot is the median and the bar the middle 80% of files.` +
      (dotted ? ` A ${level} with under ${String(MIN_VIOLIN)} files shows only its dots.` : ""),
  );
</script>

<Frame title="Are the lake's files a sensible size?" {deck}>
  {#if load.state === "loading"}
    <Pending height="560px" label="Reading the catalog's data files…" />
  {:else if load.state === "failed"}
    <p class={COPY.failed}>Could not read the catalog's data files: {load.error}</p>
  {:else if view === undefined || view.rows.length === 0}
    <p class={COPY.caption}>{scope.id === "" ? "The lake" : scope.id} has no parquet files.</p>
  {:else}
    <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
      <RadioGroup
        label="Value"
        options={[
          { value: "bytes", label: "File size" },
          { value: "rows", label: "Rows per file" },
        ]}
        bind:value={variable}
      />
      <RadioGroup
        label="Group by"
        options={[
          { value: "layer", label: "Layer" },
          { value: "source", label: "Source" },
          { value: "dataset", label: "Dataset" },
          { value: "table", label: "Table" },
        ]}
        bind:value={() => level, (l) => (chosen = l)}
        disabled={LEVELS.slice(0, depth)}
        hints={{
          layer: "raw and data",
          source: "e.g. raw.bls",
          dataset: "e.g. raw.bls.qcew",
          table: "e.g. raw.bls.qcew.qtrly_singlefile",
        }}
      />
      <RadioGroup
        label="Position"
        options={[
          { value: "actual", label: "Actual values" },
          { value: "relative", label: "Relative to median" },
        ]}
        bind:value={position}
      />
    </div>
    <Chart {view} selected={at.id} />
  {/if}
  {#snippet table()}
    {#if view !== undefined && view.rows.length > 0}
      <TableView count={view.rows.length} noun="row">
        <table class={TABLE.table}>
          <thead>
            <tr class={TABLE.head}>
              <th class={TABLE.th}>Row</th>
              {#each view.rows[0]?.cells as cell (cell.label)}
                <th class={TABLE.thNum}>{cell.label}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each view.rows as row (row.key)}
              {@const on = row.key === at.id}
              <tr class={[TABLE.row, on ? "bg-track font-medium" : "hover:bg-wash"]}>
                <th scope="row" class={[TABLE.td, "text-left font-normal"]}>
                  <button
                    type="button"
                    class="inline-flex cursor-pointer items-center gap-2 text-left font-mono hover:underline"
                    title={row.title}
                    aria-current={on ? "true" : undefined}
                    onclick={() => {
                      focus.set(row.node.id);
                    }}
                  >
                    <Swatch paint={row.node.paint} />
                    {row.dim}{row.strong}
                  </button>
                </th>
                {#each row.cells as cell (cell.label)}
                  <td class={TABLE.num}>{cell.value}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </TableView>
    {/if}
  {/snippet}
</Frame>
