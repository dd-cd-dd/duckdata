<script lang="ts">
  // A chart's place while it is read, its eventual height so nothing below jumps: what is being
  // read, or what could not be.
  let { height, label, error = "" }: { height: string; label: string; error?: string } = $props();
</script>

<div class="grid place-items-center rounded bg-[#f7f7f7] px-4 {height}">
  {#if error === ""}
    <p class="text-center text-sm text-[#666]">{label}</p>
  {:else}
    <p class="text-sm break-words text-red-700">{error}</p>
  {/if}
</div>
