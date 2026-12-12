<script lang="ts">
  import { formatPercent, formatPoints } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Lines from "./Lines.svelte";
  import { BASE, loadWomen, type Women } from "./model";
  import Paths from "./Paths.svelte";

  const load = loadWomen();
</script>

<Frame
  title="Women's share of payroll jobs: rising for the country, flat inside industries"
  deck="Women as a share of jobs on payrolls, annual averages. Left, the country, and what it would have been had each of the 11 supersectors kept its {BASE} share of all jobs. Right, each supersector's path year by year: across is women's share inside it, up and down is how much of all work it holds."
  {load}
  what="women's employment by industry"
  height="420px"
>
  {#snippet children({ lines, check }: Women)}
    {@const first = lines.years[0] ?? 0}
    {@const end = lines.years.length - 1}
    {@const latest = lines.years[end] ?? 0}
    <div class="grid gap-x-8 gap-y-4 lg:grid-cols-2">
      <Lines {lines} />
      <Paths {lines} />
    </div>
    {@const change = (v: readonly number[], from: number, to: number) =>
      (v[to] ?? 0) - (v[from] ?? 0)}
    {@const rose = lines.sectors.filter((s) => change(s.shares, 0, lines.base) > 0).length}
    {@const since = lines.sectors.filter((s) => change(s.shares, lines.base, end) > 0).length}
    {@const byMix = [...lines.sectors].sort(
      (a, b) => change(b.weights, lines.base, end) - change(a.weights, lines.base, end),
    )}
    {@const [grew, shrank] = [byMix[0], byMix.at(-1)]}
    <p class="text-sm text-[#666]">
      Women held {formatPercent(lines.total[0] ?? 0)} of payroll jobs in {first},
      {formatPercent(lines.total[lines.base] ?? 0)} in {BASE} and {formatPercent(
        lines.total[end] ?? 0,
      )} in
      {latest}. Until {BASE} the paths run right: women's share rose inside {rose ===
      lines.sectors.length
        ? "all"
        : `${String(rose)} of the`}
      {lines.sectors.length} supersectors. Since then they run up or down{#if grew !== undefined && shrank !== undefined}:
        {grew.short} went from {formatPercent(grew.weights[lines.base] ?? 0)} to {formatPercent(
          grew.weights[end] ?? 0,
        )} of all jobs and {shrank.short} from {formatPercent(shrank.weights[lines.base] ?? 0)} to {formatPercent(
          shrank.weights[end] ?? 0,
        )}{/if}, while women's share rose inside only {since} and fell inside {lines.sectors
        .length - since}. Held at the {BASE} mix, the {latest} share would be {formatPercent(
        lines.fixed[end] ?? 0,
      )}, below
      {BASE}'s: the red gap is the whole of the rise.
    </p>
    <p class="text-xs text-[#666]">
      BLS Current Employment Statistics, not seasonally adjusted. The same split over
      {check.industries} detailed industries covering all of nonfarm ({check.missing} small ones publish
      no count of women): with {BASE} shares of women and {check.year} jobs the share would be
      {formatPercent(check.mixOnly)} against the actual {formatPercent(check.actual)}; with {check.year}
      shares and {BASE} jobs, {formatPercent(check.withinOnly)} ({formatPoints(
        check.withinOnly - check.start,
        true,
      )} on {BASE}). The early counts for Other services climb unusually fast and may reflect
      changing coverage.
    </p>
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
