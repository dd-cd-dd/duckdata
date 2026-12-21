<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Lines from "./Lines.svelte";
  import { BASE, loadLines, type Lines as Shares } from "./model";
  import Paths from "./Paths.svelte";

  const load = loadLines();
</script>

<Frame
  title="Since 1990, women's share of jobs has risen only because jobs moved between industries"
  deck="Women's share of payroll jobs, and what it would be had each supersector kept its 1990 share of all jobs; then each supersector's path, year by year."
  {load}
  what="women's employment by industry"
  height="420px"
>
  {#snippet children(lines: Shares)}
    <div class="grid gap-x-8 gap-y-4 lg:grid-cols-2">
      <Lines {lines} />
      <Paths {lines} />
    </div>
  {/snippet}
  {#snippet table(lines: Shares)}
    {@const first = lines.years[0] ?? 0}
    {@const end = lines.years.length - 1}
    {@const latest = lines.years[end] ?? 0}
    <TableView
      summary="{lines.sectors.length} supersectors"
      columns={[
        "Supersector",
        ...[first, BASE, latest].map((y) => `Women ${String(y)}`),
        ...[first, BASE, latest].map((y) => `Of all jobs ${String(y)}`),
      ]}
      rows={[
        ...lines.sectors
          .toSorted((a, b) => (b.shares[end] ?? 0) - (a.shares[end] ?? 0))
          .map((s) => ({
            key: s.code,
            cells: [
              s.name,
              ...[s.shares, s.weights].flatMap((v) =>
                [0, lines.base, end].map((i) => formatPercent(v[i] ?? 0)),
              ),
            ],
          })),
        {
          key: "total",
          strong: true,
          cells: [
            "All payroll jobs",
            ...[0, lines.base, end].map((i) => formatPercent(lines.total[i] ?? 0)),
            "",
            "",
            "",
          ],
        },
      ]}
    />
  {/snippet}
</Frame>
