<script lang="ts">
  import Filters from "./Filters.svelte";
  import Heatmap from "./Heatmap.svelte";
  import PopularityBar from "./PopularityBar.svelte";
  import Results from "./Results.svelte";
  import Scatter from "./Scatter.svelte";
  import { EMPTY_FILTERS, FREQUENCIES, options, snapshot } from "./data";
  import type { Filters as FilterState, Options, Snapshot } from "./data";

  const TOTAL = 853_468;

  let filters = $state<FilterState>({ ...EMPTY_FILTERS });
  let opts = $state<Options>();
  let snap = $state<Snapshot>();
  let updating = $state(true);
  let failure = $state("");
  let latest = 0;

  void options().then((o) => (opts = o));

  $effect(() => {
    const f = $state.snapshot(filters);
    const id = ++latest;
    updating = true;
    const timer = setTimeout(() => {
      snapshot(f).then(
        (s) => {
          if (id === latest) {
            snap = s;
            updating = false;
          }
        },
        (e: unknown) => (failure = String(e)),
      );
    }, 250);
    return () => {
      clearTimeout(timer);
    };
  });
</script>

<div class="mx-auto flex max-w-7xl flex-col gap-6 p-4">
  <header class="flex flex-wrap items-baseline gap-x-4">
    <h1 class="text-2xl font-semibold">FRED series finder</h1>
    {#if snap}
      <p class="text-lg">
        <strong>{snap.count.toLocaleString()}</strong> of {TOTAL.toLocaleString()} series
      </p>
    {/if}
    {#if updating && snap}<span class="text-sm opacity-60">updating...</span>{/if}
  </header>

  {#if failure}
    <p class="text-red-700">{failure}</p>
  {:else if !snap || !opts}
    <p class="py-16 text-center">Loading the FRED catalog (about 50 MB, usually 10 seconds)...</p>
  {:else}
    <Filters bind:filters options={opts} />

    <div class="flex flex-col gap-6 transition-opacity" class:opacity-60={updating}>
      <section>
        <h2 class="mb-1 font-medium">Most popular matching series</h2>
        <PopularityBar rows={snap.top} onpick={(id: string) => (filters.search = id)} />
      </section>

      <section class="grid gap-6 lg:grid-cols-2">
        <Heatmap
          heat={snap.unitsByFrequency}
          xLabel="frequency"
          yLabel="units"
          onpick={(x: string, y: string) => {
            filters.frequencies = [x];
            if (y !== "Other") filters.units = y;
          }}
        />
        <div class="flex flex-col gap-6">
          <Heatmap
            heat={snap.recencyByFrequency}
            xLabel="frequency"
            yLabel="last update"
            onpick={(x: string, y: string) => {
              filters.frequencies = [x];
              filters.recencies = [y];
            }}
          />
          <Heatmap
            heat={snap.recencyByDecade}
            xLabel="observation start decade"
            yLabel="last update"
            onpick={(_: string, y: string) => (filters.recencies = [y])}
          />
        </div>
      </section>

      <section class="grid gap-6 lg:grid-cols-2">
        <Scatter
          points={snap.scatter}
          x="spanYears"
          xLabel="Observation span (years)"
          frequencies={FREQUENCIES}
        />
        <Scatter
          points={snap.scatter}
          x="updatedDays"
          xLabel="Days since last update"
          frequencies={FREQUENCIES}
        />
      </section>

      <section>
        <h2 class="mb-1 font-medium">Top matches</h2>
        <Results rows={snap.results} count={snap.count} />
      </section>
    </div>
  {/if}
</div>
