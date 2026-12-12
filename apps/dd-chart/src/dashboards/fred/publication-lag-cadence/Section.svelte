<script lang="ts">
  import { formatCount } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { CADENCE_WORDS, formatGap, formatLag, loadTiming, type Group, type Timing } from "./load";

  const load = loadTiming();

  function caption(t: Timing): string {
    const often = t.groups.filter((g) => g.perPeriod >= 1.5);
    const oftenSeries = often.reduce((n, g) => n + g.series, 0);
    // The biggest such group of each frequency, the two biggest of those.
    const leads = often
      .filter((g, i) => often.findIndex((h) => h.frequency.id === g.frequency.id) === i)
      .slice(0, 2);
    const earliest = t.groups.reduce((a, b) => (b.lag < a.lag ? b : a));
    const latest = t.groups.reduce((a, b) => (b.lag > a.lag ? b : a));
    const lead = (g: Group): string =>
      `${formatCount(g.series)} ${g.frequency.label.toLowerCase()} ${g.short} series ${formatGap(g.gap)}`;
    return [
      leads.length > 0 &&
        `${formatCount(oftenSeries)} of ${formatCount(t.series)} series are republished more than once a period: ${leads.map(lead).join(", and ")}.`,
      `A period's first figure comes ${formatLag(earliest.lag)} for the ${earliest.short}, and ${formatLag(latest.lag)} for the ${latest.short}.`,
    ]
      .filter((s) => typeof s === "string")
      .join(" ");
  }
</script>

<Frame
  title="How late and how often: publication lag against publication rhythm"
  deck="Each bubble is the series of one release at one stated frequency and one rhythm. Further right, a period's first figure arrives later after the period ends; higher, the series is republished more often than its frequency. Hover or use the arrow keys for each group."
>
  <Loaded {load} what="the timing of every publication of every series" height="530px">
    {#snippet children(timing: Timing)}
      <Chart {timing} />
      <p class="text-sm text-[#666]">{caption(timing)}</p>
      <p class="text-xs text-[#666]">
        A publication is an ALFRED vintage that changed or added a value; the first vintage, when
        ALFRED began tracking a series, is not one. A period's first figure is the first publication
        to carry it, timed from the period's last day (FRED dates a month, quarter or year by its
        first day, a week by its last). Per series, the lag is the median over its publications that
        brought a new period, the rhythm the median gap between its last 13 publications (FRED's <span
          class="font-mono">publication_periodicity</span
        >), and each bubble shows its series' medians. {formatCount(timing.untimed)} series with fewer
        than two publications are left out.
      </p>
      <TableView summary="{timing.groups.length} groups">
        <thead>
          <tr>
            <th>Release</th>
            <th class="text-left">Frequency</th>
            <th class="text-left">Published</th>
            <th>Series</th>
            <th>Days after period end</th>
            <th>Days between</th>
          </tr>
        </thead>
        <tbody>
          {#each timing.groups as g (g.key)}
            <tr>
              <td>{g.release}</td>
              <td class="text-left whitespace-nowrap">
                <span
                  class="mr-1.5 inline-block size-2 rounded-full"
                  style:background-color={g.frequency.color}
                ></span>{g.frequency.label}
              </td>
              <td class="text-left">{CADENCE_WORDS[g.cadence]}</td>
              <td>{formatCount(g.series)}</td>
              <td>{formatCount(g.lag)}</td>
              <td>{formatCount(g.gap)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/snippet}
  </Loaded>
</Frame>
