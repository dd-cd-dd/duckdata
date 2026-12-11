<script lang="ts">
  import Beeswarm from "./Beeswarm.svelte";
  import Bubbles from "./Bubbles.svelte";
  import Partition from "./Partition.svelte";
  import Treemap from "./Treemap.svelte";
  import { loadFiles } from "./files";
  import { loadRatios, loadTables } from "./lake";
  import { loadColumns } from "./schema";

  const tablesLoad = loadTables();
  const ratiosLoad = tablesLoad.then(loadRatios);
  const filesLoad = tablesLoad.then(loadFiles);
  const columnsLoad = loadColumns();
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
      <p class="text-sm">
        Lake storage by layer, source, dataset and table. Tile area is compressed bytes; outlines
        mark the groups.
      </p>
    </section>

    <section class="space-y-2">
      <h2 class="font-semibold">Compression by table</h2>
      {#await ratiosLoad}
        <p class="text-sm">Reading one parquet footer per table…</p>
      {:then ratios}
        <Bubbles tables={ratios} />
        <p class="text-sm">
          Each bubble is a table: x is compressed bytes and y is uncompressed bytes (after encoding,
          before the codec), summed over the column chunks of the table's largest data file. Bubble
          area is the whole table's row count. Diagonals mark constant compression ratios. Solid
          bubbles are data.* schemas, rings are raw.*.
        </p>
      {:catch error}
        <p class="text-sm text-red-600">Failed to read parquet footers: {String(error)}</p>
      {/await}
    </section>

    <section class="space-y-2">
      <h2 class="font-semibold">Every parquet file by size</h2>
      {#await filesLoad}
        <p class="text-sm">Listing data files…</p>
      {:then files}
        <Beeswarm {files} />
        <p class="text-sm">
          Each dot is one live parquet data file, placed by its size on a log scale. Filled dots are
          the data layer, outlines are raw, and colour is the dataset.
        </p>
      {:catch error}
        <p class="text-sm text-red-600">Failed to list data files: {String(error)}</p>
      {/await}
    </section>

    <section class="space-y-2">
      <h2 class="font-semibold">Schema</h2>
      {#await columnsLoad}
        <p class="text-sm">Reading columns…</p>
      {:then columns}
        <Partition {tables} {columns} />
        <p class="text-sm">
          Layer, dataset, table and column, left to right. Every leaf column counts as one unit, so
          wide tables get tall segments. Click a segment to zoom in, and click it again or use the
          breadcrumb to zoom out.
        </p>
      {:catch error}
        <p class="text-sm text-red-600">Failed to read columns: {String(error)}</p>
      {/await}
    </section>
  {:catch error}
    <p class="text-sm text-red-600">Failed to read the catalog: {String(error)}</p>
  {/await}
</main>
