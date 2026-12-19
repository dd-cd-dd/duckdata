<script lang="ts">
  // A chart's place while it loads: its eventual height, so nothing below jumps.
  let { height, label }: { height: string; label: string } = $props();
</script>

<div style:height class="grid place-items-center rounded bg-wash">
  <p class="text-sm text-secondary">{label}</p>
</div>
