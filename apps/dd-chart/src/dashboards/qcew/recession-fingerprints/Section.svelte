<script lang="ts">
  import { formatChange, formatQuarter } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import { loadFingerprints, shrinking, type Fingerprints } from "./load";

  const load = loadFingerprints();

  /** The lowest of a run of changes; none where part of the run is not drawn. */
  const lowest = (changes: readonly (number | undefined)[]) =>
    changes.every((c) => c !== undefined) ? formatChange(Math.min(...changes)) : "–";
</script>

<Section
  title="Which sectors does each downturn hit?"
  deck="Private jobs against the same quarter a year before: green is more, blue fewer. Brackets mark downturns, two or more quarters with private jobs down; the sectors they hit hardest are on top. Struck-through cells are breaks in the data, not real changes."
  {load}
  what="quarterly jobs by sector"
  height="466px"
>
  {#snippet children(data: Fingerprints)}
    <Heatmap {data} />
  {/snippet}
  {#snippet table({ quarters, preliminary, sectors, total, downturns }: Fingerprints)}
    {@const latest = quarters.at(-1) ?? 0}
    <TableView
      summary="{sectors.length} sectors, lowest change in each downturn"
      columns={[
        "Sector",
        ...downturns.map((d) => d.label),
        `${formatQuarter(latest)}${preliminary.has(latest) ? " (preliminary)" : ""}`,
        "Quarters shrinking",
      ]}
      rows={[total, ...sectors].map((s) => ({
        key: s.code,
        strong: s === total,
        cells: [
          s.label,
          ...downturns.map((d) => lowest(s.change.slice(d.from, d.to + 1))),
          lowest(s.change.slice(-1)),
          shrinking(s.change).text,
        ],
      }))}
    />
  {/snippet}
</Section>
