<script lang="ts">
  import { formatPercent, formatPoints } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Lines from "./Lines.svelte";
  import { BASE, loadWomen, type Women } from "./model";
  import Paths from "./Paths.svelte";

  const load = loadWomen();
  const change = (v: readonly number[], from: number, to: number) => (v[to] ?? 0) - (v[from] ?? 0);

  /** The three shares that tell the rise, and what the latest would be had the industry mix stood still. */
  function takeaway({ lines }: Women): string {
    const end = lines.years.length - 1;
    const [first, latest] = [lines.years[0] ?? 0, lines.years[end] ?? 0];
    const pct = (v: readonly number[], i: number) => formatPercent(v[i] ?? 0);
    const held = change(lines.fixed, lines.base, end) < 0;
    return `Women held ${pct(lines.total, 0)} of payroll jobs in ${String(first)}, ${pct(lines.total, lines.base)} in ${String(BASE)} and ${pct(lines.total, end)} in ${String(latest)}. Held at the ${String(BASE)} mix of industries, the ${String(latest)} share would be ${pct(lines.fixed, end)}${held ? `, below ${String(BASE)}'s: the yellow gap, the move of jobs between industries, is the whole of the rise since` : ": the yellow gap is what the move of jobs between industries added"}.`;
  }

  /** How the paths run before and after BASE: inside how many sectors the share rose, and the two whose weight moved most. */
  function paths({ lines }: Women): string {
    const end = lines.years.length - 1;
    const n = lines.sectors.length;
    const rose = lines.sectors.filter((s) => change(s.shares, 0, lines.base) > 0).length;
    const since = lines.sectors.filter((s) => change(s.shares, lines.base, end) > 0).length;
    const byMix = lines.sectors.toSorted(
      (a, b) => change(b.weights, lines.base, end) - change(a.weights, lines.base, end),
    );
    const [grew, shrank] = [byMix[0], byMix.at(-1)];
    const weight = (s: Women["lines"]["sectors"][number]) =>
      `${formatPercent(s.weights[lines.base] ?? 0)} to ${formatPercent(s.weights[end] ?? 0)}`;
    const moved =
      grew === undefined || shrank === undefined
        ? ""
        : `: ${grew.short.toLowerCase()} went from ${weight(grew)} of all jobs and ${shrank.short.toLowerCase()} from ${weight(shrank)}`;
    return `Until ${String(BASE)} the paths run right: women's share rose inside ${rose === n ? "all" : `${String(rose)} of the`} ${String(n)} supersectors. Since then they run up or down${moved}, while women's share rose inside only ${String(since)} and fell inside ${String(n - since)}.`;
  }
</script>

<Frame
  title="Women's share of payroll jobs: rising for the country, flat inside industries"
  deck="Women as a share of jobs on payrolls, annual averages. Left, the country, and what it would have been had each of the 11 supersectors kept its {BASE} share of all jobs. Right, each supersector's path year by year: across is women's share inside it, up and down is how much of all work it holds."
  {load}
  what="women's employment by industry"
  height="420px"
  {takeaway}
>
  {#snippet children(women: Women)}
    <div class="grid gap-x-8 gap-y-4 lg:grid-cols-2">
      <Lines lines={women.lines} />
      <Paths lines={women.lines} />
    </div>
  {/snippet}
  {#snippet notes(women: Women)}
    {@const { lines, check } = women}
    {@const first = lines.years[0] ?? 0}
    {@const end = lines.years.length - 1}
    {@const latest = lines.years[end] ?? 0}
    <p class="text-sm text-secondary">{paths(women)}</p>
    <p class="text-xs text-secondary">
      Not seasonally adjusted. The same split over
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
