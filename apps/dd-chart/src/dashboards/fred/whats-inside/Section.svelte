<script lang="ts">
  import { formatCount, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MEASURES, loadInside, type Inside } from "./load";

  const load = loadInside();
</script>

<Frame
  title="Most series come from one release, most revisions from another"
  deck="The dataset split by FRED release, counted four ways. A ribbon follows one release from bar to bar."
  {load}
  what="series, values and versions by release"
  height="424px"
>
  {#snippet children(inside: Inside)}
    <Chart {inside} />
  {/snippet}
  {#snippet table(inside: Inside)}
    <TableView summary="{inside.releases.length} releases">
      <thead>
        <tr>
          <th>Release</th>
          {#each MEASURES as m (m.id)}
            <th>{m.label}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each inside.releases as r (r.name)}
          <tr>
            <td>{r.name}</td>
            {#each MEASURES as m (m.id)}
              <td class="whitespace-nowrap"
                >{formatCount(r.counts[m.id])}
                <span class="text-secondary"
                  >({formatShare(r.counts[m.id], inside.totals[m.id])})</span
                ></td
              >
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
