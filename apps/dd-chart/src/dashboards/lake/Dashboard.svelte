<script lang="ts">
  import Bubbles from "./Bubbles.svelte";
  import Treemap from "./Treemap.svelte";
  import { loadRatios, loadTables } from "./lake";

  const tablesLoad = loadTables();
  const ratiosLoad = tablesLoad.then(loadRatios);
  const gb = new Intl.NumberFormat("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const sum = (values: readonly number[]) => values.reduce((a, b) => a + b, 0);
</script>

<main class="mx-auto max-w-6xl space-y-4 p-4">
  <h1 class="text-2xl font-semibold">The lake</h1>

  {#await tablesLoad}
    <p>Reading the catalog…</p>
  {:then tables}
    <p class="text-sm">
      {tables.length} tables with data files, {gb.format(sum(tables.map((t) => t.bytes)) / 1e9)} GB of
      parquet, {gb.format(sum(tables.map((t) => t.rows)) / 1e9)} B rows.
    </p>

    <section class="space-y-2">
      <h2 class="font-semibold">On-disk bytes by schema and table</h2>
      <Treemap {tables} />
    </section>

    <section class="space-y-2">
      <h2 class="font-semibold">Compression ratio by table</h2>
      {#await ratiosLoad}
        <p class="text-sm">Reading one parquet footer per table…</p>
      {:then ratios}
        <Bubbles tables={ratios} />
        <p class="text-sm">
          Ratio = parquet uncompressed size (after encoding, before the codec) ÷ compressed size,
          summed over the column chunks of each table's largest data file. Bubble area is row count.
          Solid bubbles are data.* schemas, rings are raw.*.
        </p>
      {:catch error}
        <p class="text-sm text-red-600">Failed to read parquet footers: {String(error)}</p>
      {/await}
    </section>
  {:catch error}
    <p class="text-sm text-red-600">Failed to read the catalog: {String(error)}</p>
  {/await}
</main>
