<script lang="ts">
  import { MEASURE_LABELS, type Measure, type Occupation } from "./data";

  let {
    occupations,
    code = $bindable(),
    measure = $bindable(),
  }: { occupations: Occupation[]; code: string; measure: Measure } = $props();

  const measures: Measure[] = ["wage", "employment", "lq"];
</script>

<div class="flex flex-wrap items-center gap-4">
  <select class="max-w-xl rounded border border-current/30 px-2 py-1" bind:value={code}>
    {#each occupations as occupation (occupation.code)}
      <option value={occupation.code} class={occupation.detailed ? "" : "font-bold"}>
        {occupation.detailed ? "  " : ""}{occupation.code}
        {occupation.name}
      </option>
    {/each}
  </select>
  <div class="inline-flex overflow-hidden rounded border border-current/30">
    {#each measures as key (key)}
      <label class="cursor-pointer px-3 py-1 has-checked:bg-current/15 has-checked:font-bold">
        <input class="sr-only" type="radio" bind:group={measure} value={key} />
        {MEASURE_LABELS[key]}
      </label>
    {/each}
  </div>
</div>
