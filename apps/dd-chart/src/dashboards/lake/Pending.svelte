<script lang="ts">
  // A chart's place while it loads: its eventual height, so nothing below jumps.
  let { height, label }: { height: string; label: string } = $props();
</script>

<div style:height class="grid place-items-center rounded bg-[#f7f7f7]">
  <p class="text-sm text-[#666]">{label}</p>
</div>
