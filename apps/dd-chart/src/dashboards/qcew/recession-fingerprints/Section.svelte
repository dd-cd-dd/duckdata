<script lang="ts">
  import { formatChange, formatList, formatQuarter, formatYears } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import { ARTIFACTS, loadFingerprints, type Fingerprints, type Run, type Sector } from "./load";

  const load = loadFingerprints();

  /** A sector's lowest change within a run of columns. */
  function worst(sector: Sector, d: Run): number | undefined {
    const within = sector.change.slice(d.from, d.to + 1).filter((c) => c !== undefined);
    return within.length === 0 ? undefined : Math.min(...within);
  }

  /** Who each downturn hit hardest, then how broad the shrinking is now against total growth. */
  function takeaway(data: Fingerprints): string {
    const hit = data.downturns.flatMap((d) => {
      const [first] = data.sectors
        .flatMap((s) => {
          const w = worst(s, d);
          return w === undefined ? [] : [{ s, w }];
        })
        .toSorted((a, b) => a.w - b.w);
      return first === undefined
        ? []
        : [`${first.s.label.toLowerCase()} in ${d.label} (${formatChange(first.w)})`];
    });
    const lead = hit.length === 0 ? "" : `Hardest hit in each downturn: ${formatList(hit)}.`;
    const last = data.quarters.length - 1;
    const [b, t, q] = [data.breadth[last], data.total.change[last], data.quarters[last]];
    if (b === undefined || t === undefined || q === undefined) return lead;
    const words = `${String(b.shrank)} of ${String(b.of)} sectors had fewer jobs than a year before`;
    if (data.split === undefined) return `${lead} In ${formatQuarter(q)}, ${words}.`;
    const before = data.quarters[data.split.since ?? -1];
    return `${lead} In ${formatQuarter(q)}, ${words}, yet private jobs grew ${formatChange(t).replace("+", "")}: ${before === undefined ? "no earlier quarter of growth had so many shrinking" : `no quarter of growth had so many shrinking since ${formatQuarter(before)}`}.`;
  }

  /** The bottom row's few shrinking quarters, by year: "4 of 138 quarters, all in 2020–21". */
  function steadiest(data: Fingerprints): string {
    const s = data.sectors.at(-1);
    if (s === undefined) return "";
    const years = [
      ...new Set(
        s.change.flatMap((c, i) =>
          c !== undefined && c < 0 ? [Math.floor((data.quarters[i] ?? 0) / 4)] : [],
        ),
      ),
    ];
    const [a, b] = [years[0] ?? 0, years.at(-1) ?? 0];
    const span =
      years.length > 0 && b - a === years.length - 1 && years.length <= 2
        ? `, all in ${formatYears(a, b)}`
        : "";
    return `${s.label} shrank in ${String(s.shrinking)} of ${String(s.measured)} quarters${span}.`;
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
  title="Every downturn has its own fingerprint"
  deck="Each row is a private industry sector, each column a quarter. Blue is fewer jobs than in the same quarter a year before, green more. The bars on top count the sectors shrinking."
  {load}
  what="quarterly jobs by sector (every quarterly file, about 25 MB)"
  height="480px"
>
  {#snippet children(data: Fingerprints)}
    <p class="text-sm">{takeaway(data)}</p>
    <Heatmap {data} />
  {/snippet}
  {#snippet notes(data: Fingerprints)}
    <p class="text-sm text-secondary">
      Read down from each bracket, a stretch when private jobs were fewer than a year before, to see
      which sectors that downturn took and how deep. Rows run from the sectors that lose most while
      private jobs are falling to those that grow through it: {steadiest(data)}
    </p>
    <p class="text-xs text-secondary">
      Jobs are the average of the quarter's three monthly counts, not seasonally adjusted, so each
      quarter is compared with the same quarter a year before. Unclassified, which starts in 2001,
      is left out. Struck-through cells are changes in how jobs were classified or reported, not in
      jobs ({ARTIFACTS.length}
      cases; hover one for what happened).
      {#if data.preliminary < data.quarters.length}
        Quarters from {formatQuarter(data.quarters[data.preliminary] ?? 0)} are preliminary.
      {/if}
    </p>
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
