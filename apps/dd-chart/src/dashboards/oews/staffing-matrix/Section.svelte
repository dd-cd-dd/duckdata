<script lang="ts">
  import { YEAR } from "../data";
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadMatrix, type Matrix, type Sector } from "./load";

  const load = loadMatrix();
  /** The sector whose industries are shown under it, or "". */
  let open = $state("");

  /** The single-minded sectors, the groups found in every sector, and the mixed sectors. */
  function takeaway(m: Matrix): string {
    const shareAt = (s: Sector, j: number): number => {
      const c = s.cells[j];
      return c?.kind === "share" ? c.share : 0;
    };
    const peaks = m.sectors
      .map((s) => {
        const j = m.groups.reduce((best, _, k) => (shareAt(s, k) > shareAt(s, best) ? k : best), 0);
        return { sector: s, peak: shareAt(s, j), group: m.groups[j] };
      })
      .toSorted((a, b) => b.peak - a.peak);
    const led = peaks.filter((p) => p.peak >= 0.4).length;
    const mixed = peaks
      .filter((p) => p.peak < 0.25)
      .toSorted((a, b) => b.sector.jobs - a.sector.jobs);
    const everywhere = m.groups
      .map((g, j) => {
        const all = m.sectors.map((s) => shareAt(s, j));
        return { name: g.short.toLowerCase(), lo: g.floor, hi: Math.max(...all), on: g.everywhere };
      })
      .filter((g) => g.on)
      .toSorted((a, b) => b.lo - a.lo);
    const range = (g: { lo: number; hi: number }) =>
      `${String(Math.round(g.lo * 100))}% and ${String(Math.round(g.hi * 100))}%`;
    const [lead] = peaks;
    const [one, two] = everywhere;
    return [
      lead?.group
        ? `${String(led)} of the ${String(m.sectors.length)} sectors get at least 40% of their jobs from one occupation group, up to ${formatPercent(lead.peak)} ${lead.group.short.toLowerCase()} in ${lead.sector.short.toLowerCase()}.`
        : "",
      one
        ? `${one.name[0]?.toUpperCase() ?? ""}${one.name.slice(1)} is between ${range(one)} of every sector${two ? `, ${two.name} between ${range(two)}` : ""}.`
        : "",
      mixed.length > 1
        ? `In ${String(mixed.length)} sectors no group reaches a quarter, among them ${mixed
            .slice(0, 2)
            .map((p) => p.sector.short.toLowerCase())
            .join(" and ")}.`
        : "",
    ]
      .filter((s) => s !== "")
      .join(" ");
  }
</script>

<Frame
  title="Which occupations each industry is made of"
  deck="Each row is a sector's jobs in May {YEAR}, split across the 22 major occupation groups; the lighter the cell, the larger the group's share. Rows and columns are ordered by the data, from serving people at the top left, through office work, to making and moving things at the bottom right."
  {load}
  reading="May {YEAR} staffing patterns by industry"
  height="h-[840px] md:h-[780px]"
>
  {#snippet children(matrix: Matrix)}
    <p class="text-sm">{takeaway(matrix)}</p>
    <div class="on-black">
      <Chart {matrix} bind:open />
    </div>
    <p class="text-sm text-secondary">
      The light cells run down a diagonal: most sectors are built around one signature group of
      work. The two columns set apart on the right are lit in every row. Click a dim, mixed row to
      split it into its industries: most turn out to be several single-minded industries side by
      side.
    </p>
    <p class="text-xs text-secondary">
      Public schools and hospitals are in education and health care; the Postal Service is in
      transportation. A dash is a pair BLS published no share for, so a row can add up to a little
      less than 100%.
    </p>
  {/snippet}
</Frame>
