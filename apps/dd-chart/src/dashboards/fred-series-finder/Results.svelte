<script lang="ts">
  import type { ResultRow } from "./data";

  let { rows, count }: { rows: ResultRow[]; count: number } = $props();
</script>

<p class="mb-2 text-sm">
  showing {rows.length.toLocaleString()} of {count.toLocaleString()}
</p>
<div class="overflow-x-auto">
  <table class="w-full text-left text-sm">
    <thead>
      <tr class="border-b">
        <th class="p-1">id</th>
        <th class="p-1">title</th>
        <th class="p-1">freq</th>
        <th class="p-1">units</th>
        <th class="p-1">adj</th>
        <th class="p-1">observed</th>
        <th class="p-1">updated</th>
        <th class="p-1 text-right">pop</th>
        <th class="p-1">release / source</th>
      </tr>
    </thead>
    <tbody>
      {#each rows as r (r.id)}
        <tr class="border-b align-top">
          <td class="p-1 whitespace-nowrap">
            <a href="https://fred.stlouisfed.org/series/{r.id}" target="_blank" rel="noreferrer">
              {r.id}
            </a>
          </td>
          <td class="p-1">{r.title}</td>
          <td class="p-1">{r.frequency}</td>
          <td class="p-1">{r.units}</td>
          <td class="p-1">{r.adjustment}</td>
          <td class="p-1 whitespace-nowrap">{r.observationStart} to {r.observationEnd}</td>
          <td class="p-1 whitespace-nowrap">{r.lastUpdated}</td>
          <td class="p-1 text-right">{r.popularity}</td>
          <td class="p-1">{r.release} / {r.source}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
