<script lang="ts">
  let {
    items,
    note = "",
  }: { items: readonly { dataset: string; color: string }[]; note?: string } = $props();

  const datasets = $derived(
    [...new Map(items.map((i) => [i.dataset, i.color]))].sort(([a], [b]) => a.localeCompare(b)),
  );
</script>

<div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
  {#each datasets as [dataset, color] (dataset)}
    <span class="flex items-center gap-1">
      <svg width="12" height="12"><circle cx="6" cy="6" r="5" fill={color} /></svg>
      {dataset}
    </span>
  {/each}
  <span class="flex items-center gap-1">
    <svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="currentColor" /></svg>
    data layer
  </span>
  <span class="flex items-center gap-1">
    <svg width="12" height="12">
      <circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
    raw layer
  </span>
  {#if note}<span class="opacity-60">{note}</span>{/if}
</div>
