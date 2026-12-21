<script lang="ts">
  import { formatSigned } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import { loadSpreads } from "./load";
  import { buildSpreads, type Spreads } from "./model";
  import Panel from "./Panel.svelte";

  const load = loadSpreads().then(buildSpreads);
  // The quarter under the pointer in any panel: every panel rules it.
  let active = $state<number>();
</script>

<Frame
  title="The premium for a low credit score has shrunk since 2019"
  deck="How much more a 30-year fixed mortgage costs than for the best-priced borrower (conforming loan, score 740 or more, at least 20% down), in basis points (0.01 point), quarterly averages."
  {load}
  what="Optimal Blue's daily mortgage rates"
  height="604px"
>
  {#snippet children(spreads: Spreads)}
    <!-- One top for every panel, each its own bottom: the credit panels never go below 0. -->
    {@const hi = Math.ceil(spreads.extent[1] / 20) * 20}
    <!-- The two credit panels side by side, the busier loan types across the full width below. -->
    <div class="grid gap-x-8 gap-y-4 md:grid-cols-2">
      {#each spreads.panels as panel, i (panel.title)}
        <div class={["min-w-0", i === 2 && "md:col-span-2"]}>
          <Panel
            {panel}
            quarters={spreads.quarters}
            domain={[Math.floor(panel.extent[0] / 20) * 20, hi]}
            bind:active
          />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet table(spreads: Spreads)}
    <TableView
      summary="{spreads.panels.reduce((n, p) => n + p.lines.length, 0)} indices, yearly means"
    >
      <thead>
        <tr>
          <th>Basis points over the best-priced</th>
          {#each spreads.years as year (year)}
            <th>{year}</th>
          {/each}
        </tr>
      </thead>
      {#each spreads.panels as panel (panel.title)}
        <tbody>
          <tr>
            <th colspan={spreads.years.length + 1} class="text-secondary">{panel.title}</th>
          </tr>
          {#each panel.lines as line (line.id)}
            <tr>
              <td title={line.id}>{line.label}</td>
              {#each spreads.years as year (year)}
                {@const bp = line.years.get(year)}
                <td>{bp === undefined ? "" : formatSigned(bp)}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      {/each}
    </TableView>
  {/snippet}
</Frame>
