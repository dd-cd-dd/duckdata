<script lang="ts">
  // A View for tests of the view's machinery, so they need no real tool's.
  let { shown }: { shown: { note: string } } = $props();
</script>

<p>{shown.note}</p>
