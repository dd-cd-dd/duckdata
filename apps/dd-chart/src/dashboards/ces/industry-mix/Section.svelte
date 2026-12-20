<script lang="ts">
  import { formatList } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { formatValue, loadMix, ordinal, type Measure, type Mix } from "./model";

  const load = loadMix();
  let measure = $state<Measure>("share");

  function takeaway(mix: Mix): string {
    const m = mix.manufacturing;
    const end = mix.years.length - 1;
    const [first, last] = [mix.years[0] ?? 0, mix.years.at(-1) ?? 0];
    if (measure === "share") {
      const pct = (v: number | undefined) => formatValue(v ?? 0, "share");
      const clinic = mix.sectors.find((s) => s.highlight && s !== m);
      return `Manufacturing went from the ${ordinal(m.rank[0] ?? 0)} sector, with ${pct(m.share[0])} of nonfarm jobs in ${String(first)}, to the ${ordinal(m.rank[end] ?? 0)}, with ${pct(m.share[end])} in ${String(last)}${clinic ? `; ${clinic.name.toLowerCase()} went from ${pct(clinic.share[0])} to ${pct(clinic.share[end])}` : ""}.`;
    }
    const peak = m.jobs.reduce((best, v, i) => (v > (m.jobs[best] ?? 0) ? i : best), 0);
    const jobs = (v: number | undefined) => formatValue(v ?? 0, "jobs");
    const more = (m.jobs[end] ?? 0) > (m.jobs[0] ?? 0);
    return `Manufacturing jobs peaked at ${jobs(m.jobs[peak])} in ${String(mix.years[peak] ?? 0)}; the ${jobs(m.jobs[end])} of ${String(last)} ${more ? "is still more than" : "compares with"} the ${jobs(m.jobs[0])} of ${String(first)}, but all nonfarm jobs grew from ${jobs(mix.totals[0])} to ${jobs(mix.totals[end])}${more ? ", so its share fell even though its count grew" : ""}.`;
  }
</script>

<Frame
  title="From factory floor to clinic: the changing mix of jobs since 1939"
  deck="Each line is one of the 11 supersectors that together make up every nonfarm payroll job, as an annual average."
  {load}
  what="annual jobs by supersector"
  height="420px"
  {takeaway}
>
  {#snippet controls()}
    <RadioGroup
      label="Show"
      options={[
        { value: "share", label: "Share of jobs" },
        { value: "jobs", label: "Number of jobs" },
      ]}
      bind:value={measure}
    />
  {/snippet}
  {#snippet children(mix: Mix)}
    <Chart {mix} {measure} />
  {/snippet}
  {#snippet notes(mix: Mix)}
    <p class="text-sm text-secondary">
      Dots mark the years another sector passed manufacturing: {formatList(
        mix.overtakes.map(
          (o) => `${o.by.name.replace(/^Private /, "").toLowerCase()} in ${String(o.year)}`,
        ),
        "; ",
      )}. Hover, or focus the chart and use the arrow keys, for every sector in any year.
    </p>
    <TableView
      summary="{mix.years.length} years"
      columns={["Year", ...mix.sectors.map((s) => s.short), "All nonfarm"]}
      rows={mix.years.map((year, i) => ({
        key: String(year),
        cells: [
          String(year),
          ...mix.sectors.map((s) =>
            formatValue((measure === "share" ? s.share : s.jobs)[i] ?? 0, measure),
          ),
          formatValue(mix.totals[i] ?? 0, "jobs"),
        ],
      }))}
    />
  {/snippet}
</Frame>
