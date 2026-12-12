<script lang="ts">
  import type { Component } from "svelte";

  // A dashboard is src/dashboards/<name>/Dashboard.svelte; nothing else needs to know it exists.
  const dashboards = import.meta.glob<{ default: Component }>("./dashboards/*/Dashboard.svelte");
  const names = Object.keys(dashboards).map((path) => path.split("/")[2] ?? path);

  let hash = $state(location.hash);
  const name = $derived(hash.slice(2).split("/")[0] ?? "");
  const load = $derived(dashboards[`./dashboards/${name}/Dashboard.svelte`]);
</script>

<svelte:window onhashchange={() => (hash = location.hash)} />

{#if load}
  <p><a href="#/">All dashboards</a></p>
  {#await load() then { default: Dashboard }}
    <Dashboard />
  {/await}
{:else}
  <h1>Lake charts</h1>
  <ul>
    {#each names as dashboard (dashboard)}
      <li><a href="#/{dashboard}">{dashboard}</a></li>
    {:else}
      <li>No dashboards yet.</li>
    {/each}
  </ul>
{/if}
