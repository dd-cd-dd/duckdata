<script lang="ts">
  import { formatSigned } from "../format";
  import Frame from "../Frame.svelte";
  import { loadQuarters, PANELS, type Quarter } from "./load";
  import Panel from "./Panel.svelte";

  const load = loadQuarters();
  // The quarter read out, which every panel rules, and the title of the panel it is read in.
  let active = $state.raw<{ readonly i: number; readonly title: string }>();
</script>

<Frame
  title="The premium for a low credit score has shrunk since 2019"
  deck="How far 30-year fixed mortgage rates sit above or below a benchmark (conforming loan, score 740 or more, at least 20% down), in basis points (0.01 percentage point), quarterly averages."
  {load}
  what="Optimal Blue's daily mortgage rates"
  height="604px"
  summary={(quarters: readonly Quarter[]) => `${String(quarters.length)} quarters`}
>
  {#snippet children(quarters: readonly Quarter[])}
    <!-- The two credit panels side by side, the busier loan types across the full width below. -->
    <div class="grid gap-x-8 gap-y-4 md:grid-cols-2">
      {#each PANELS as panel, i (panel.title)}
        <div class={["min-w-0", i === 2 && "md:col-span-2"]}>
          <Panel {panel} {quarters} bind:active />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet table(quarters: readonly Quarter[])}
    <thead>
      <tr>
        <th rowspan="2" class="whitespace-normal">Basis points over the benchmark</th>
        {#each PANELS as panel (panel.title)}
          <th colspan={panel.lines.length}>{panel.title}</th>
        {/each}
      </tr>
      <tr>
        {#each PANELS.flatMap((p) => p.lines) as line (line.id)}
          <th title={line.id}>{line.label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each quarters.toReversed() as quarter (quarter.label)}
        <tr>
          <td>{quarter.label}</td>
          {#each PANELS.flatMap((p) => p.lines) as line (line.id)}
            {@const bp = quarter.spreads.get(line.id)}
            <td>{bp === undefined ? "" : formatSigned(bp)}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
