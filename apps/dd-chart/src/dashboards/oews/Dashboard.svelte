<script lang="ts">
  import Controls from "./Controls.svelte";
  import StateMap from "./StateMap.svelte";
  import {
    loadOccupations,
    loadStateValues,
    MEASURE_LABELS,
    type Measure,
    type Occupation,
    type StateValues,
  } from "./data";

  let code = $state("15-1252");
  let measure = $state<Measure>("wage");
  let year = $state(0);
  let occupations = $state<Occupation[]>([]);
  let stateValues = $state<StateValues>();

  void loadOccupations().then((loaded) => {
    year = loaded.year;
    occupations = loaded.occupations;
  });

  $effect(() => {
    const requested = code;
    void loadStateValues(requested).then((loaded) => {
      if (requested === code) stateValues = loaded;
    });
  });

  const name = $derived(occupations.find((o) => o.code === code)?.name ?? code);
</script>

<div class="flex flex-col gap-3 p-4">
  <h1 class="text-xl font-bold">OEWS by state, {year || ""}: {name}</h1>
  {#if stateValues && occupations.length > 0}
    <Controls {occupations} bind:code bind:measure />
    <p class="text-sm opacity-70">{MEASURE_LABELS[measure]}, May {year} estimates.</p>
    <div class="h-[520px]">
      <StateMap values={stateValues[measure]} {measure} />
    </div>
    <p class="text-xs opacity-60">Source: BLS OEWS, lake.data.bls.oews.state</p>
  {:else}
    <p>Loading from the lake...</p>
  {/if}
</div>
