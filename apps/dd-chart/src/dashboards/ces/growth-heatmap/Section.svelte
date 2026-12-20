<script lang="ts">
  import { formatJobs, formatList, formatPercent, formatYearRuns } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Heatmap from "./Heatmap.svelte";
  import { formatGrowth, loadGrowth, ordered, type Growth, type Order } from "./model";

  const load = loadGrowth();
  let order = $state<Order>("growth");
  const pct = (v: number) => formatPercent(v, 0);

  /**
   * The worst years for breadth (no two adjacent, so one downturn is named once) against the
   * typical year; the rows that shrank most and least often; and the newest year when unusually
   * many industries shrank though total jobs still grew.
   */
  function takeaway(g: Growth): string {
    const share = (year: number) => {
      const b = g.breadth.get(year);
      return b === undefined || b.of === 0 ? 0 : b.shrank / b.of;
    };
    const worst: number[] = [];
    for (const year of g.years.toSorted((a, b) => share(b) - share(a)))
      if (worst.length < 3 && worst.every((w) => Math.abs(w - year) > 1)) worst.push(year);
    const shares = g.years.map(share).toSorted((a, b) => a - b);
    const median = shares[Math.floor(shares.length / 2)] ?? 0;
    const bySteadiness = g.industries.toSorted(
      (a, b) => a.shrinking - b.shrinking || (b.longRun ?? 0) - (a.longRun ?? 0),
    );
    const [steady, fragile] = [bySteadiness[0], bySteadiness.at(-1)];
    const rows =
      steady === undefined || fragile === undefined
        ? ""
        : ` Fortunes run along the rows: ${fragile.name.toLowerCase()} shrank in ${String(fragile.shrinking)} of ${String(fragile.change.size)} years, ${steady.name.toLowerCase()} in ${String(steady.shrinking)}.`;
    const named = worst.map(
      (y, i) => `${pct(share(y))}${i === 0 ? " of industries shrank" : ""} in ${String(y)}`,
    );
    const latest = g.breadth.get(g.last);
    const now =
      latest !== undefined && latest.total > 0 && share(g.last) > median + 0.1
        ? ` Yet in ${String(g.last)} ${pct(share(g.last))} shrank while total jobs still grew ${formatGrowth(latest.total).replace("+", "")}.`
        : "";
    return `Downturns run down the columns: ${formatList(named)}, against ${pct(median)} in a typical year.${rows}${now}`;
  }

  /**
   * The years all payroll jobs fell, and the rows that ignore them: industries that grew in every
   * one of those years before the last downturn, and whether the last took them down too.
   */
  function cycle(g: Growth): string {
    const fell = g.years.filter((y) => (g.breadth.get(y)?.total ?? 0) < 0);
    if (fell.length === 0) return "";
    const last = fell.at(-1) ?? 0;
    const earlier = fell.filter((y) => y < last - 1);
    const lead = `Total payroll jobs fell in ${formatYearRuns(fell)}, the blue columns. Long green or blue rows are industries whose fortunes owe little to the cycle.`;
    const held = g.industries.filter((i) => earlier.every((y) => (i.change.get(y) ?? -1) > 0));
    if (earlier.length === 0 || held.length === 0 || held.length > 8) return lead;
    const down = held.every((i) => (i.change.get(last) ?? 0) < 0);
    return `${lead} Only ${formatList(held.map((i) => i.name.toLowerCase()))} grew in every one of ${formatYearRuns(earlier)}${down ? `; ${String(last)} took ${held.length === 1 ? "it" : "them"} down too` : ""}.`;
  }
</script>

<Frame
  title="Every industry, every year: who grew, who shrank"
  deck="Each row is an industry, and together they hold every payroll job. Each cell is a year's change in that industry's jobs: green grew, blue shrank. The bars on top are the share of industries that shrank."
  {load}
  what="annual employment by industry"
  height="912px"
  {takeaway}
>
  {#snippet controls()}
    <RadioGroup
      label="Rows"
      options={[
        { value: "growth", label: "Long-run growth" },
        { value: "supersector", label: "Grouped by supersector" },
      ]}
      bind:value={order}
    />
  {/snippet}
  {#snippet children(growth: Growth)}
    <Heatmap {growth} {order} />
  {/snippet}
  {#snippet notes(growth: Growth)}
    <p class="text-sm text-secondary">
      {cycle(growth)} The column at the right is each industry's change from {growth.first} to {growth.last}.
    </p>
    <p class="text-xs text-secondary">
      Annual averages of all employees, not seasonally adjusted. The rows are the {growth.industries
        .length} detailed industries that add up to all nonfarm jobs: BLS's level-4 private industries
      (with utilities, professional and technical services, management of companies and private education,
      which have no finer breakdown) and federal, state and local government.
    </p>
    <TableView
      summary="{growth.industries.length} industries"
      columns={[
        "Industry",
        "Supersector",
        `Jobs ${String(growth.first)}`,
        `Jobs ${String(growth.last)}`,
        "Change",
        "Years shrinking",
      ]}
      text={2}
      rows={ordered(growth.industries, order).map((i) => {
        const [from, to] = [i.jobs.get(growth.first), i.jobs.get(growth.last)];
        return {
          key: i.code,
          cells: [
            i.name,
            i.supersector,
            from === undefined ? "–" : formatJobs(from),
            to === undefined ? "–" : formatJobs(to),
            i.longRun === undefined ? "–" : formatGrowth(i.longRun),
            `${String(i.shrinking)} of ${String(i.change.size)}`,
          ],
        };
      })}
    />
  {/snippet}
</Frame>
