<script lang="ts">
  import { formatSigned } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import { loadSpreads } from "./load";
  import { buildSpreads, takeaway, type Spreads } from "./model";
  import Panel from "./Panel.svelte";

  const load = loadSpreads().then(buildSpreads);
  // The quarter under the pointer in any panel: every panel rules it.
  let active = $state<number>();
</script>

<Frame
  title="The price of risk: mortgage rate spreads by borrower and programme"
  deck="How much more a 30-year fixed mortgage costs on the same day than for the best-priced borrower (a conforming loan, credit score 740 or more, at least 20% down), in basis points: quarterly means of Optimal Blue's daily rate-lock indices. Hover or use the arrow keys for any quarter."
>
  <Loaded {load} what="Optimal Blue's daily mortgage rates" height="620px">
    {#snippet children(spreads: Spreads)}
      <!-- One top for every panel, each its own bottom: the credit panels never go below 0. -->
      {@const hi = Math.ceil((spreads.extent[1] + 4) / 10) * 10}
      <p class="text-sm">{takeaway(spreads)}</p>
      <!-- The two credit panels side by side, the busier loan types across the full width below. -->
      <div class="on-black">
        <div class="grid gap-x-8 gap-y-4 md:grid-cols-2">
          {#each spreads.panels as panel, i (panel.title)}
            <div class={["min-w-0", i === 2 && "md:col-span-2"]}>
              <Panel
                {panel}
                quarters={spreads.quarters}
                domain={[Math.floor((panel.extent[0] - 4) / 10) * 10, hi]}
                bind:active
              />
            </div>
          {/each}
        </div>
      </div>
      <p class="text-sm text-secondary">
        Each line is a kind of borrower, measured against the best-priced one, so the market's own
        swings drop out. The low-score lines have sunk toward the rest since 2019, and FHA and jumbo
        have crossed the grey conforming line in opposite directions. VA loans are cheapest
        throughout.
      </p>
      <p class="text-xs text-secondary">
        Conforming is every conforming loan together. A basis point is 0.01 percentage point. The
        15-year conforming index (about 60 bp below; it prices the term, not the borrower) and the
        non-adjusted conforming index are left out.
      </p>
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
  </Loaded>
</Frame>
