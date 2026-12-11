<script lang="ts">
  import { plotly } from "../../palette";
  import { ADJUSTMENTS, FREQUENCIES, RECENCIES, EMPTY_FILTERS } from "./data";
  import type { Filters, Option, Options } from "./data";

  let { filters = $bindable(), options }: { filters: Filters; options: Options } = $props();

  const toggle = (list: string[], v: string) =>
    list.includes(v) ? list.filter((x) => x !== v) : [...list, v];
  const count = (list: Option[], v: string) => list.find((o) => o.value === v)?.n ?? 0;
  const reset = () => {
    filters = {
      ...EMPTY_FILTERS,
      frequencies: [],
      adjustments: [],
      recencies: [],
    };
  };
</script>

{#snippet chips(
  label: string,
  all: readonly string[],
  key: "frequencies" | "adjustments" | "recencies",
  counts: Option[] | undefined,
)}
  <div class="flex flex-wrap items-center gap-1.5">
    <span class="w-24 text-xs font-medium uppercase opacity-70">{label}</span>
    {#each all as v, i (v)}
      {@const on = filters[key].includes(v)}
      <button
        type="button"
        class="rounded-full border px-2.5 py-0.5 text-xs"
        style:border-color={key === "frequencies" ? plotly.categorical[i] : undefined}
        style:background={on ? (key === "frequencies" ? plotly.categorical[i] : "#444") : undefined}
        style:color={on ? "white" : undefined}
        onclick={() => (filters[key] = toggle(filters[key], v))}
      >
        {v}{counts ? ` ${count(counts, v).toLocaleString()}` : ""}
      </button>
    {/each}
  </div>
{/snippet}

{#snippet select(label: string, key: "units" | "release" | "source", list: Option[])}
  <label class="flex min-w-0 flex-col gap-0.5 text-xs font-medium uppercase opacity-90">
    <span class="opacity-70">{label}</span>
    <select
      class="rounded border px-1 py-1 text-sm font-normal normal-case"
      bind:value={filters[key]}
    >
      <option value="">All</option>
      {#if filters[key] !== "" && !list.some((o) => o.value === filters[key])}
        <option value={filters[key]}>{filters[key]}</option>
      {/if}
      {#each list as o (o.value)}
        <option value={o.value}>{o.value} ({o.n.toLocaleString()})</option>
      {/each}
    </select>
  </label>
{/snippet}

<div class="flex flex-col gap-3 rounded border p-3">
  <div class="flex items-center gap-3">
    <input
      type="search"
      class="min-w-0 flex-1 rounded border px-2 py-1.5 text-sm"
      placeholder="Search series id or title, e.g. unemployment rate"
      bind:value={filters.search}
    />
    <button type="button" class="rounded border px-3 py-1.5 text-sm" onclick={reset}>Reset</button>
  </div>
  {@render chips("Frequency", FREQUENCIES, "frequencies", options.frequencies)}
  {@render chips("Adjustment", ADJUSTMENTS, "adjustments", options.adjustments)}
  {@render chips("Last updated", RECENCIES, "recencies", undefined)}
  <div class="grid gap-3 sm:grid-cols-3">
    {@render select("Units", "units", options.units)}
    {@render select("Release", "release", options.releases)}
    {@render select("Source", "source", options.sources)}
  </div>
  <div class="grid gap-3 sm:grid-cols-2">
    <label class="flex flex-col gap-0.5 text-xs font-medium uppercase">
      <span class="opacity-70">Min popularity: {filters.minPopularity}</span>
      <input type="range" min="0" max="100" bind:value={filters.minPopularity} />
    </label>
    <label class="flex flex-col gap-0.5 text-xs font-medium uppercase">
      <span class="opacity-70">Min observation span: {filters.minSpanYears} years</span>
      <input type="range" min="0" max="150" bind:value={filters.minSpanYears} />
    </label>
  </div>
</div>
