<script lang="ts">
  import { formatChange, formatQuarter } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import { loadFingerprints, type Fingerprints, type Run, type Sector } from "./load";

  const load = loadFingerprints();

  /** A sector's lowest change within a run of columns. */
  function worst(sector: Sector, d: Run): number | undefined {
    const within = sector.change.slice(d.from, d.to + 1).filter((c) => c !== undefined);
    return within.length === 0 ? undefined : Math.min(...within);
  }

  const rows = (data: Fingerprints) =>
    [data.total, ...data.sectors].map((s) => {
      const now = s.change.at(-1);
      return {
        key: s.code,
        strong: s === data.total,
        cells: [
          s.label,
          ...data.downturns.map((d) => {
            const w = worst(s, d);
            return w === undefined ? "–" : formatChange(w);
          }),
          now === undefined ? "–" : formatChange(now),
          `${String(s.shrinking)} of ${String(s.measured)}`,
        ],
      };
    });
</script>

<Section
  title="Which sectors does each downturn hit?"
  deck="Private jobs in each sector against the same quarter a year before: blue is fewer, green more. The bars count the sectors shrinking. Struck-through cells are changes in how jobs were classified."
  {load}
  what="quarterly jobs by sector (every quarterly file, about 25 MB)"
  height="466px"
>
  {#snippet children(data: Fingerprints)}
    <Heatmap {data} />
  {/snippet}
  {#snippet table(data: Fingerprints)}
    <TableView
      summary="{data.sectors.length} sectors, lowest change in each downturn"
      columns={[
        "Sector",
        ...data.downturns.map((d) => d.label),
        formatQuarter(data.quarters.at(-1) ?? 0),
        "Quarters shrinking",
      ]}
      rows={rows(data)}
    />
  {/snippet}
</Section>
