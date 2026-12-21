<script lang="ts">
  // A chart's place while it is read, its eventual height so nothing below jumps: what is being
  // read, or what could not be.
  let { height, label, error = "" }: { height: string; label: string; error?: string } = $props();
</script>

<div class="grid place-items-center rounded bg-wash px-4 {height}">
  {#if error === ""}
    <p class="text-center text-sm text-secondary">{label}</p>
  {:else}
    <p class="on-white rounded px-2 py-1 text-sm break-words text-red-700">{error}</p>
  {/if}
</div>
