<script lang="ts">
  import { ink } from "../../../palette";
  import { formatChange, formatCompact, formatList, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { BAND, JOBS, formatSize, loadSizes, type Pair, type Sizes } from "./load";
  import Panel from "./Panel.svelte";

  const load = loadSizes();
  /** The heading's two figures, from the read: "+100%" and "+43%" over 1990-2025. */
  let rose = $state({ workplaces: "…", jobs: "…" });
  load.then(
    ({ total }) =>
      (rose = {
        workplaces: formatPercent(ratio(total.establishments) - 1),
        jobs: formatPercent(ratio(total.jobs) - 1),
      }),
    () => undefined,
  );

  /** The year under the pointer in any panel; every panel shows it. */
  let at = $state<number | undefined>(undefined);
  let gridWidth = $state(0);
  /** Panels per row: as many as keep each at least about 210px wide. */
  const cols = $derived(Math.max(2, Math.min(5, Math.floor((gridWidth + 16) / 226))));

  const size = (p: Pair, i: number) => (p.jobs[i] ?? 0) / (p.establishments[i] ?? 1);
  const ratio = (v: readonly number[]) => (v.at(-1) ?? 0) / (v[0] ?? 1);
  /** The index range of a set of pairs, padded a little, for a shared log scale. */
  function span(pairs: readonly Pair[]): readonly [number, number] {
    const all = pairs.flatMap((p) => [...p.establishmentsIndex, ...p.jobsIndex]);
    return [Math.min(...all) / 1.08, Math.max(...all) * 1.08];
  }

  const grow = (v: readonly number[], from = 0) =>
    formatPercent((v.at(-1) ?? 0) / (v[from] ?? 1) - 1);

  function takeaway({ years, total, mixOnly, privateLast }: Sizes): string {
    const first = String(years[0] ?? 0);
    return `From ${first} to ${String(years.at(-1) ?? 0)} the count of workplaces rose ${grow(total.establishments)} and jobs ${grow(total.jobs)}. The shrinking happened inside sectors, not by jobs moving to sectors of small workplaces: had every private sector kept its ${first} size, today's mix of jobs would average ${formatSize(mixOnly)} per private workplace, not ${formatSize(privateLast)}.`;
  }

  function caption({ years, total, sectors }: Sizes): string {
    const signed = (v: readonly number[]) => formatChange(ratio(v) - 1, 0);
    const info = sectors.find((p) => p.code === "51");
    const factories = sectors.find((p) => p.code === "31-33");
    const grew = sectors.filter((p) => p.change >= 1).map((p) => p.name.toLowerCase());
    const since = years.indexOf(2019);
    return [
      info && factories
        ? `Information shrank by multiplying its workplaces (${signed(info.establishments)}) on flat jobs (${signed(info.jobs)}); manufacturing by losing jobs (${signed(factories.jobs)}) from the same number of plants (${signed(factories.establishments)}).`
        : "",
      grew.length > 0
        ? `Only in ${formatList(grew)} is the average workplace as big as in ${String(years[0] ?? 0)} or bigger.`
        : "",
      since > 0
        ? `Since 2019 the gap has widened faster: workplaces up ${grow(total.establishments, since)}, jobs ${grow(total.jobs, since)}.`
        : "",
    ].join(" ");
  }
</script>

<Section
  title="Workplaces up {rose.workplaces} since 1990, jobs up {rose.jobs}"
  deck="Establishments (single workplaces: a shop, an office, a plant) in black and the jobs in them in blue, each indexed to its first year on a log scale; the sector panels share one scale. Where black rises above blue, workplaces multiplied faster than jobs and the average one shrank; the shaded gap is by how much."
  {load}
  what="36 years of national establishment counts"
  height="1000px"
>
  {#snippet children(sizes: Sizes)}
    {@const { years, total, sectors } = sizes}
    {@const n = years.length}
    {@const first = String(years[0] ?? "")}
    {@const shown = at ?? n - 1}
    <p class="text-sm">{takeaway(sizes)}</p>
    <div class="font-chart">
      <p class="text-sm font-semibold">
        All employers, private and public: {formatSize(size(total, shown))} jobs per workplace in {years[
          shown
        ]}
        <span class="font-normal text-secondary">({formatSize(size(total, 0))} in {first})</span>
      </p>
      <Panel pair={total} {years} domain={span([total])} height={220} big bind:at />
    </div>
    <div class="font-chart flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-secondary">
      <span class="font-semibold text-ink">Private sectors, most shrunk first ({first} = 100):</span
      >
      <span class="flex items-center gap-1.5"
        ><svg width="18" height="8"
          ><line x1="0" x2="18" y1="4" y2="4" stroke={ink.primary} stroke-width="2" /></svg
        >Establishments</span
      >
      <span class="flex items-center gap-1.5"
        ><svg width="18" height="8"
          ><line x1="0" x2="18" y1="4" y2="4" stroke={ink.primary} stroke-width="3.5" /><line
            x1="0.5"
            x2="17.5"
            y1="4"
            y2="4"
            stroke={JOBS}
            stroke-width="2.5"
          /></svg
        >Jobs</span
      >
      <span class="flex items-center gap-1.5"
        ><span class="inline-block h-2.5 w-4 rounded-sm bg-ink" style:opacity={BAND.smaller}
        ></span>Workplaces got smaller</span
      >
      <span class="flex items-center gap-1.5"
        ><span
          class="inline-block h-2.5 w-4 rounded-sm"
          style:background-color={JOBS}
          style:opacity={BAND.bigger}
        ></span>Got bigger</span
      >
    </div>
    {@const domain = span(sectors)}
    <div
      bind:clientWidth={gridWidth}
      class="font-chart grid gap-x-4 gap-y-3"
      style:grid-template-columns="repeat({cols}, minmax(0, 1fr))"
    >
      {#each sectors as p, k (p.code)}
        <div>
          <p class="truncate text-[13px] font-semibold" title={p.full}>{p.name}</p>
          <p class="text-xs text-secondary tabular-nums">
            {#if at === undefined}
              {formatSize(size(p, 0))} → {formatSize(size(p, n - 1))} per workplace, {formatChange(
                p.change - 1,
                0,
              )}
            {:else}
              {years[at]}: {formatSize(size(p, at))} per workplace
            {/if}
          </p>
          <Panel
            pair={p}
            {years}
            {domain}
            height={k + cols >= sectors.length ? 104 : 92}
            axis={k % cols === 0}
            dates={k + cols >= sectors.length}
            bind:at
          />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet notes(sizes: Sizes)}
    {@const { years, total, sectors } = sizes}
    {@const n = years.length}
    {@const [first, latest] = [String(years[0] ?? ""), String(years[n - 1] ?? "")]}
    <p class="text-sm text-secondary">{caption(sizes)}</p>
    <p class="text-xs text-secondary">
      An establishment count moves with how employers report their locations as well as with real
      openings. In 2013 about 500,000 household employers were moved from Other services (private
      households) to Health care (individual and family services): both sectors' lines break there
      and are linked across it, so the step the move made is left out. {first}–2000 is reconstructed
      from the older SIC classification. Unclassified establishments (NAICS 99) are left out.
    </p>
    <TableView
      summary="{sectors.length + 1} rows; * linked across the 2013 reclassification"
      columns={[
        "Industry",
        `Establishments ${first}`,
        latest,
        `Jobs ${first}`,
        latest,
        `Jobs per workplace ${first}`,
        latest,
        "Change",
      ]}
      rows={[total, ...sectors].map((p) => ({
        key: p.code,
        cells: [
          p.code === "10" ? "All employers" : p.full,
          formatCompact(p.establishments[0] ?? 0),
          formatCompact(p.establishments[n - 1] ?? 0),
          formatCompact(p.jobs[0] ?? 0),
          formatCompact(p.jobs[n - 1] ?? 0),
          formatSize(size(p, 0)),
          formatSize(size(p, n - 1)),
          `${formatChange(p.change - 1, 0)}${p.breaks.length > 0 ? "*" : ""}`,
        ],
      }))}
    />
  {/snippet}
</Section>
