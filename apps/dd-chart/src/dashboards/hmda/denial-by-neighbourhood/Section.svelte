<script lang="ts">
  import { denialRate, formatDenialRate } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    BINS,
    LEVELS,
    binLabel,
    loadNeighbourhoods,
    type Neighbourhoods,
    type Who,
  } from "./load";

  let data = $state.raw<Neighbourhoods>();
  let failed = $state("");
  let who = $state<Who>("all");

  function start() {
    loadNeighbourhoods().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the applications: ${String(error)}`),
    );
  }

  function takeaway(d: Neighbourhoods): string {
    const rate = (level: string, bin: number): number => {
      const c = d.cells.find((c) => c.level === level && c.bin === bin);
      return (c && denialRate(c[who])) ?? Number.NaN;
    };
    const rises = LEVELS.map((level) => {
      const rates = BINS.map((bin) => rate(level.key, bin));
      return (rates.at(-1) ?? Number.NaN) - Math.min(...rates);
    });
    const [lo, hi] = [Math.min(...rises), Math.max(...rises)];
    const [richest, poorest] = [rate("upper", 9), rate("low", 0)];
    if (![lo, hi, richest, poorest].every(Number.isFinite)) return "";
    const pts = (r: number) => String(Math.round(r * 100));
    const like = Math.abs(richest - poorest) < 0.02 ? "about as often as" : "against";
    return `${who === "white" ? "Counting White applicants alone, each" : "Each"} line climbs ${pts(lo)} to ${pts(hi)} points from its low point to the tracts over 90% minority. An application in an upper-income tract over 90% minority was denied ${formatPercent(richest, 1)} of the time, ${like} one in a low-income tract under 10% minority (${formatPercent(poorest, 1)}).`;
  }
</script>

<Section
  title="Denial by neighbourhood: rising with minority share at every income level"
  deck="The share of decided mortgage applications that were denied{data
    ? ` in ${String(data.year)}`
    : ''}, by the census tract the property is in. Across, the share of the tract's residents who are minorities; one line per tract income level, from low (median family income under half the area's) to upper (120% of it or more)."
  {start}
>
  <p class="min-h-10 text-sm xl:min-h-5">{data ? takeaway(data) : ""}</p>
  <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
    <legend class="float-left mr-1 text-secondary">Applications from</legend>
    {#each [{ value: "all", label: "All applicants" }, { value: "white", label: "White applicants only" }] as const as option (option.value)}
      <label class="inline-flex cursor-pointer items-center gap-1.5">
        <input
          type="radio"
          class="accent-ink"
          name="denial-by-neighbourhood-who"
          value={option.value}
          bind:group={who}
        />
        {option.label}
      </label>
    {/each}
  </fieldset>
  {#if data === undefined}
    <Pending
      height="h-[300px] sm:h-[340px]"
      label="Reading the latest year's applications, the census tract of each property and the tracts' census figures (about 190 MB)…"
      error={failed}
    />
  {:else}
    <Chart cells={data.cells} {who} />
  {/if}
  {#snippet notes()}
    {#if data !== undefined}
      {@const placed = data.decided - data.noTract.decided - data.noFigure.decided}
      <p class="min-h-10 text-sm text-secondary xl:min-h-5">
        {#if who === "all"}
          Every line rises to the right: at each income level, the more minority residents a tract
          has, the more often its applications are turned down. The ringed points, the richest
          tracts at their most minority and the poorest at their least, stand nearly level.
        {:else}
          White applicants alone show the same rise, less steep: part of the climb is who applies,
          and part is where. The low-income line is the flattest.
        {/if}
      </p>
      <p class="text-xs text-secondary">
        Applications are placed by where the property is, not by the applicant's race, and nothing
        here allows for the applicant's income, debts or credit. Decided: originated, approved but
        not taken up, or denied. {formatCompact(placed)} of {formatCompact(data.decided)} decided applications
        ({formatPercent(placed / data.decided)}) are placed; left out are {formatCompact(
          data.noTract.decided,
        )} with no tract given (of which {formatDenialRate(data.noTract)} were denied) and {formatCompact(
          data.noFigure.decided,
        )} in tracts with no income or minority figure. The upturn at the far left is mostly manufactured
        homes, more common in the least-minority tracts and denied more often. One year only: tracts were
        redrawn in 2022.
      </p>
      <TableView summary="{BINS.length} minority-share bins">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Minority share</th>
            {#each LEVELS as level (level.key)}
              <th class={TABLE.thNum} title={level.band}>{level.label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each BINS as bin (bin)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{binLabel(bin)}</td>
              {#each LEVELS as level (level.key)}
                {@const c = data.cells.find((c) => c.level === level.key && c.bin === bin)}
                <td class={TABLE.num}>
                  {c ? formatDenialRate(c[who]) : "–"}
                  <span class={TABLE.aside}>of {formatCompact(c?.[who].decided ?? 0)}</span>
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
