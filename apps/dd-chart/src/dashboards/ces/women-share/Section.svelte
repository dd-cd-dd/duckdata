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
  title="Since {BASE}, women's share of jobs has risen only because jobs moved between industries"
  deck="Women's share of payroll jobs, and what it would be had each supersector kept its {BASE} share of all jobs; then each supersector's path, year by year."
  {load}
  what="women's employment by industry"
  height="420px"
>
  {#snippet children(lines: Shares)}
    <div class="grid grid-cols-1 items-start gap-x-8 gap-y-4 lg:grid-cols-2">
      <Lines {lines} />
      <Paths {lines} />
    </div>
  {/snippet}
  {#snippet table({ sectors, marks }: Shares)}
    <TableView
      summary="{sectors.length} supersectors"
      columns={[
        "Supersector",
        ...marks.map(({ year }) => `Women ${String(year)}`),
        ...marks.map(({ year }) => `Of all jobs ${String(year)}`),
      ]}
      rows={[
        ...sectors.toReversed().map((s) => ({
          key: s.code,
          cells: [
            s.name,
            ...s.marks.map((p) => formatPercent(p.women)),
            ...s.marks.map((p) => formatPercent(p.jobs)),
          ],
        })),
        ...(["total", "fixed"] as const).map((key) => ({
          key,
          strong: true,
          cells: [
            key === "total" ? "All payroll jobs" : `With the ${String(BASE)} industry mix`,
            ...marks.map((y) => formatPercent(y[key])),
            ...marks.map(() => ""),
          ],
        })),
      ]}
    />
  {/snippet}
</Frame>
