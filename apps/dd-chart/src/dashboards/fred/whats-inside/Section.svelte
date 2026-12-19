<script lang="ts">
  import { formatCount, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MEASURES, POPULAR, loadInside, type Band, type Inside, type Measure } from "./load";

  const load = loadInside();

  const leader = (inside: Inside, m: Measure): Band | undefined =>
    inside.bands.reduce<Band | undefined>(
      (a, b) => (a === undefined || b.counts[m] > a.counts[m] ? b : a),
      undefined,
    );

  function takeaway(inside: Inside): string {
    const t = inside.totals;
    const bySeries = leader(inside, "series");
    const byVersions = leader(inside, "versions");
    const popularReleases = inside.releases.filter((r) => r.counts.popular > 0).length;
    const share = (b: Band, m: Measure): string => formatShare(b.counts[m], t[m]);
    const topPopular = inside.releases.reduce((a, b) =>
      b.counts.popular > a.counts.popular ? b : a,
    );
    const topBand = inside.bands.find((b) => b.key === topPopular.name);
    return [
      bySeries &&
        `${bySeries.short} makes up ${share(bySeries, "series")} of the series but only ${share(bySeries, "versions")} of the stored versions.`,
      byVersions &&
        byVersions !== bySeries &&
        `The ${formatCount(byVersions.counts.series)} series of ${byVersions.short} hold ${share(byVersions, "versions")}: ${(byVersions.counts.versions / byVersions.counts.values).toFixed(0)} versions for every value they show today.`,
      `The ${formatCount(t.popular)} series people view most are spread over ${String(popularReleases)} releases${topBand ? `; the most any one holds is ${share(topBand, "popular")} (${topBand.short})` : ""}.`,
    ]
      .filter((s) => typeof s === "string")
      .join(" ");
  }
</script>

<Frame
  title="Four ways to count the dataset"
  deck="Each bar splits the whole dataset by FRED release, counted a different way; a ribbon follows one release from bar to bar. Hover a band or use the arrow keys for its counts."
>
  <Loaded {load} what="series, values and versions by release" height="532px">
    {#snippet children(inside: Inside)}
      <p class="text-sm">{takeaway(inside)}</p>
      <Chart {inside} />
      <p class="text-xs text-secondary">
        Values today are each series' current non-missing values; stored versions are every row of
        the revision history, one per value per publication. Most-viewed series score {POPULAR} or more
        on FRED's 0–100 popularity; {formatCount(inside.totals.series - inside.totals.popular)} score
        less, most of them 1. Releases are FRED's current release for each series; the {inside.bands
          .length - 1} with the largest share of any one count are named.
      </p>
      <TableView summary="{inside.releases.length} releases">
        <thead>
          <tr>
            <th>Release</th>
            {#each MEASURES as m (m.id)}
              <th>{m.label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each inside.releases as r (r.name)}
            <tr>
              <td>{r.name}</td>
              {#each MEASURES as m (m.id)}
                <td class="whitespace-nowrap"
                  >{formatCount(r.counts[m.id])}
                  <span class="text-secondary"
                    >({formatShare(r.counts[m.id], inside.totals[m.id])})</span
                  ></td
                >
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/snippet}
  </Loaded>
</Frame>
